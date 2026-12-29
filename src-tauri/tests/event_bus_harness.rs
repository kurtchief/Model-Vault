use tauri::{Emitter, Listener};

#[test]
fn mock_runtime_delivers_a_serializable_event_payload() {
    let app = tauri::test::mock_app();
    let (sender, receiver) = std::sync::mpsc::channel();
    let listener = app.listen("modelvault-test-event", move |event| {
        let _ = sender.send(event.payload().to_string());
    });

    app.emit(
        "modelvault-test-event",
        serde_json::json!({ "processed": 2, "complete": false }),
    )
    .unwrap();

    let payload: serde_json::Value = serde_json::from_str(
        &receiver
            .recv_timeout(std::time::Duration::from_secs(1))
            .expect("event should be delivered to the registered listener"),
    )
    .unwrap();
    assert_eq!(
        payload,
        serde_json::json!({ "processed": 2, "complete": false })
    );
    app.unlisten(listener);
}
