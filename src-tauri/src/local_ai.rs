use super::{db_err, Database};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::io::Read;
use tauri::State;
#[derive(Serialize, Deserialize)]
pub struct AiConfig {
    port: u16,
    model: String,
    embedding_model: String,
    provider: String,
    #[serde(default)]
    endpoint: String,
    #[serde(default)]
    token: String,
    #[serde(default)]
    remote_consent: bool,
}
static REQUEST_ACTIVE: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
struct RequestGuard;
impl RequestGuard {
    fn acquire() -> Result<Self, String> {
        REQUEST_ACTIVE
            .compare_exchange(
                false,
                true,
                std::sync::atomic::Ordering::Acquire,
                std::sync::atomic::Ordering::Relaxed,
            )
            .map(|_| Self)
            .map_err(|_| "Another AI request is active".to_string())
    }
}
impl Drop for RequestGuard {
    fn drop(&mut self) {
        REQUEST_ACTIVE.store(false, std::sync::atomic::Ordering::Release);
    }
}
const MAX_AI_REQUEST_BYTES: usize = 512 * 1024;
const MAX_AI_RESPONSE_BYTES: usize = 4 * 1024 * 1024;
const MAX_STORED_VECTOR_BYTES: usize = 256 * 1024;
const INDEX_VECTOR_SQL: &str =
    "CASE WHEN length(CAST(e.vector AS BLOB))<=262144 THEN e.vector ELSE NULL END";
const SEARCH_VECTOR_SQL: &str =
    "CASE WHEN length(CAST(e.vector AS BLOB))<=262144 THEN e.vector ELSE '' END";

fn validate_request(config: &AiConfig, route: &str, body: &Value) -> Result<String, String> {
    if config.endpoint.len() > 2048
        || config.token.len() > 4096
        || body.to_string().len() > MAX_AI_REQUEST_BYTES
    {
        return Err("AI request exceeds limits".into());
    }
    if config.port == 0 || config.model.len() > 200 || config.embedding_model.len() > 200 {
        return Err("Invalid local AI configuration".into());
    }
    if !route.starts_with('/') || route.contains("..") {
        return Err("Invalid AI route".into());
    }
    let base = if config.endpoint.trim().is_empty() {
        format!("http://127.0.0.1:{}", config.port)
    } else {
        config.endpoint.trim_end_matches('/').to_string()
    };
    let url = reqwest::Url::parse(&base).map_err(db_err)?;
    if !matches!(url.scheme(), "http" | "https")
        || url.host_str().is_none()
        || !url.username().is_empty()
        || url.password().is_some()
        || url.query().is_some()
        || url.fragment().is_some()
    {
        return Err("Invalid AI endpoint".into());
    }
    let host = url.host_str().unwrap_or_default();
    let normalized_host = host.trim_matches(|character| character == '[' || character == ']');
    let loopback = normalized_host.eq_ignore_ascii_case("localhost")
        || normalized_host
            .parse::<std::net::IpAddr>()
            .is_ok_and(|address| address.is_loopback());
    if !loopback && url.scheme() != "https" {
        return Err("Remote AI endpoints must use HTTPS".into());
    }
    if !loopback && !config.remote_consent {
        return Err("Remote AI requests require explicit user confirmation".into());
    }
    Ok(format!("{base}{route}"))
}

fn request(config: &AiConfig, route: &str, body: Value) -> Result<Value, String> {
    let _guard = RequestGuard::acquire()?;
    let url = validate_request(config, route, &body)?;
    let client = reqwest::blocking::Client::builder()
        .connect_timeout(std::time::Duration::from_secs(10))
        .timeout(std::time::Duration::from_secs(90))
        .redirect(reqwest::redirect::Policy::none())
        .no_proxy()
        .build()
        .map_err(db_err)?;
    let mut req = client.post(url).json(&body);
    if !config.token.is_empty() {
        req = req.bearer_auth(&config.token)
    }
    let response = req
        .send()
        .map_err(|_| "AI connection failed or timed out")?
        .error_for_status()
        .map_err(|e| {
            format!(
                "AI HTTP error: {}",
                e.status().map(|s| s.as_u16()).unwrap_or(0)
            )
        })?;
    let mut bytes = vec![];
    response
        .take(MAX_AI_RESPONSE_BYTES as u64 + 1)
        .read_to_end(&mut bytes)
        .map_err(db_err)?;
    if bytes.len() > MAX_AI_RESPONSE_BYTES {
        return Err("AI response too large".into());
    }
    serde_json::from_slice(&bytes).map_err(db_err)
}

async fn wait_for_index_cancellation() {
    use std::sync::atomic::Ordering::SeqCst;
    while !CANCEL.load(SeqCst) {
        tokio::time::sleep(std::time::Duration::from_millis(25)).await;
    }
}

