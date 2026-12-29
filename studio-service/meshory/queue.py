"""Single-process durable CPU job queue and content-addressed artifact store."""

import hashlib
import json
import os
import shutil
import queue as thread_queue
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from .artifact_store import (
    DEFAULT_ARTIFACT_QUOTA_BYTES,
    ArtifactQuotaError,
    ArtifactStore,
)
from .mesh import MAX_BYTES, Cancelled, process_stl
from .workflows import run_workflow
from .print_checks import inspect_print
from .mesh_edit import edit_stl, simplify_stl
from .print_primitives import create_primitive
from .print_3mf import create_material_3mf, stl_to_3mf
from .image_tools import process_image
from .svg_extrude import extrude_svg
from .cookie_cutter import create_cutter
from .raster_vector import raster_to_svg
from .segmentation import split_stl
from .mesh_archive import compress_stl
from .glb_batch import compress_glb_batch
from .mesh_convert import (copy_obj_without_material_libraries, obj_to_stl,
                           obj_to_ply, ply_to_obj, stl_to_obj, stl_to_ply,
                           ply_to_stl)
from .mesh_engines import MeshEngine, run_autoremesher, run_instant_meshes
from .mesh_deviation import (evaluate_deviation_limit, sampled_silhouette_error,
                             sampled_surface_deviation)
from .blender_adapter import run_blender_operation
from .photo_bust import add_print_base


class QueueCapacityError(RuntimeError):
    """Raised when durable pending work exceeds the service admission limit."""


class ServiceLock:
    def __init__(self, path: Path):
        self.file = path.open("a+b")
        try:
            self.file.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.file.close()
            raise RuntimeError("Another Studio service owns this data directory") from None

    def close(self):
        self.file.close()


