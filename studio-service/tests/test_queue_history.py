import time

from meshory.queue import Queue


def insert_job(queue, identifier, status, updated, parent=None):
    with queue.connect() as db:
        db.execute(
            "INSERT INTO jobs(id,request,parent,status,created,updated) VALUES(?,?,?,?,?,?)",
            (identifier, '{"operation":"analyze_stl","sha256":"' + "0" * 64 + '"}',
             parent, status, updated, updated),
        )
        db.execute("INSERT INTO events(job_id,message,at) VALUES(?,?,?)", (identifier, "saved event", updated))


def test_retention_prunes_old_terminal_jobs_and_keeps_active_resumable_and_parent_rows(tmp_path):
    queue = Queue(tmp_path, job_retention_days=1, max_job_history=2)
    queue.start()
    queue.close()
    now = time.time()
    old = now - 200 * 86400
    recent = now - 2
    insert_job(queue, "old-complete", "completed", old)
    insert_job(queue, "old-failed", "failed", old - 1)
    insert_job(queue, "retry-parent", "failed", old - 2)
    insert_job(queue, "retry-child", "completed", recent, parent="retry-parent")
    insert_job(queue, "latest", "completed", now - 1)
    insert_job(queue, "queued", "queued", old)
    insert_job(queue, "running", "running", old)
    insert_job(queue, "cancel-requested", "cancel_requested", old)
    insert_job(queue, "interrupted", "interrupted", old)

    outcome = queue.prune_history(now)
    with queue.connect() as db:
        remaining = {row[0] for row in db.execute("SELECT id FROM jobs")}
        event_jobs = {row[0] for row in db.execute("SELECT DISTINCT job_id FROM events")}

    assert outcome["deleted_jobs"] == 2
    assert outcome["retained_parents"] == 1
    assert {"old-complete", "old-failed"}.isdisjoint(remaining)
    assert {"retry-parent", "retry-child", "latest", "queued", "running",
            "cancel-requested", "interrupted"}.issubset(remaining)
    assert {"old-complete", "old-failed"}.isdisjoint(event_jobs)
    assert {"retry-parent", "retry-child", "latest"}.issubset(event_jobs)


def test_terminal_job_cap_removes_oldest_eligible_rows(tmp_path):
    queue = Queue(tmp_path, job_retention_days=365, max_job_history=3)
    queue.start()
    queue.close()
    now = time.time()
    for index in range(5):
        insert_job(queue, f"terminal-{index}", "completed", now - index)

    outcome = queue.prune_history(now)
    with queue.connect() as db:
        ids = {row[0] for row in db.execute("SELECT id FROM jobs")}

    assert outcome["deleted_jobs"] == 2
    assert ids == {"terminal-0", "terminal-1", "terminal-2"}


def test_event_history_keeps_only_the_latest_per_job_limit(tmp_path):
    queue = Queue(tmp_path)
    queue.start()
    queue.close()
    insert_job(queue, "event-heavy", "interrupted", time.time())

    with queue.connect() as db:
        for number in range(105):
            queue.event(db, "event-heavy", f"event {number}")

    with queue.connect() as db:
        events = [row[0] for row in db.execute(
            "SELECT message FROM events WHERE job_id=? ORDER BY id", ("event-heavy",))]
    assert len(events) == Queue.MAX_EVENTS_PER_JOB
    assert events[0] == "event 5"
    assert events[-1] == "event 104"


def test_diagnostics_report_queue_age_and_status_counts(tmp_path):
    queue = Queue(tmp_path)
    queue.start()
    queue.close()
    request = {"operation": "analyze_stl", "sha256": "0" * 64}
    queued = queue.create(request)
    running = queue.create(request)
    with queue.connect() as db:
        db.execute("UPDATE jobs SET status='queued',created=100 WHERE id=?", (queued["id"],))
        db.execute("UPDATE jobs SET status='running',updated=150 WHERE id=?", (running["id"],))

    diagnostics = queue.diagnostics(now=500)
    assert diagnostics["worker_alive"] is False
    assert diagnostics["jobs_by_status"] == {"queued": 1, "running": 1}
    assert diagnostics["oldest_queued_seconds"] == 400
    assert diagnostics["oldest_running_idle_seconds"] == 350
    assert diagnostics["queue_capacity"] == {"active": 2, "max_active": 100}