async fn request_for_index(
    config: &AiConfig,
    route: &str,
    body: Value,
) -> Result<Option<Value>, String> {
    let _guard = RequestGuard::acquire()?;
    let url = validate_request(config, route, &body)?;
    let client = reqwest::Client::builder()
        .connect_timeout(std::time::Duration::from_secs(10))
        .timeout(std::time::Duration::from_secs(90))
        .redirect(reqwest::redirect::Policy::none())
        .no_proxy()
        .build()
        .map_err(db_err)?;
    let mut req = client.post(url).json(&body);
    if !config.token.is_empty() {
        req = req.bearer_auth(&config.token);
    }
    let request = async move {
        let mut response = req
            .send()
            .await
            .map_err(|_| "AI connection failed or timed out".to_string())?;
        if !response.status().is_success() {
            return Err(format!("AI HTTP error: {}", response.status().as_u16()));
        }
        if response
            .content_length()
            .is_some_and(|length| length > MAX_AI_RESPONSE_BYTES as u64)
        {
            return Err("AI response too large".into());
        }
        let mut bytes = Vec::new();
        while let Some(chunk) = response
            .chunk()
            .await
            .map_err(|_| "AI response read failed".to_string())?
        {
            if bytes.len().saturating_add(chunk.len()) > MAX_AI_RESPONSE_BYTES {
                return Err("AI response too large".into());
            }
            bytes.extend_from_slice(&chunk);
        }
        serde_json::from_slice(&bytes).map_err(db_err).map(Some)
    };
    match futures_util::future::select(Box::pin(request), Box::pin(wait_for_index_cancellation()))
        .await
    {
        futures_util::future::Either::Left((result, _)) => result,
        futures_util::future::Either::Right((_, _)) => Ok(None),
    }
}
#[derive(Serialize, Deserialize)]
pub struct Suggestion {
    description: String,
    tags: Vec<String>,
}
#[tauri::command]
pub async fn ai_suggest(
    id: i64,
    config: AiConfig,
    db: State<'_, Database>,
) -> Result<Suggestion, String> {
    let metadata: (String, String, String) = {
        let c = db.0.lock().map_err(db_err)?;
        c.query_row(
            "SELECT display_name,description,notes FROM assets WHERE id=?1",
            [id],
            |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
        )
        .map_err(db_err)?
    };
    tauri::async_runtime::spawn_blocking(move||{let prompt=format!("Suggest a concise description and tags based only on this metadata. Do not invent geometry. Return JSON with description string and tags string array. Data: {:?}",metadata);let v=if config.provider=="ollama"{request(&config,"/api/generate",json!({"model":config.model,"prompt":prompt,"stream":false,"format":"json"}))?}else if config.provider=="openai"{request(&config,"/v1/chat/completions",json!({"model":config.model,"messages":[{"role":"user","content":prompt}],"response_format":{"type":"json_object"}}))?}else{return Err("Unsupported AI provider".into())};let raw=v.get("response").or_else(||v.pointer("/choices/0/message/content")).and_then(Value::as_str).ok_or("Missing AI response")?;let s:Suggestion=serde_json::from_str(raw).map_err(db_err)?;if s.description.len()>16384||s.tags.len()>30||s.tags.iter().any(|t|t.trim().is_empty()||t.len()>200){return Err("Invalid AI suggestion".into())}Ok(s)}).await.map_err(db_err)?
}
#[tauri::command]
pub fn apply_ai_suggestion(
    id: i64,
    suggestion: Suggestion,
    db: State<'_, Database>,
) -> Result<(), String> {
    if suggestion.description.len() > 16384
        || suggestion.tags.len() > 30
        || suggestion
            .tags
            .iter()
            .any(|t| t.trim().is_empty() || t.len() > 200)
    {
        return Err("Invalid suggestion".into());
    }
    let mut c = db.0.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    if tx
        .execute(
            "UPDATE assets SET description=?1 WHERE id=?2",
            rusqlite::params![suggestion.description, id],
        )
        .map_err(db_err)?
        != 1
    {
        return Err("Model missing".into());
    }
    for tag in suggestion.tags {
        tx.execute("INSERT OR IGNORE INTO tags(name) VALUES(?1)", [&tag])
            .map_err(db_err)?;
        tx.execute(
            "INSERT OR IGNORE INTO asset_tags SELECT ?1,id FROM tags WHERE name=?2",
            rusqlite::params![id, tag],
        )
        .map_err(db_err)?;
    }
    tx.commit().map_err(db_err)
}
fn embed(config: &AiConfig, input: Vec<String>) -> Result<Vec<Vec<f64>>, String> {
    let expected = input.len();
    if expected == 0 || expected > 16 {
        return Err("Invalid embedding batch".into());
    }
    let (route, body) = if config.provider == "ollama" {
        (
            "/api/embed",
            json!({"model":config.embedding_model,"input":input}),
        )
    } else if config.provider == "openai" {
        (
            "/v1/embeddings",
            json!({"model":config.embedding_model,"input":input}),
        )
    } else {
        return Err("Unsupported provider".into());
    };
    let v = request(config, route, body)?;
    parse_embeddings(config, expected, v)
}

async fn embed_for_index(
    config: &AiConfig,
    input: Vec<String>,
) -> Result<Option<Vec<Vec<f64>>>, String> {
    let expected = input.len();
    if expected == 0 || expected > 16 {
        return Err("Invalid embedding batch".into());
    }
    let (route, body) = if config.provider == "ollama" {
        (
            "/api/embed",
            json!({"model":config.embedding_model,"input":input}),
        )
    } else if config.provider == "openai" {
        (
            "/v1/embeddings",
            json!({"model":config.embedding_model,"input":input}),
        )
    } else {
        return Err("Unsupported provider".into());
    };
    let Some(response) = request_for_index(config, route, body).await? else {
        return Ok(None);
    };
    parse_embeddings(config, expected, response).map(Some)
}