class Queue:
    MAX_ACTIVE_JOBS = 100
    MAX_BATCH_JOBS = 32
    MAX_EVENTS_PER_JOB = 100
    MAX_CPU_WORKERS = 4
    PROVIDER_OPERATIONS = {
        "text_to_image", "image_inpaint", "image_transform",
    }
    DEFAULT_JOB_RETENTION_DAYS = 90
    DEFAULT_MAX_JOB_HISTORY = 10_000

    def __init__(self, root: Path, generator=None, background_remover=None, text_provider=None,
                 artifact_quota_bytes: int | None = None, job_retention_days: int | None = None,
                 max_job_history: int | None = None, cpu_workers: int | None = None,
                 mesh_engines: list[MeshEngine] | None = None,
                 mesh_engine_timeout_seconds: int | None = None):
        self.root = root
        self.artifacts = root / "artifacts"
        self.artifacts.mkdir(parents=True, exist_ok=True)
        if artifact_quota_bytes is None:
            configured_quota = os.environ.get("MESHORY_ARTIFACT_QUOTA_BYTES")
            if configured_quota is None:
                artifact_quota_bytes = DEFAULT_ARTIFACT_QUOTA_BYTES
            else:
                try:
                    artifact_quota_bytes = int(configured_quota)
                except ValueError:
                    raise ValueError("MESHORY_ARTIFACT_QUOTA_BYTES must be a positive integer") from None
        self.artifact_store = ArtifactStore(self.artifacts, artifact_quota_bytes)
        self.job_retention_days = self.positive_setting(
            job_retention_days, "MESHORY_JOB_RETENTION_DAYS", self.DEFAULT_JOB_RETENTION_DAYS)
        self.max_job_history = self.positive_setting(
            max_job_history, "MESHORY_MAX_JOB_HISTORY", self.DEFAULT_MAX_JOB_HISTORY)
        self.cpu_workers = self.cpu_worker_setting(cpu_workers)
        self.cuda_devices = tuple(dict.fromkeys(
            device.get("id") for device in getattr(generator, "devices", ())
            if isinstance(device, dict) and device.get("kind") == "cuda"
            and device.get("id") in ("cuda:0", "cuda:1")
        ))
        self.resource_limits = {
            "cpu": self.cpu_workers,
            "provider": 1,
            **{device: 1 for device in self.cuda_devices},
        }
        self.database = root / "jobs.sqlite3"
        self.generator = generator
        self.background_remover = background_remover
        self.text_provider = text_provider
        self.mesh_engines = mesh_engines or []
        if mesh_engine_timeout_seconds is None:
            configured_timeout = os.environ.get("MESHORY_ENGINE_TIMEOUT_SECONDS", "1800")
            try:
                mesh_engine_timeout_seconds = int(configured_timeout)
            except ValueError:
                raise ValueError("MESHORY_ENGINE_TIMEOUT_SECONDS must be an integer") from None
        if not 1 <= mesh_engine_timeout_seconds <= 3600:
            raise ValueError("MESHORY_ENGINE_TIMEOUT_SECONDS must be between 1 and 3600")
        self.mesh_engine_timeout_seconds = mesh_engine_timeout_seconds
        self.stop_event = threading.Event()
        self.wake = threading.Event()
        self.lock = None
        self.worker = None
        self.processing_workers = []
        self.processing_queues = {}
        self.active_resources = {resource: 0 for resource in self.resource_limits}
        self.resource_lock = threading.Lock()
        self.last_history_maintenance = 0
        self.history_cleanup_result = {"deleted_jobs": 0, "pruned_events": 0, "retained_parents": 0,
                                       "last_run": None, "error": None}

    @staticmethod
    def positive_setting(value, name, default):
        raw = os.environ.get(name) if value is None else value
        if raw is None:
            return default
        try:
            parsed = int(raw)
        except (TypeError, ValueError):
            raise ValueError(f"{name} must be a positive integer") from None
        if parsed <= 0:
            raise ValueError(f"{name} must be a positive integer")
        return parsed

    @classmethod
    def cpu_worker_setting(cls, value=None):
        raw = os.environ.get("MESHORY_CPU_WORKERS") if value is None else value
        if raw is None:
            return 1
        try:
            parsed = int(raw)
        except (TypeError, ValueError):
            raise ValueError("MESHORY_CPU_WORKERS must be an integer from 1 to 4") from None
        if not 1 <= parsed <= cls.MAX_CPU_WORKERS:
            raise ValueError("MESHORY_CPU_WORKERS must be an integer from 1 to 4")
        return parsed

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.database, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def start(self):
        self.lock = ServiceLock(self.root / "service.lock")
        try:
            self.artifact_store.reconcile()
            with self.connect() as db:
                db.executescript("""
                    PRAGMA journal_mode=WAL;
                    CREATE TABLE IF NOT EXISTS jobs (
                        id TEXT PRIMARY KEY, request TEXT NOT NULL, parent TEXT,
                        status TEXT NOT NULL, progress REAL NOT NULL DEFAULT 0,
                        result TEXT, error TEXT, created REAL NOT NULL, updated REAL NOT NULL,
                        batch_id TEXT
                    );
                    CREATE TABLE IF NOT EXISTS events (
                        id INTEGER PRIMARY KEY, job_id TEXT NOT NULL,
                        message TEXT NOT NULL, at REAL NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS schedules (
                        id TEXT PRIMARY KEY, request TEXT NOT NULL, interval_seconds INTEGER NOT NULL,
                        enabled INTEGER NOT NULL, next_run REAL NOT NULL, created REAL NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS recipes (
                        id TEXT PRIMARY KEY, name TEXT NOT NULL, created REAL NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS recipe_versions (
                        recipe_id TEXT NOT NULL, version INTEGER NOT NULL, document TEXT NOT NULL,
                        created REAL NOT NULL, PRIMARY KEY(recipe_id,version)
                    );
                """)
                if "batch_id" not in {row[1] for row in db.execute("PRAGMA table_info(jobs)")}:
                    db.execute("ALTER TABLE jobs ADD COLUMN batch_id TEXT")
                if "schedule_id" not in {row[1] for row in db.execute("PRAGMA table_info(jobs)")}:
                    db.execute("ALTER TABLE jobs ADD COLUMN schedule_id TEXT")
                db.execute("CREATE INDEX IF NOT EXISTS jobs_batch ON jobs(batch_id)")
                db.execute("CREATE INDEX IF NOT EXISTS jobs_schedule ON jobs(schedule_id,status)")
                db.execute("CREATE INDEX IF NOT EXISTS jobs_history ON jobs(status,updated,id)")
                db.execute("CREATE INDEX IF NOT EXISTS events_job ON events(job_id,id)")
                db.execute("UPDATE jobs SET status='interrupted', updated=? WHERE status='running'", (time.time(),))
                db.execute("UPDATE jobs SET status='cancelled', updated=? WHERE status='cancel_requested'", (time.time(),))
            self.history_cleanup_result = self.prune_history()
            self.last_history_maintenance = time.time()
            self.stop_event.clear()
            self.wake.clear()
            self.processing_queues = {
                resource: thread_queue.Queue() for resource in self.resource_limits
            }
            self.active_resources = {resource: 0 for resource in self.resource_limits}
            self.processing_workers = [
                threading.Thread(target=self.process_jobs, args=("cpu",), daemon=True,
                                 name=f"meshory-cpu-{index + 1}")
                for index in range(self.cpu_workers)
            ]
            self.processing_workers.append(
                threading.Thread(target=self.process_jobs, args=("provider",), daemon=True,
                                 name="meshory-provider")
            )
            self.processing_workers.extend(
                threading.Thread(target=self.process_jobs, args=(device,), daemon=True,
                                 name=f"meshory-{device.replace(':', '-')}")
                for device in self.cuda_devices
            )
            for worker in self.processing_workers:
                worker.start()
            self.worker = threading.Thread(target=self.run, daemon=True, name="meshory-cpu")
            self.worker.start()
        except BaseException:
            self.lock.close()
            raise

    def close(self):
        self.stop_event.set()
        self.wake.set()
        if self.worker:
            self.worker.join()
        if self.processing_workers:
            for resource, work_queue in self.processing_queues.items():
                for _ in range(self.resource_limits[resource]):
                    work_queue.put(None)
            for worker in self.processing_workers:
                worker.join()
            self.processing_workers = []
        if self.lock:
            self.lock.close()

    @staticmethod
    def event(db, job_id, message):
        db.execute("INSERT INTO events(job_id,message,at) VALUES(?,?,?)", (job_id, message, time.time()))
        db.execute("DELETE FROM events WHERE id IN (SELECT id FROM events WHERE job_id=? "
                   "ORDER BY id DESC LIMIT -1 OFFSET ?)", (job_id, Queue.MAX_EVENTS_PER_JOB))

    def prune_history(self, now=None):
        """Trim expired terminal records while retaining retry parents."""
        now = time.time() if now is None else now
        cutoff = now - self.job_retention_days * 86400
        deleted_jobs = pruned_events = 0
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TEMP TABLE IF NOT EXISTS retention_candidates (id TEXT PRIMARY KEY)")
            db.execute("DELETE FROM retention_candidates")
            cursor = db.execute("""DELETE FROM events WHERE id IN (
                SELECT id FROM (
                    SELECT id, ROW_NUMBER() OVER (PARTITION BY job_id ORDER BY id DESC) AS position
                    FROM events
                ) WHERE position > ?
            )""", (self.MAX_EVENTS_PER_JOB,))
            pruned_events += max(cursor.rowcount, 0)
            db.execute("""INSERT OR IGNORE INTO retention_candidates(id)
                          SELECT id FROM jobs
                          WHERE status IN ('completed','failed','cancelled') AND updated<?""", (cutoff,))
            db.execute("""INSERT OR IGNORE INTO retention_candidates(id)
                          SELECT id FROM jobs
                          WHERE status IN ('completed','failed','cancelled')
                          ORDER BY updated DESC,id DESC LIMIT -1 OFFSET ?""", (self.max_job_history,))
            while True:
                rows = db.execute("""SELECT candidate.id FROM retention_candidates candidate
                                     WHERE NOT EXISTS(SELECT 1 FROM jobs child WHERE child.parent=candidate.id)
                                     ORDER BY candidate.id LIMIT 1000""").fetchall()
                if not rows:
                    break
                identifiers = [row[0] for row in rows]
                for identifier in identifiers:
                    cursor = db.execute("DELETE FROM events WHERE job_id=?", (identifier,))
                    pruned_events += max(cursor.rowcount, 0)
                db.executemany("DELETE FROM jobs WHERE id=?", ((identifier,) for identifier in identifiers))
                db.executemany("DELETE FROM retention_candidates WHERE id=?", ((identifier,) for identifier in identifiers))
                deleted_jobs += len(identifiers)
            retained_parents = db.execute("SELECT COUNT(*) FROM retention_candidates").fetchone()[0]
        return {"deleted_jobs": deleted_jobs, "pruned_events": pruned_events,
                "retained_parents": retained_parents, "last_run": now, "error": None}

    def history_status(self):
        return {
            "retention_days": self.job_retention_days,
            "max_terminal_jobs": self.max_job_history,
            "max_events_per_job": self.MAX_EVENTS_PER_JOB,
            **self.history_cleanup_result,
        }

    def diagnostics(self, now=None):
        now = time.time() if now is None else now
        with self.connect() as db:
            counts = {row[0]: row[1] for row in db.execute(
                "SELECT status,COUNT(*) FROM jobs GROUP BY status")}
            oldest_queued = db.execute("SELECT MIN(created) FROM jobs WHERE status='queued'").fetchone()[0]
            oldest_running = db.execute(
                "SELECT MIN(updated) FROM jobs WHERE status IN ('running','cancel_requested')").fetchone()[0]
        return {
            "worker_alive": self.worker_ready(),
            "jobs_by_status": counts,
            "oldest_queued_seconds": max(0.0, now - oldest_queued) if oldest_queued is not None else 0.0,
            "oldest_running_idle_seconds": max(0.0, now - oldest_running) if oldest_running is not None else 0.0,
            "queue_capacity": self.capacity(),
            "worker_capacity": self.worker_capacity(),
            "artifact_capacity": self.artifact_store.capacity(),
            "history_retention": self.history_status(),
        }

    def worker_ready(self):
        return bool(self.worker and self.worker.is_alive()
                    and len(self.processing_workers) == self.cpu_workers + 1 + len(self.cuda_devices)
                    and all(worker.is_alive() for worker in self.processing_workers))

    def resource_claims(self, request):
        operation = request.get("operation")
        provider_resources = ("provider", *self.cuda_devices)
        if operation in ("image_to_3d", "photo_bust"):
            device = request.get("device", "cpu")
            if device in self.cuda_devices:
                return (device,)
            return ("cpu",)
        if operation == "text_to_3d":
            device = request.get("recipe", {}).get("device", "cpu")
            compute = device if device in self.cuda_devices else "cpu"
            return tuple(dict.fromkeys((compute, *provider_resources)))
        if operation in self.PROVIDER_OPERATIONS:
            return provider_resources
        if operation in ("image_edit", "image_relief") and request.get("recipe", {}).get("operation") == "remove_background":
            return provider_resources
        return ("cpu",)

    def worker_capacity(self):
        with self.resource_lock:
            active = dict(self.active_resources)
        return {resource: {"limit": limit, "running": active[resource]}
                for resource, limit in self.resource_limits.items()}

    def resource_available(self, resource):
        limit = self.resource_limits.get(resource, 0)
        with self.resource_lock:
            return resource in self.active_resources and self.active_resources[resource] < limit

    def change_active_resource(self, resource, delta):
        with self.resource_lock:
            self.active_resources[resource] += delta

    def process_jobs(self, resource):
        work_queue = self.processing_queues[resource]
        while True:
            task = work_queue.get()
            if task is None:
                work_queue.task_done()
                return
            job_id, request, resources = task
            try:
                self.execute(job_id, request)
            finally:
                for claimed_resource in resources:
                    self.change_active_resource(claimed_resource, -1)
                work_queue.task_done()
                self.wake.set()

    def create(self, request: dict, parent=None, batch_id=None, schedule_id=None):
        job_id, now = uuid.uuid4().hex, time.time()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self.require_capacity(db, 1)
            db.execute("INSERT INTO jobs(id,request,parent,batch_id,schedule_id,status,created,updated) VALUES(?,?,?,?,?,'queued',?,?)",
                       (job_id, json.dumps(request), parent, batch_id, schedule_id, now, now))
            self.event(db, job_id, "queued")
        self.wake.set()
        return self.get(job_id)

    def create_batch(self, requests: list[dict]):
        if not requests:
            raise ValueError("At least one job is required")
        if len(requests) > self.MAX_BATCH_JOBS:
            raise QueueCapacityError(f"A batch may contain at most {self.MAX_BATCH_JOBS} jobs")
        batch_id, now = uuid.uuid4().hex, time.time()
        ids = [uuid.uuid4().hex for _ in requests]
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self.require_capacity(db, len(requests))
            for job_id, request in zip(ids, requests):
                db.execute("INSERT INTO jobs(id,request,batch_id,status,created,updated) VALUES(?,?,?,'queued',?,?)",
                           (job_id, json.dumps(request), batch_id, now, now))
                self.event(db, job_id, "queued")
        self.wake.set()
        return {"id": batch_id, "job_ids": ids}

    @staticmethod
    def active_job_count(db):
        return db.execute(
            "SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running','cancel_requested')"
        ).fetchone()[0]

    def require_capacity(self, db, requested):
        active = self.active_job_count(db)
        if requested < 1 or active + requested > self.MAX_ACTIVE_JOBS:
            raise QueueCapacityError("The Studio job queue is at capacity. Retry after active work finishes.")

    def capacity(self):
        with self.connect() as db:
            active = self.active_job_count(db)
        return {"active": active, "max_active": self.MAX_ACTIVE_JOBS}

    @staticmethod
    def output_reservation(request):
        operation = request["operation"]
        if operation == "workflow":
            mesh_outputs = sum(
                len(step.get("lod_targets", [])) if step["operation"] == "generate_lods"
                else int(step["operation"] in ("transform_stl", "simplify_stl", "repair_stl", "add_base", "svg_extrude", "quad_remesh", "boolean_stl", "blender_mesh"))
                for step in request["steps"])
            return mesh_outputs * MAX_BYTES
        if operation in ("analyze_stl", "inspect_print"):
            return 0
        if operation == "photo_bust":
            return (3 if request.get("output_format") == "3mf" else 2) * MAX_BYTES
        if operation == "text_to_3d" or request.get("output_format") == "3mf":
            return 2 * MAX_BYTES
        return MAX_BYTES

    def get(self, job_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                return None
            data = dict(row)
            data["request"] = json.loads(data["request"])
            data["result"] = json.loads(data["result"]) if data["result"] else None
            data["events"] = [dict(e) for e in db.execute(
                "SELECT message,at FROM events WHERE job_id=? ORDER BY id", (job_id,))]
            return data

    def list_jobs(self, limit, offset):
        with self.connect() as db:
            ids = [row[0] for row in db.execute(
                "SELECT id FROM jobs ORDER BY created DESC,id DESC LIMIT ? OFFSET ?", (limit, offset))]
        return [self.get(job_id) for job_id in ids]

    def create_schedule(self, request, interval):
        schedule_id, now = uuid.uuid4().hex, time.time()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT COUNT(*) FROM schedules").fetchone()[0] >= 32:
                raise ValueError("At most 32 schedules are supported")
            db.execute("INSERT INTO schedules VALUES(?,?,?,?,?,?)",
                       (schedule_id, json.dumps(request), interval, 1, now+interval, now))
        self.wake.set()
        return self.schedule(schedule_id)

    def schedule(self, schedule_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM schedules WHERE id=?", (schedule_id,)).fetchone()
        if not row:
            return None
        result = dict(row)
        result["request"] = json.loads(result["request"])
        result["enabled"] = bool(result["enabled"])
        return result

    def list_schedules(self):
        with self.connect() as db:
            ids = [row[0] for row in db.execute("SELECT id FROM schedules ORDER BY created,id")]
        return [self.schedule(i) for i in ids]

    def save_recipe(self, document, recipe_id=None):
        now = time.time()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if recipe_id is None:
                if db.execute("SELECT COUNT(*) FROM recipes").fetchone()[0] >= 100:
                    raise ValueError("At most 100 recipes are supported")
                recipe_id = uuid.uuid4().hex
                db.execute("INSERT INTO recipes VALUES(?,?,?)", (recipe_id, document["name"], now))
                version = 1
            else:
                row = db.execute("SELECT name FROM recipes WHERE id=?", (recipe_id,)).fetchone()
                if not row:
                    raise KeyError("Recipe not found")
                if row[0] != document["name"]:
                    raise ValueError("A new version must keep the original recipe name")
                version = db.execute("SELECT MAX(version) FROM recipe_versions WHERE recipe_id=?",
                                     (recipe_id,)).fetchone()[0] + 1
                if version > 32:
                    raise ValueError("At most 32 versions per recipe are supported")
            db.execute("INSERT INTO recipe_versions VALUES(?,?,?,?)",
                       (recipe_id, version, json.dumps(document), now))
        return {"id":recipe_id,"version":version,"document":document}

    def list_recipes(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute(
                "SELECT r.id,r.name,MAX(v.version) AS version FROM recipes r JOIN recipe_versions v ON v.recipe_id=r.id GROUP BY r.id ORDER BY r.name,r.id")]

    def recipe(self, recipe_id, version=None):
        with self.connect() as db:
            row = db.execute("SELECT version,document FROM recipe_versions WHERE recipe_id=? AND (? IS NULL OR version=?) ORDER BY version DESC LIMIT 1",
                             (recipe_id, version, version)).fetchone()
        return {"id":recipe_id,"version":row[0],"document":json.loads(row[1])} if row else None

    def change_schedule(self, schedule_id, action):
        with self.connect() as db:
            if action == "delete":
                changed = db.execute("DELETE FROM schedules WHERE id=?", (schedule_id,)).rowcount
            else:
                changed = db.execute("UPDATE schedules SET enabled=?,next_run=?+interval_seconds WHERE id=?",
                                     (action == "resume", time.time(), schedule_id)).rowcount
        self.wake.set()
        return bool(changed)

    def enqueue_due(self, now):
        # Coalesce missed intervals and avoid overlapping runs of one schedule.
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            available = max(0, self.MAX_ACTIVE_JOBS - self.active_job_count(db))
            due = db.execute("SELECT id,request,interval_seconds FROM schedules WHERE enabled=1 AND next_run<=?",
                             (now,)).fetchall()
            for schedule_id, request, interval in due:
                active = db.execute("SELECT 1 FROM jobs WHERE schedule_id=? AND status IN ('queued','running','cancel_requested') LIMIT 1",
                                    (schedule_id,)).fetchone()
                if not active:
                    if available == 0:
                        continue
                    job_id = uuid.uuid4().hex
                    db.execute("INSERT INTO jobs(id,request,schedule_id,status,created,updated) VALUES(?,?,?,'queued',?,?)",
                               (job_id, request, schedule_id, now, now))
                    self.event(db, job_id, "queued by schedule")
                    available -= 1
                db.execute("UPDATE schedules SET next_run=? WHERE id=?", (now+interval, schedule_id))

    def change(self, job_id, action):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                return False
            status = row[0]
            if action == "cancel" and status in ("queued", "running"):
                new = "cancelled" if status == "queued" else "cancel_requested"
            elif action == "resume" and status == "interrupted":
                self.require_capacity(db, 1)
                new = "queued"
            else:
                return False
            db.execute("UPDATE jobs SET status=?, updated=? WHERE id=?", (new, time.time(), job_id))
            self.event(db, job_id, new)
        self.wake.set()
        return True

    def run(self):
        while not self.stop_event.is_set():
            now = time.time()
            if now - self.last_history_maintenance >= 3600:
                try:
                    self.history_cleanup_result = self.prune_history(now)
                except sqlite3.Error:
                    self.history_cleanup_result = {
                        "deleted_jobs": 0, "pruned_events": 0, "retained_parents": 0,
                        "last_run": now, "error": "Job history maintenance failed",
                    }
                self.last_history_maintenance = now
            self.enqueue_due(now)
            dispatched = False
            while not self.stop_event.is_set() and self.dispatch_next():
                dispatched = True
            if not dispatched:
                self.wake.wait(0.5)
                self.wake.clear()

    def dispatch_next(self):
        selected = None
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT id,request FROM jobs WHERE status='queued' ORDER BY created,id LIMIT ?",
                              (self.MAX_ACTIVE_JOBS,)).fetchall()
            for row in rows:
                request = json.loads(row[1])
                resources = self.resource_claims(request)
                if not all(self.resource_available(resource) for resource in resources):
                    continue
                changed = db.execute("UPDATE jobs SET status='running',updated=? WHERE id=? AND status='queued'",
                                     (time.time(), row[0])).rowcount
                if changed:
                    self.event(db, row[0], "running")
                    selected = (resources[0], row[0], request, resources)
                    break
        if selected is None:
            return False
        resource, job_id, request, resources = selected
        for claimed_resource in resources:
            self.change_active_resource(claimed_resource, 1)
        self.processing_queues[resource].put((job_id, request, resources))
        return True

    def execute(self, job_id, request):
        temp = self.artifacts / (uuid.uuid4().hex + ".partial")
        engine_input = self.artifacts / (uuid.uuid4().hex + ".obj")
        converted = self.artifacts / (uuid.uuid4().hex + ".partial")
        vector_temp = self.artifacts / (uuid.uuid4().hex + ".svg.partial")
        generated_mesh = self.artifacts / (uuid.uuid4().hex + ".stl.partial")
        lease = None
        last_progress = -1

        def cancelled():
            if self.stop_event.is_set():
                return True
            with self.connect() as db:
                return db.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()[0] == "cancel_requested"

        def report(value):
            nonlocal last_progress
            if value - last_progress >= 0.05 or value == 1:
                with self.connect() as db:
                    db.execute("UPDATE jobs SET progress=?,updated=? WHERE id=?", (value, time.time(), job_id))
                last_progress = value

        def progress(value):
            report(value * 0.55 if request.get("output_format") == "3mf" else value)

        def conversion_progress(value):
            report(0.55 + 0.45 * value)

        status, result, error = "failed", None, None
        try:
            reservation = self.output_reservation(request)
            if reservation:
                lease = self.artifact_store.reserve(reservation)
            source = self.artifacts / request["sha256"]
            digest = hashlib.sha256()
            with source.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    if cancelled():
                        raise Cancelled()
                    digest.update(chunk)
            if digest.hexdigest() != request["sha256"]:
                raise ValueError("Source artifact checksum mismatch")
            if request["operation"] == "image_to_3d":
                if self.generator is None:
                    raise ValueError("Generation provider is unavailable")
                result = self.generator.generate(
                    self.artifacts, request, progress, cancelled,
                    publish=lambda path, checksum: self.artifact_store.publish_existing(path, checksum, lease))
            elif request["operation"] == "photo_bust":
                if self.generator is None:
                    raise ValueError("Generation provider is unavailable")
                generated = self.generator.generate_photo_bust(
                    self.artifacts, request, generated_mesh, progress, cancelled)
                result = add_print_base(
                    generated_mesh, temp, request["width_mm"], request["base_width_mm"],
                    request["base_height_mm"], progress, cancelled)
                template_id = request.get("template_id", "X08")
                result.update({"template": template_id, "engine": generated["engine"],
                               "source_sha256": request["sha256"],
                               "generation_triangles": generated["triangles"],
                               "color_texture_preserved": False})
                if template_id == "P22":
                    result["design_kind"] = "generated_3d_character_token"
            elif request["operation"] == "quad_remesh":
                engine_id = request.get("remesher", "autoremesher")
                engine = next((item for item in self.mesh_engines
                               if item.id == engine_id and item.available), None)
                if engine is None:
                    engine_name = "AutoRemesher" if engine_id == "autoremesher" else "Instant Meshes"
                    raise ValueError(f"Optional {engine_name} engine is unavailable")
                stl_to_obj(source, engine_input, lambda _p: None, cancelled)

                def validate_remesh(path):
                    safe_output = path.with_name(path.name + ".safe")
                    copy_obj_without_material_libraries(path, safe_output, cancelled)
                    os.replace(safe_output, path)
                    validation_stl = path.with_suffix(".validation.stl")
                    converted_obj = obj_to_stl(path, validation_stl, lambda _p: None, cancelled)
                    topology = inspect_print(validation_stl, 1.0, lambda _p: None, cancelled)
                    actual_quads = converted_obj["quad_faces"]
                    deviation = sampled_surface_deviation(source, validation_stl, cancelled)
                    quality_gate = evaluate_deviation_limit(
                        deviation, request.get("max_surface_deviation"))
                    valid = converted_obj["triangles"] > 0 and actual_quads > 0 and quality_gate["passed"]
                    return {"valid": valid,
                            **({"error": "Quad-remesh output could not be verified within the requested sampled deviation limit"}
                               if not quality_gate["passed"] and quality_gate["status"] == "unverified" else
                               {"error": "Quad-remesh output exceeds the requested sampled deviation limit"}
                               if not quality_gate["passed"] else {}),
                            "capability": "quad_remesh", "triangles": converted_obj["triangles"],
                            "quad_faces": actual_quads,
                            "target_quads": request["target_quads"],
                            "quad_count_delta": actual_quads - request["target_quads"],
                            "closed_consistent_edges": topology["closed_consistent_edges"],
                            "boundary_edges": topology["boundary_edges"],
                            "nonmanifold_edges": topology["nonmanifold_edges"],
                            "bounds_min": topology["bounds_min"], "bounds_max": topology["bounds_max"],
                            "surface_deviation": deviation, "quality_gate": quality_gate}

                def publish_remesh(path, _checksum, _metadata):
                    shutil.copyfile(path, temp)
                    return {"format": "obj", "target_quads": request["target_quads"]}

                runner = run_autoremesher if engine_id == "autoremesher" else run_instant_meshes
                result = runner(engine, engine_input, self.artifacts, request["target_quads"],
                                self.mesh_engine_timeout_seconds, progress, cancelled,
                                validate_remesh, publish_remesh)
            elif request["operation"] == "blender_mesh":
                engine = next((item for item in self.mesh_engines
                               if item.id == "blender" and item.available), None)
                if engine is None:
                    raise ValueError("Optional Blender engine is unavailable")
                source_conversion = stl_to_obj(source, engine_input, lambda _p: None, cancelled)

                def validate_blender_output(path):
                    safe_output = path.with_name(path.name + ".safe")
                    copy_obj_without_material_libraries(path, safe_output, cancelled)
                    os.replace(safe_output, path)
                    validation_stl = path.with_suffix(".validation.stl")
                    converted_obj = obj_to_stl(path, validation_stl,
                                               lambda _p: None, cancelled)
                    topology = inspect_print(validation_stl, 1.0, lambda _p: None, cancelled)
                    quad_required = request["engine_operation"] == "quad_remesh"
                    valid = converted_obj["triangles"] > 0 and (
                        not quad_required or converted_obj["quad_faces"] > 0)
                    deviation = (sampled_surface_deviation(source, validation_stl, cancelled)
                                 if request.get("max_surface_deviation") is not None else None)
                    quality_gate = evaluate_deviation_limit(
                        deviation, request.get("max_surface_deviation"))
                    valid = valid and quality_gate["passed"]
                    return {"valid": valid,
                            **({"error": "Blender output could not be verified within the requested sampled deviation limit"}
                               if not quality_gate["passed"] and quality_gate["status"] == "unverified" else
                               {"error": "Blender output exceeds the requested sampled deviation limit"}
                               if not quality_gate["passed"] else {}),
                            "capability": request["engine_operation"],
                            "triangles": converted_obj["triangles"],
                            "source_triangles": source_conversion["triangles"],
                            "triangle_delta": converted_obj["triangles"] - source_conversion["triangles"],
                            "quad_faces": converted_obj["quad_faces"],
                            "degenerate_triangles": topology["degenerate_triangles"],
                            "dimensions_mm": topology["dimensions_mm"],
                            "manifold_valid": topology["manifold_valid"],
                            "manifold_components": topology.get("manifold_components"),
                            "closed_consistent_edges": topology["closed_consistent_edges"],
                            "boundary_edges": topology["boundary_edges"],
                            "nonmanifold_edges": topology["nonmanifold_edges"],
                            "bounds_min": topology["bounds_min"], "bounds_max": topology["bounds_max"],
                            **({"surface_deviation": deviation, "quality_gate": quality_gate}
                               if deviation is not None else {})}

                def publish_blender_output(path, _checksum, _metadata):
                    shutil.copyfile(path, temp)
                    return {"format": "obj", "engine_operation": request["engine_operation"]}

                result = run_blender_operation(
                    engine, engine_input, self.artifacts, request["engine_operation"],
                    request["engine_parameters"], self.mesh_engine_timeout_seconds,
                    progress, cancelled, validate_blender_output, publish_blender_output)
            elif request["operation"] == "text_to_image":
                if self.text_provider is None:
                    raise ValueError("The configured text-to-image checkpoint is unavailable")
                provider = self.text_provider.for_checkpoint(request["recipe"]["checkpoint"])
                result = provider.generate(request["recipe"], temp, progress, cancelled)
            elif request["operation"] == "text_to_3d":
                recipe = request["recipe"]
                if self.text_provider is None or self.generator is None:
                    raise ValueError("A configured generation provider is unavailable")
                if recipe["device"] not in {device["id"] for device in self.generator.devices}:
                    raise ValueError("Requested generation device is unavailable")
                provider = self.text_provider.for_checkpoint(recipe["checkpoint"])
                provider.generate(recipe["image"], temp, lambda p: report(p * 0.4), cancelled)
                digest = hashlib.sha256()
                with temp.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        if cancelled():
                            raise Cancelled()
                        digest.update(chunk)
                image_hash = digest.hexdigest()
                self.artifact_store.publish_existing(temp, image_hash, lease)
                result = self.generator.generate(
                    self.artifacts, {**recipe, "sha256":image_hash},
                    lambda p: report(0.4 + p * 0.6), cancelled,
                    publish=lambda path, checksum: self.artifact_store.publish_existing(path, checksum, lease))
                result["intermediate_image_sha256"] = image_hash
            elif request["operation"] == "image_inpaint":
                if self.text_provider is None:
                    raise ValueError("The configured image generation checkpoint is unavailable")
                provider = self.text_provider.for_checkpoint(request["checkpoint"])
                mask = self.artifacts / request["mask_sha256"]
                digest = hashlib.sha256()
                with mask.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        if cancelled():
                            raise Cancelled()
                        digest.update(chunk)
                if digest.hexdigest() != request["mask_sha256"]:
                    raise ValueError("Mask artifact checksum mismatch")
                result = provider.inpaint(source, mask, request["settings"], temp, progress, cancelled)
            elif request["operation"] == "image_transform":
                if self.text_provider is None:
                    raise ValueError("The configured image generation checkpoint is unavailable")
                provider = self.text_provider.for_checkpoint(request["checkpoint"])
                result = provider.transform(source, {**request["settings"],"strength":request["strength"]},
                                                      temp, progress, cancelled)
            elif request["operation"] == "inspect_print":
                result = inspect_print(source, request["scale"], progress, cancelled)
            elif request["operation"] == "workflow":
                result = run_workflow(
                    self.artifacts, request, progress, cancelled,
                    publish=lambda path, checksum: self.artifact_store.publish_existing(path, checksum, lease),
                    mesh_engines=tuple(self.mesh_engines),
                    timeout_seconds=self.mesh_engine_timeout_seconds)
            elif request["operation"] == "split_stl":
                source_format = request.get("source_format")
                if source_format in ("obj", "ply"):
                    converted = self.artifacts / (uuid.uuid4().hex + ".source.stl.partial")
                    converter = obj_to_stl if source_format == "obj" else ply_to_stl
                    try:
                        conversion = converter(source, converted,
                                               lambda value: progress(value * 0.35), cancelled)
                        if conversion.get("source_sha256") != request["sha256"]:
                            raise ValueError("Source changed during segmentation input conversion")
                        geometry_digest = hashlib.sha256()
                        with converted.open("rb") as stream:
                            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                                if cancelled():
                                    raise Cancelled()
                                geometry_digest.update(chunk)
                        lineage = {"source_format": source_format,
                                   "input_sha256": request["sha256"],
                                   "output_sha256": geometry_digest.hexdigest(),
                                   "triangles": conversion["triangles"],
                                   "input_bytes": conversion["input_bytes"],
                                   "output_bytes": conversion["output_bytes"]}
                        result = split_stl(
                            converted, temp,
                            lambda value: progress(0.35 + value * 0.65), cancelled,
                            request.get("segmentation_angle_degrees"),
                            source_format=source_format,
                            source_sha256=request["sha256"],
                            source_conversion=lineage)
                    finally:
                        converted.unlink(missing_ok=True)
                else:
                    result = split_stl(source, temp, progress, cancelled,
                                       request.get("segmentation_angle_degrees"))
            elif request["operation"] == "compress_stl":
                result = compress_stl(source, temp, progress, cancelled)
            elif request["operation"] == "stl_to_obj":
                result = stl_to_obj(source, temp, progress, cancelled)
            elif request["operation"] == "obj_to_stl":
                result = obj_to_stl(source, temp, progress, cancelled)
            elif request["operation"] == "stl_to_ply":
                result = stl_to_ply(source, temp, progress, cancelled)
            elif request["operation"] == "ply_to_stl":
                result = ply_to_stl(source, temp, progress, cancelled)
            elif request["operation"] == "obj_to_ply":
                result = obj_to_ply(source, temp, progress, cancelled)
            elif request["operation"] == "ply_to_obj":
                result = ply_to_obj(source, temp, progress, cancelled)
            elif request["operation"] == "simplify_stl":
                result = simplify_stl(source, temp, request["target_triangles"],
                                      lambda value: progress(value * 0.85), cancelled)
                result["silhouette_error"] = sampled_silhouette_error(source, temp, cancelled)
                progress(0.9)
            elif request["operation"] == "compress_glb_batch":
                result = compress_glb_batch(source, temp, request["source_format"], progress,
                                            cancelled, request.get("compression_level", 6),
                                            request.get("compact_glb_json", False),
                                            request.get("optimize_geometry", False),
                                            request.get("simplify_geometry", False),
                                            request.get("max_surface_deviation"))
            elif request["operation"] in ("smooth_stl", "fill_triangle_holes", "cluster_stl", "orient_stl"):
                result = edit_stl(source, temp, request["operation"], request["iterations"],
                                  request["strength"], request.get("cell_size", 0), progress, cancelled)
            elif request["operation"] == "create_print":
                if request["recipe"].get("materials"):
                    result = create_material_3mf(request["recipe"], temp, progress, cancelled)
                else:
                    image_sha256 = request["recipe"].get("image_sha256")
                    image_source = self.artifact_store.root / image_sha256 if image_sha256 else None
                    profile_sha256 = request["recipe"].get("profile_svg_sha256")
                    profile_svg_source = self.artifact_store.root / profile_sha256 if profile_sha256 else None
                    step_sha256 = request["recipe"].get("profile_step_sha256")
                    profile_step_source = self.artifact_store.root / step_sha256 if step_sha256 else None
                    result = create_primitive(request["recipe"], temp, progress, cancelled,
                                              image_source=image_source,
                                              profile_svg_source=profile_svg_source,
                                              profile_step_source=profile_step_source)
            elif request["operation"] in ("image_edit", "image_relief"):
                if request["recipe"]["operation"] == "remove_background":
                    if self.background_remover is None:
                        raise ValueError("Background removal provider is unavailable")
                    result = self.background_remover.remove(source, temp, progress, cancelled)
                else:
                    logo_hash = request["recipe"].get("logo_sha256")
                    logo_source = self.artifact_store.root / logo_hash if logo_hash else None
                    result = process_image(source, temp, request["recipe"], progress, cancelled,
                                           logo_source=logo_source)
            elif request["operation"] == "svg_extrude":
                result = extrude_svg(source, temp, request["width_mm"], request["height_mm"],
                                     progress, cancelled, request.get("bridge_mm", 0),
                                     request.get("minimum_feature_width_mm"),
                                     request.get("composition", "stencil"),
                                     plaque_base_thickness_mm=request.get("plaque_base_thickness_mm", 1.6),
                                     stamp_head_thickness_mm=request.get("stamp_head_thickness_mm", 4.0),
                                     stamp_handle_height_mm=request.get("stamp_handle_height_mm", 18.0))
                result["template"] = request.get("template_id", "X12")
            elif request["operation"] == "cookie_cutter":
                result = create_cutter(source, temp, request["width_mm"], request["height_mm"], request["wall_mm"],
                                       request["tip_mm"], progress, cancelled)
            elif request["operation"] == "raster_vectorize":
                recipe = {key: request[key] for key in ("threshold", "min_area_px", "simplify_px")}
                result = raster_to_svg(source, temp, recipe, progress, cancelled)
            elif request["operation"] == "raster_stencil":
                recipe = {key: request[key] for key in ("threshold", "min_area_px", "simplify_px")}
                geometry_scale = 0.55 if request.get("output_format") == "3mf" else 1
                vector_report = raster_to_svg(
                    source, vector_temp, recipe,
                    lambda value: report(value * 0.25 * geometry_scale), cancelled)
                result = extrude_svg(
                    vector_temp, temp, request["width_mm"], request["height_mm"],
                    lambda value: report((0.25 + value * 0.75) * geometry_scale), cancelled,
                    request.get("bridge_mm", 0), request.get("minimum_feature_width_mm"),
                    request.get("composition", "stencil"),
                    plaque_base_thickness_mm=request.get("plaque_base_thickness_mm", 1.6),
                    stamp_head_thickness_mm=request.get("stamp_head_thickness_mm", 4.0),
                    stamp_handle_height_mm=request.get("stamp_handle_height_mm", 18.0))
                result["template"] = request.get("template_id", "X12")
                result["vectorization"] = vector_report
            else:
                transform = request["operation"] == "transform_stl"
                result = process_stl(source, temp if transform else None,
                                     request["scale"], tuple(request["translation"]), progress, cancelled)
            if request.get("output_format") == "3mf" and result.get("format") != "3mf":
                result.update(stl_to_3mf(temp, converted, conversion_progress, cancelled))
                os.replace(converted, temp)
            if request["operation"] in ("transform_stl", "smooth_stl", "fill_triangle_holes", "cluster_stl", "orient_stl", "compress_stl", "compress_glb_batch", "stl_to_obj", "obj_to_stl", "stl_to_ply", "ply_to_stl", "obj_to_ply", "ply_to_obj", "simplify_stl", "split_stl", "create_print", "image_edit", "image_relief", "text_to_image", "image_inpaint", "image_transform", "svg_extrude", "cookie_cutter", "raster_vectorize", "raster_stencil", "photo_bust", "quad_remesh", "blender_mesh"):
                digest = hashlib.sha256()
                with temp.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        if cancelled():
                            raise Cancelled()
                        digest.update(chunk)
                checksum = digest.hexdigest()
                self.artifact_store.publish_existing(temp, checksum, lease)
                result["sha256"] = checksum
                result.setdefault("format", "stl")
            report(1)
            status = "completed"
        except Cancelled:
            status = "interrupted" if self.stop_event.is_set() else "cancelled"
        except ValueError as exc:
            error = str(exc)
        except ArtifactQuotaError as exc:
            error = str(exc)
        except OSError:
            error = "Artifact storage is unavailable"
        except Exception:
            error = "Processing failed"
        finally:
            try:
                temp.unlink(missing_ok=True)
                engine_input.unlink(missing_ok=True)
                converted.unlink(missing_ok=True)
                vector_temp.unlink(missing_ok=True)
                generated_mesh.unlink(missing_ok=True)
            except OSError:
                error = "Temporary artifact cleanup failed"
            if lease:
                lease.release()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()[0]
            if current == "cancel_requested":
                status, result = "cancelled", None
            db.execute("UPDATE jobs SET status=?,result=?,error=?,updated=? WHERE id=?",
                       (status, json.dumps(result) if status == "completed" else None, error, time.time(), job_id))
            self.event(db, job_id, status)