fn parse_embeddings(config: &AiConfig, expected: usize, v: Value) -> Result<Vec<Vec<f64>>, String> {
    let vectors: Vec<Vec<f64>> = if config.provider == "ollama" {
        serde_json::from_value(v.get("embeddings").cloned().ok_or("Missing embeddings")?)
            .map_err(db_err)?
    } else {
        let mut data = v
            .get("data")
            .and_then(Value::as_array)
            .ok_or("Missing embeddings")?
            .clone();
        data.sort_by_key(|v| v.get("index").and_then(Value::as_u64).unwrap_or(u64::MAX));
        if data
            .iter()
            .enumerate()
            .any(|(i, v)| v.get("index").and_then(Value::as_u64) != Some(i as u64))
        {
            return Err("Invalid embedding indices".into());
        }
        data.into_iter()
            .map(|v| {
                serde_json::from_value(v.get("embedding").cloned().unwrap_or(Value::Null))
                    .map_err(db_err)
            })
            .collect::<Result<Vec<Vec<f64>>, String>>()?
    };
    if vectors.len() != expected
        || vectors
            .iter()
            .any(|v| v.len() > 8192 || cosine(v, v).is_none())
        || vectors.windows(2).any(|w| w[0].len() != w[1].len())
    {
        return Err("Invalid embedding response".into());
    }
    Ok(vectors)
}
fn cosine(a: &[f64], b: &[f64]) -> Option<f64> {
    if a.len() != b.len() || a.is_empty() || a.iter().chain(b).any(|x| !x.is_finite()) {
        return None;
    }
    let dot = a.iter().zip(b).map(|(x, y)| x * y).sum::<f64>();
    let norm = (a.iter().map(|x| x * x).sum::<f64>() * b.iter().map(|x| x * x).sum::<f64>()).sqrt();
    let score = dot / norm;
    if score.is_finite() {
        Some(score)
    } else {
        None
    }
}
fn profile(c: &AiConfig) -> String {
    format!(
        "{}|{}|{}|{}",
        c.provider, c.endpoint, c.port, c.embedding_model
    )
}
fn fingerprint(s: &str) -> String {
    use sha2::{Digest, Sha256};
    format!("{:x}", Sha256::digest(s.as_bytes()))
}
fn decode_embedding_vector(raw: &str) -> Option<Vec<f64>> {
    if raw.len() > MAX_STORED_VECTOR_BYTES {
        return None;
    }
    let vector: Vec<f64> = serde_json::from_str(raw).ok()?;
    if vector.len() > 8192 || cosine(&vector, &vector).is_none() {
        return None;
    }
    Some(vector)
}
fn cached_embedding_matches(
    old_profile: Option<&str>,
    old_fingerprint: Option<&str>,
    current_profile: &str,
    current_fingerprint: &str,
    vector_json: Option<&str>,
) -> bool {
    old_profile == Some(current_profile)
        && old_fingerprint == Some(current_fingerprint)
        && vector_json.and_then(decode_embedding_vector).is_some()
}
const META:&str="a.display_name||' '||substr(a.description,1,2000)||' '||substr(a.notes,1,1000)||' '||coalesce((SELECT group_concat(name,' ') FROM (SELECT tags.name FROM tags JOIN asset_tags ON tags.id=tag_id WHERE asset_id=a.id ORDER BY tags.name)),'')";
type SemanticIndexRow = (i64, String, Option<String>, Option<String>, Option<String>);
type SemanticIndexWork = (i64, String, String);

fn read_semantic_index_batch(
    c: &rusqlite::Connection,
    cursor: i64,
) -> Result<Vec<SemanticIndexRow>, String> {
    let mut statement = c
        .prepare(&format!(
            "SELECT a.id,{META},e.profile,e.fingerprint,{INDEX_VECTOR_SQL}
             FROM assets a LEFT JOIN semantic_embeddings e ON e.asset_id=a.id
             WHERE a.id>?1 ORDER BY a.id LIMIT 16"
        ))
        .map_err(db_err)?;
    let rows = statement
        .query_map([cursor], |row| {
            Ok((
                row.get::<_, i64>(0)?,
                row.get::<_, String>(1)?,
                row.get::<_, Option<String>>(2)?,
                row.get::<_, Option<String>>(3)?,
                row.get::<_, Option<String>>(4)?,
            ))
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}

fn partition_semantic_index_rows(
    rows: Vec<SemanticIndexRow>,
    active_profile: &str,
) -> (Vec<SemanticIndexWork>, usize) {
    let mut work = Vec::new();
    let mut skipped = 0;
    for (id, text, old_profile, old_hash, old_vector) in rows {
        let hash = fingerprint(&text);
        if cached_embedding_matches(
            old_profile.as_deref(),
            old_hash.as_deref(),
            active_profile,
            &hash,
            old_vector.as_deref(),
        ) {
            skipped += 1;
        } else {
            work.push((id, text, hash));
        }
    }
    (work, skipped)
}

fn store_semantic_embeddings(
    c: &mut rusqlite::Connection,
    active_profile: &str,
    work: Vec<SemanticIndexWork>,
    vectors: Vec<Vec<f64>>,
) -> Result<(usize, usize), String> {
    if vectors.len() != work.len() {
        return Err("Embedding count mismatch".into());
    }
    let count = work.len();
    let tx = c.transaction().map_err(db_err)?;
    let mut stored = 0usize;
    for ((id, _, hash), vector) in work.into_iter().zip(vectors) {
        if vector.len() > 8192 || cosine(&vector, &vector).is_none() {
            return Err("Invalid embedding".into());
        }
        let current = tx.query_row(
            &format!("SELECT {META} FROM assets a WHERE a.id=?1"),
            [id],
            |row| row.get::<_, String>(0),
        );
        if current
            .map(|text| fingerprint(&text) == hash)
            .unwrap_or(false)
        {
            tx.execute(
                "INSERT INTO semantic_embeddings
                 VALUES(?1,?2,?3,?4)
                 ON CONFLICT(asset_id) DO UPDATE SET
                 profile=excluded.profile,
                 fingerprint=excluded.fingerprint,
                 vector=excluded.vector",
                rusqlite::params![
                    id,
                    active_profile,
                    hash,
                    serde_json::to_string(&vector).map_err(db_err)?
                ],
            )
            .map_err(db_err)?;
            stored += 1;
        }
    }
    tx.commit().map_err(db_err)?;
    Ok((stored, count - stored))
}

fn remove_observed_invalid_embeddings(
    c: &mut rusqlite::Connection,
    active_profile: &str,
    invalid: &[(i64, String)],
) -> Result<(), String> {
    if invalid.is_empty() {
        return Ok(());
    }
    let tx = c.transaction().map_err(db_err)?;
    for (id, stored_fingerprint) in invalid {
        tx.execute(
            "DELETE FROM semantic_embeddings
             WHERE asset_id=?1 AND profile=?2 AND fingerprint=?3",
            rusqlite::params![id, active_profile, stored_fingerprint],
        )
        .map_err(db_err)?;
    }
    tx.commit().map_err(db_err)
}

static INDEXING: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
static CANCEL: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
static INDEX_CONTROL: std::sync::Mutex<()> = std::sync::Mutex::new(());
#[derive(Clone, Debug, Default, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SemanticIndexProgress {
    pub running: bool,
    pub processed: usize,
    pub total: usize,
    pub indexed: usize,
    pub skipped: usize,
    pub cancelled: bool,
    pub cancellation_requested: bool,
}
static INDEX_PROGRESS: std::sync::Mutex<SemanticIndexProgress> =
    std::sync::Mutex::new(SemanticIndexProgress {
        running: false,
        processed: 0,
        total: 0,
        indexed: 0,
        skipped: 0,
        cancelled: false,
        cancellation_requested: false,
    });
fn update_index_progress(update: impl FnOnce(&mut SemanticIndexProgress)) {
    if let Ok(mut progress) = INDEX_PROGRESS.lock() {
        update(&mut progress);
    }
}
struct Guard;
impl Drop for Guard {
    fn drop(&mut self) {
        let _control = INDEX_CONTROL.lock();
        INDEXING.store(false, std::sync::atomic::Ordering::SeqCst);
        update_index_progress(|progress| progress.running = false);
    }
}
#[tauri::command]
pub fn cancel_semantic_index() {
    if let Ok(_control) = INDEX_CONTROL.lock() {
        if INDEXING.load(std::sync::atomic::Ordering::SeqCst) {
            CANCEL.store(true, std::sync::atomic::Ordering::SeqCst);
            update_index_progress(|progress| progress.cancellation_requested = true);
        }
    }
}
#[tauri::command]
pub fn semantic_index_progress() -> Result<SemanticIndexProgress, String> {
    INDEX_PROGRESS
        .lock()
        .map(|progress| progress.clone())
        .map_err(db_err)
}
#[tauri::command]
pub async fn build_semantic_index(
    config: AiConfig,
    app: tauri::AppHandle,
) -> Result<(usize, usize, bool), String> {
    use std::sync::atomic::Ordering::SeqCst;
    use tauri::Manager;

    {
        let _control = INDEX_CONTROL.lock().map_err(db_err)?;
        if INDEXING.load(SeqCst) {
            return Err("Index already running".into());
        }
        INDEXING.store(true, SeqCst);
        CANCEL.store(false, SeqCst);
        if let Ok(mut progress) = INDEX_PROGRESS.lock() {
            *progress = SemanticIndexProgress {
                running: true,
                ..SemanticIndexProgress::default()
            };
        }
    }
    let _guard = Guard;
    let active_profile = profile(&config);
    let mut cursor = 0i64;
    let mut indexed = 0usize;
    let mut skipped = 0usize;
    let mut processed = 0usize;

    let count_app = app.clone();
    let total = tauri::async_runtime::spawn_blocking(move || {
        let db = count_app.state::<Database>();
        let c = db.0.lock().map_err(db_err)?;
        c.query_row("SELECT COUNT(*) FROM assets", [], |row| {
            row.get::<_, i64>(0)
        })
        .map_err(db_err)
    })
    .await
    .map_err(db_err)?? as usize;
    update_index_progress(|progress| progress.total = total);

    loop {
        if CANCEL.load(SeqCst) {
            update_index_progress(|progress| progress.cancelled = true);
            return Ok((indexed, skipped, true));
        }

        let query_app = app.clone();
        let rows: Vec<SemanticIndexRow> = tauri::async_runtime::spawn_blocking(move || {
            let db = query_app.state::<Database>();
            let c = db.0.lock().map_err(db_err)?;
            read_semantic_index_batch(&c, cursor)
        })
        .await
        .map_err(db_err)??;

        if rows.is_empty() {
            break;
        }
        let batch_size = rows.len();
        cursor = rows.last().expect("non-empty batch").0;
        let (work, cached_skipped) = partition_semantic_index_rows(rows, &active_profile);
        skipped += cached_skipped;
        if work.is_empty() {
            processed += batch_size;
            update_index_progress(|progress| {
                progress.processed = processed;
                progress.indexed = indexed;
                progress.skipped = skipped;
            });
            continue;
        }

        let Some(vectors) =
            embed_for_index(&config, work.iter().map(|row| row.1.clone()).collect()).await?
        else {
            update_index_progress(|progress| progress.cancelled = true);
            return Ok((indexed, skipped, true));
        };
        if vectors.len() != work.len() {
            return Err("Embedding count mismatch".into());
        }
        if CANCEL.load(SeqCst) {
            update_index_progress(|progress| progress.cancelled = true);
            return Ok((indexed, skipped, true));
        }

        let store_app = app.clone();
        let store_profile = active_profile.clone();
        let (stored, stale) = tauri::async_runtime::spawn_blocking(move || {
            let db = store_app.state::<Database>();
            let mut c = db.0.lock().map_err(db_err)?;
            store_semantic_embeddings(&mut c, &store_profile, work, vectors)
        })
        .await
        .map_err(db_err)??;
        indexed += stored;
        skipped += stale;
        processed += batch_size;
        update_index_progress(|progress| {
            progress.processed = processed;
            progress.indexed = indexed;
            progress.skipped = skipped;
        });
    }
    update_index_progress(|progress| {
        progress.cancelled = false;
        progress.cancellation_requested = false;
    });
    Ok((indexed, skipped, false))
}
#[tauri::command]
pub async fn semantic_search(
    query: String,
    config: AiConfig,
    app: tauri::AppHandle,
) -> Result<Vec<(i64, String, f64)>, String> {
    use tauri::Manager;

    if query.trim().is_empty() || query.len() > 2000 {
        return Err("Invalid query".into());
    }
    tauri::async_runtime::spawn_blocking(move || {
        let query_vector = embed(&config, vec![query])?
            .pop()
            .ok_or("Missing query embedding")?;
        let active_profile = profile(&config);
        let db = app.state::<Database>();
        let mut cursor = 0i64;
        let mut hits = Vec::new();

        loop {
            let (count, invalid) = {
                let c = db.0.lock().map_err(db_err)?;
                let mut statement = c
                    .prepare(&format!(
                        "SELECT a.id,a.display_name,{META},e.fingerprint,{SEARCH_VECTOR_SQL}
                         FROM assets a JOIN semantic_embeddings e ON e.asset_id=a.id
                         WHERE e.profile=?1 AND a.id>?2
                         ORDER BY a.id LIMIT 128"
                    ))
                    .map_err(db_err)?;
                let rows = statement
                    .query_map(rusqlite::params![active_profile, cursor], |row| {
                        Ok((
                            row.get::<_, i64>(0)?,
                            row.get::<_, String>(1)?,
                            row.get::<_, String>(2)?,
                            row.get::<_, String>(3)?,
                            row.get::<_, String>(4)?,
                        ))
                    })
                    .map_err(db_err)?;
                let rows = rows.collect::<Result<Vec<_>, _>>().map_err(db_err)?;
                let count = rows.len();
                let mut invalid = Vec::new();
                for (id, name, text, stored_fingerprint, vector_json) in rows {
                    cursor = id;
                    let valid_fingerprint = fingerprint(&text) == stored_fingerprint;
                    let Some(vector) = decode_embedding_vector(&vector_json) else {
                        invalid.push((id, stored_fingerprint));
                        continue;
                    };
                    if !valid_fingerprint {
                        invalid.push((id, stored_fingerprint));
                        continue;
                    }
                    if let Some(score) = cosine(&query_vector, &vector) {
                        hits.push((id, name, score));
                    } else {
                        invalid.push((id, stored_fingerprint));
                    }
                }
                (count, invalid)
            };

            if !invalid.is_empty() {
                let mut c = db.0.lock().map_err(db_err)?;
                remove_observed_invalid_embeddings(&mut c, &active_profile, &invalid)?;
            }
            if count == 0 {
                break;
            }
        }

        hits.sort_by(|a, b| b.2.total_cmp(&a.2));
        hits.truncate(50);
        Ok(hits)
    })
    .await
    .map_err(db_err)?
}
#[cfg(test)]
mod tests {
    use super::*;
    static NETWORK_TEST_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());

    fn semantic_test_db() -> rusqlite::Connection {
        let c = rusqlite::Connection::open_in_memory().unwrap();
        c.execute_batch(
            "CREATE TABLE assets(
                 id INTEGER PRIMARY KEY,
                 display_name TEXT NOT NULL,
                 description TEXT NOT NULL DEFAULT '',
                 notes TEXT NOT NULL DEFAULT ''
             );
             CREATE TABLE tags(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
             CREATE TABLE asset_tags(asset_id INTEGER NOT NULL, tag_id INTEGER NOT NULL);
             CREATE TABLE semantic_embeddings(
                 asset_id INTEGER PRIMARY KEY,
                 profile TEXT NOT NULL,
                 fingerprint TEXT NOT NULL,
                 vector TEXT NOT NULL
             );
             INSERT INTO assets(id,display_name,description,notes) VALUES
                 (1,'Bracket','Mount',''),
                 (2,'Hinge','Door part',''),
                 (3,'Spacer','Print aid',''),
                 (4,'Washer','Hardware','');",
        )
        .unwrap();
        c
    }

    fn ai_config(endpoint: &str, remote_consent: bool) -> AiConfig {
        AiConfig {
            port: 11434,
            model: "chat-test".into(),
            embedding_model: "embed-test".into(),
            provider: "openai".into(),
            endpoint: endpoint.into(),
            token: String::new(),
            remote_consent,
        }
    }

    #[test]
    fn remote_ai_endpoints_require_https_and_per_request_consent() {
        let remote = ai_config("https://ai.example.org", false);
        assert!(validate_request(&remote, "/v1/embeddings", &json!({}))
            .unwrap_err()
            .contains("explicit user confirmation"));

        let authorized = ai_config("https://ai.example.org", true);
        assert_eq!(
            validate_request(&authorized, "/v1/embeddings", &json!({})).unwrap(),
            "https://ai.example.org/v1/embeddings"
        );

        let insecure = ai_config("http://ai.example.org", true);
        assert!(validate_request(&insecure, "/v1/embeddings", &json!({}))
            .unwrap_err()
            .contains("must use HTTPS"));
    }

    #[test]
    fn loopback_ai_endpoints_do_not_need_remote_consent() {
        for endpoint in [
            "",
            "http://localhost:11434",
            "http://127.0.0.22:11434",
            "http://[::1]:11434",
        ] {
            let config = ai_config(endpoint, false);
            assert!(
                validate_request(&config, "/api/embed", &json!({})).is_ok(),
                "{endpoint}"
            );
        }
    }

    #[test]
    #[ignore = "manual synthetic benchmark; makes no provider requests"]
    fn benchmark_cached_semantic_index_scan_sizes() {
        use std::time::Instant;

        let profile = "benchmark|http://127.0.0.1:8000|8000|synthetic-v1";
        for target in [10_000_i64, 100_000, 500_000] {
            let c = rusqlite::Connection::open_in_memory().unwrap();
            c.execute_batch(
                "CREATE TABLE assets(
                     id INTEGER PRIMARY KEY,
                     display_name TEXT NOT NULL,
                     description TEXT NOT NULL DEFAULT '',
                     notes TEXT NOT NULL DEFAULT ''
                 );
                 CREATE TABLE tags(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
                 CREATE TABLE asset_tags(asset_id INTEGER NOT NULL, tag_id INTEGER NOT NULL);
                 CREATE TABLE semantic_embeddings(
                     asset_id INTEGER PRIMARY KEY,
                     profile TEXT NOT NULL,
                     fingerprint TEXT NOT NULL,
                     vector TEXT NOT NULL
                 );",
            )
            .unwrap();

            let tx = c.unchecked_transaction().unwrap();
            {
                let mut insert_asset = tx
                    .prepare("INSERT INTO assets(id,display_name) VALUES(?1,'Synthetic model')")
                    .unwrap();
                for id in 1..=target {
                    insert_asset.execute([id]).unwrap();
                }
            }
            let synthetic_fingerprint = fingerprint(&metadata_for(&tx, 1));
            {
                let mut insert_embedding = tx
                    .prepare("INSERT INTO semantic_embeddings VALUES(?1,?2,?3,'[0.5,0.5]')")
                    .unwrap();
                for id in 1..=target {
                    insert_embedding
                        .execute(rusqlite::params![id, profile, synthetic_fingerprint])
                        .unwrap();
                }
            }
            tx.commit().unwrap();

            let started = Instant::now();
            let mut cursor = 0_i64;
            let mut processed = 0_usize;
            let mut skipped = 0_usize;
            loop {
                let rows = read_semantic_index_batch(&c, cursor).unwrap();
                if rows.is_empty() {
                    break;
                }
                cursor = rows.last().unwrap().0;
                let count = rows.len();
                let (work, cached) = partition_semantic_index_rows(rows, profile);
                assert!(work.is_empty(), "synthetic cache should be fully valid");
                processed += count;
                skipped += cached;
            }
            let elapsed = started.elapsed().as_secs_f64();
            assert_eq!(processed, target as usize);
            assert_eq!(skipped, target as usize);
            println!(
                "semantic-cache rows={target} elapsed_seconds={elapsed:.3} rows_per_second={:.0}",
                target as f64 / elapsed
            );
        }
    }

    fn metadata_for(c: &rusqlite::Connection, id: i64) -> String {
        c.query_row(
            &format!("SELECT {META} FROM assets a WHERE a.id=?1"),
            [id],
            |row| row.get(0),
        )
        .unwrap()
    }

    fn stored_cache_row(c: &rusqlite::Connection, id: i64) -> (String, String, String) {
        c.query_row(
            "SELECT profile,fingerprint,vector FROM semantic_embeddings WHERE asset_id=?1",
            [id],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
        )
        .unwrap()
    }

    #[test]
    fn database_index_rebuild_replaces_stale_and_corrupt_vectors() {
        let mut c = semantic_test_db();
        let profile = "openai|http://localhost:8000|8000|embed-v2";
        let valid_hash = fingerprint(&metadata_for(&c, 1));
        c.execute(
            "INSERT INTO semantic_embeddings VALUES(1,?1,?2,'[1.0,0.0]')",
            rusqlite::params![profile, valid_hash],
        )
        .unwrap();
        c.execute(
            "INSERT INTO semantic_embeddings VALUES(2,?1,'old-fingerprint','[0.0,1.0]')",
            [profile],
        )
        .unwrap();
        c.execute(
            "INSERT INTO semantic_embeddings VALUES(3,?1,?2,'not-json')",
            rusqlite::params![profile, fingerprint(&metadata_for(&c, 3))],
        )
        .unwrap();
        let oversized = format!("[{}]", "x".repeat(MAX_STORED_VECTOR_BYTES));
        c.execute(
            "INSERT INTO semantic_embeddings VALUES(4,?1,?2,?3)",
            rusqlite::params![profile, fingerprint(&metadata_for(&c, 4)), oversized],
        )
        .unwrap();

        let rows = read_semantic_index_batch(&c, 0).unwrap();
        assert_eq!(rows.len(), 4);
        assert!(
            rows[3].4.is_none(),
            "oversized cache payload must not be selected into Rust"
        );
        let (work, skipped) = partition_semantic_index_rows(rows, profile);
        assert_eq!(skipped, 1);
        assert_eq!(
            work.iter().map(|row| row.0).collect::<Vec<_>>(),
            vec![2, 3, 4]
        );
        let expected_hashes = work
            .iter()
            .map(|(id, _, hash)| (*id, hash.clone()))
            .collect::<Vec<_>>();

        assert_eq!(
            store_semantic_embeddings(
                &mut c,
                profile,
                work,
                vec![vec![0.0, 1.0], vec![1.0, 1.0], vec![0.5, 0.5]],
            )
            .unwrap(),
            (3, 0)
        );
        for (id, expected_hash) in expected_hashes {
            let (stored_profile, stored_hash, vector) = stored_cache_row(&c, id);
            assert_eq!(stored_profile, profile);
            assert_eq!(stored_hash, expected_hash);
            assert!(decode_embedding_vector(&vector).is_some());
        }
        assert_eq!(stored_cache_row(&c, 1).1, valid_hash);
    }

    #[test]
    fn database_index_store_rolls_back_a_partially_invalid_batch() {
        let mut c = semantic_test_db();
        let profile = "openai|http://localhost:8000|8000|embed-v2";
        c.execute(
            "INSERT INTO semantic_embeddings VALUES(1,?1,'old-1','[1.0,0.0]'),
             (2,?1,'old-2','[0.0,1.0]')",
            [profile],
        )
        .unwrap();
        let work = vec![
            (1, metadata_for(&c, 1), fingerprint(&metadata_for(&c, 1))),
            (2, metadata_for(&c, 2), fingerprint(&metadata_for(&c, 2))),
        ];
        assert!(store_semantic_embeddings(
            &mut c,
            profile,
            work,
            vec![vec![0.5, 0.5], vec![0.0, 0.0]],
        )
        .is_err());
        assert_eq!(stored_cache_row(&c, 1).1, "old-1");
        assert_eq!(stored_cache_row(&c, 2).1, "old-2");
    }

    #[test]
    fn database_invalid_cache_cleanup_preserves_a_concurrent_rebuild() {
        let mut c = semantic_test_db();
        let profile = "openai|http://localhost:8000|8000|embed-v2";
        c.execute(
            "INSERT INTO semantic_embeddings VALUES
             (1,?1,'observed-stale','not-json'),
             (2,?1,'observed-corrupt','[0.0,0.0]')",
            [profile],
        )
        .unwrap();
        let observed = vec![
            (1, "observed-stale".to_string()),
            (2, "observed-corrupt".to_string()),
        ];
        let refreshed_hash = fingerprint(&metadata_for(&c, 1));
        c.execute(
            "UPDATE semantic_embeddings SET fingerprint=?1,vector='[1.0,0.0]' WHERE asset_id=1",
            [&refreshed_hash],
        )
        .unwrap();

        remove_observed_invalid_embeddings(&mut c, profile, &observed).unwrap();

        assert_eq!(stored_cache_row(&c, 1).1, refreshed_hash);
        assert!(c
            .query_row(
                "SELECT 1 FROM semantic_embeddings WHERE asset_id=2",
                [],
                |_| Ok(())
            )
            .is_err());
    }

    #[test]
    fn metadata_fingerprint_changes_with_tags_and_notes() {
        let c = rusqlite::Connection::open_in_memory().unwrap();
        c.execute_batch(
            "CREATE TABLE assets(id INTEGER PRIMARY KEY,display_name TEXT,description TEXT,notes TEXT);
             CREATE TABLE tags(id INTEGER PRIMARY KEY,name TEXT);
             CREATE TABLE asset_tags(asset_id INTEGER,tag_id INTEGER);
             INSERT INTO assets VALUES(1,'Bracket','Mount','');
             INSERT INTO tags VALUES(1,'hardware');
             INSERT INTO asset_tags VALUES(1,1);",
        ).unwrap();
        let read = || {
            c.query_row(
                &format!("SELECT {META} FROM assets a WHERE a.id=1"),
                [],
                |r| r.get::<_, String>(0),
            )
            .unwrap()
        };
        let initial = fingerprint(&read());
        c.execute("UPDATE tags SET name='fixture' WHERE id=1", [])
            .unwrap();
        let changed = fingerprint(&read());
        assert_ne!(initial, changed);
        c.execute("UPDATE assets SET notes='revised' WHERE id=1", [])
            .unwrap();
        assert_ne!(changed, fingerprint(&read()));
    }

    #[test]
    fn embedding_responses_are_ordered_and_validated() {
        use std::io::{BufRead, BufReader, Write};
        use std::net::TcpListener;
        let _network_guard = NETWORK_TEST_LOCK.lock().unwrap();
        fn response(
            status: &'static str,
            body: &'static str,
        ) -> (u16, std::thread::JoinHandle<()>) {
            let listener = TcpListener::bind("127.0.0.1:0").unwrap();
            let port = listener.local_addr().unwrap().port();
            let thread = std::thread::spawn(move || {
                let (mut stream, _) = listener.accept().unwrap();
                let mut reader = BufReader::new(stream.try_clone().unwrap());
                let mut length = 0;
                loop {
                    let mut line = String::new();
                    reader.read_line(&mut line).unwrap();
                    if line == "\r\n" {
                        break;
                    }
                    if let Some(value) = line.to_ascii_lowercase().strip_prefix("content-length:") {
                        length = value.trim().parse::<usize>().unwrap();
                    }
                }
                let mut input = vec![0; length];
                std::io::Read::read_exact(&mut reader, &mut input).unwrap();
                write!(stream, "HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}", body.len(), body).unwrap();
            });
            (port, thread)
        }
        let config = |port| AiConfig {
            port,
            model: String::new(),
            embedding_model: "test".into(),
            provider: "openai".into(),
            endpoint: String::new(),
            token: String::new(),
            remote_consent: false,
        };
        let (port, thread) = response(
            "200 OK",
            r#"{"data":[{"index":1,"embedding":[0,1]},{"index":0,"embedding":[1,0]}]}"#,
        );
        assert_eq!(
            embed(&config(port), vec!["a".into(), "b".into()]).unwrap(),
            vec![vec![1., 0.], vec![0., 1.]]
        );
        thread.join().unwrap();
        let (port, thread) = response("200 OK", r#"{"data":[{"index":0,"embedding":[0,0]}]}"#);
        assert!(embed(&config(port), vec!["a".into()]).is_err());
        thread.join().unwrap();

        let (port, thread) = response("503 Service Unavailable", "{}");
        let error = request(&config(port), "/v1/embeddings", json!({})).unwrap_err();
        assert!(error.contains("503"));
        thread.join().unwrap();

        let (port, thread) = response("503 Service Unavailable", "{}");
        let error = tauri::async_runtime::block_on(request_for_index(
            &config(port),
            "/v1/embeddings",
            json!({}),
        ))
        .unwrap_err();
        assert!(error.contains("503"));
        thread.join().unwrap();
    }

    #[test]
    fn semantic_index_cancellation_drops_an_in_flight_request() {
        use std::io::{BufRead, BufReader, Write};
        use std::net::TcpListener;
        use std::sync::atomic::Ordering::SeqCst;
        use std::sync::mpsc;
        use std::time::{Duration, Instant};

        let _network_guard = NETWORK_TEST_LOCK.lock().unwrap();
        struct ResetCancellation;
        impl Drop for ResetCancellation {
            fn drop(&mut self) {
                CANCEL.store(false, SeqCst);
            }
        }
        let _reset = ResetCancellation;
        CANCEL.store(false, SeqCst);

        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let port = listener.local_addr().unwrap().port();
        let (accepted_tx, accepted_rx) = mpsc::channel();
        let server = std::thread::spawn(move || {
            let (mut stream, _) = listener.accept().unwrap();
            let mut reader = BufReader::new(stream.try_clone().unwrap());
            let mut length = 0;
            loop {
                let mut line = String::new();
                reader.read_line(&mut line).unwrap();
                if line == "\r\n" {
                    break;
                }
                if let Some(value) = line.to_ascii_lowercase().strip_prefix("content-length:") {
                    length = value.trim().parse::<usize>().unwrap();
                }
            }
            let mut input = vec![0; length];
            std::io::Read::read_exact(&mut reader, &mut input).unwrap();
            accepted_tx.send(()).unwrap();
            std::thread::sleep(Duration::from_millis(700));
            let body = r#"{"data":[{"index":0,"embedding":[1,0]}]}"#;
            let _ = write!(stream, "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}", body.len(), body);
        });
        let cancel = std::thread::spawn(move || {
            accepted_rx.recv().unwrap();
            std::thread::sleep(Duration::from_millis(40));
            CANCEL.store(true, SeqCst);
        });
        let config = AiConfig {
            port,
            model: String::new(),
            embedding_model: "test".into(),
            provider: "openai".into(),
            endpoint: String::new(),
            token: String::new(),
            remote_consent: false,
        };
        let started = Instant::now();
        let result = tauri::async_runtime::block_on(request_for_index(
            &config,
            "/v1/embeddings",
            json!({"input":["fixture"]}),
        ))
        .unwrap();
        assert!(result.is_none());
        assert!(!REQUEST_ACTIVE.load(SeqCst));
        assert!(started.elapsed() < Duration::from_millis(400));
        cancel.join().unwrap();
        server.join().unwrap();
    }
    #[test]
    fn cosine_checks() {
        assert_eq!(cosine(&[1., 0.], &[1., 0.]), Some(1.));
        assert_eq!(cosine(&[0.], &[1.]), None);
        assert_eq!(cosine(&[1.], &[1., 2.]), None);
    }

    #[test]
    fn stored_vectors_are_validated_before_reuse_or_search() {
        let profile = "ollama|http://localhost:11434|11434|embed-model";
        let hash = fingerprint("name description notes tags");
        assert!(cached_embedding_matches(
            Some(profile),
            Some(&hash),
            profile,
            &hash,
            Some("[1.0,0.5]")
        ));
        assert!(!cached_embedding_matches(
            Some(profile),
            Some(&hash),
            profile,
            &hash,
            Some("not-json")
        ));
        assert!(!cached_embedding_matches(
            Some(profile),
            Some(&hash),
            profile,
            &hash,
            Some("[0.0,0.0]")
        ));
        assert!(!cached_embedding_matches(
            Some("different-profile"),
            Some(&hash),
            profile,
            &hash,
            Some("[1.0,0.5]")
        ));
        assert!(!cached_embedding_matches(
            Some(profile),
            Some("stale-fingerprint"),
            profile,
            &hash,
            Some("[1.0,0.5]")
        ));
    }
}
