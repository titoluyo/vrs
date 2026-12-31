use super::*;
use vrs_editor::Command;
#[test]
fn utf16_boundaries() {
    let mut e = Editor::default();
    e.execute(Command::Insert("a\r\n🌍e\u{301}z".into()))
        .unwrap();
    let at = |n| position(&e, &json!({"line":1,"character":n}));
    assert_eq!(at(0), Some(Position(2)));
    assert_eq!(at(1), None);
    assert_eq!(at(2), Some(Position(3)));
    assert_eq!(at(3), None);
    assert_eq!(at(4), Some(Position(4)));
    assert_eq!(at(6), None);
}

type Result = std::result::Result<(), Box<dyn std::error::Error>>;

#[test]
fn delayed_responses_require_current_revision_selection_and_view() -> Result {
    let dir = tempfile::tempdir()?;
    let root = dir.path().canonicalize()?;
    let mut tabs = Workspace::default();
    tabs.save(&root.join("lib.rs"))?;
    let (pipe, outgoing, incoming) = Transport::pair();
    let mut client = Client::connect(&root, pipe)?;
    assert_eq!(outgoing.try_recv()?["method"], "initialize");
    incoming.send(Ok(json!({"id":1,"result":{"capabilities":{}}})))?;
    client.poll(&tabs, false)?;
    assert_eq!(outgoing.try_recv()?["method"], "initialized");
    assert_eq!(outgoing.try_recv()?["method"], "textDocument/didOpen");

    let reply = |id| incoming.send(Ok(json!({"id":id, "result":[{"label":"saludo"}]})));
    client.request(&tabs, Query::Complete)?;
    reply(client.sequence)?;
    // El cursor vuelve a la posición inicial, pero ya cambió la revisión.
    tabs.execute(Command::Insert("x".into()))?;
    tabs.execute(Command::Undo)?;
    assert!(client.poll(&tabs, false)?.response.is_none());
    assert!(!client.pending());

    tabs.execute(Command::Insert("sa".into()))?;
    client.request(&tabs, Query::Complete)?;
    reply(client.sequence)?;
    tabs.execute(Command::SelectAll)?;
    assert!(client.poll(&tabs, false)?.response.is_none());

    client.request(&tabs, Query::Complete)?;
    reply(client.sequence)?;
    tabs.split();
    assert!(client.poll(&tabs, false)?.response.is_none());

    client.request(&tabs, Query::Complete)?;
    reply(client.sequence)?;
    assert!(client.poll(&tabs, true)?.response.is_none());
    assert!(!client.pending());

    client.request(&tabs, Query::Complete)?;
    let superseded = client.sequence;
    client.request(&tabs, Query::Complete)?;
    reply(superseded)?;
    let update = client.poll(&tabs, false)?;
    assert!(update.response.is_none() && update.next_poll.is_some());
    reply(client.sequence)?;
    let Some(Response::Completion(items)) = client.poll(&tabs, false)?.response else {
        panic!("Falta la respuesta vigente");
    };
    assert_eq!(items.labels().next(), Some("saludo"));
    tabs.execute(Command::Insert("otro".into()))?;
    assert!(items.choose(0, &client, &tabs).is_none());
    Ok(())
}

#[test]
fn diagnostics_and_polling_are_bounded_and_versioned() -> Result {
    let dir = tempfile::tempdir()?;
    let root = dir.path().canonicalize()?;
    let mut tabs = Workspace::default();
    tabs.save(&root.join("lib.rs"))?;
    let (pipe, _outgoing, incoming) = Transport::pair();
    let mut client = Client::connect(&root, pipe)?;
    assert!(client.poll(&tabs, false)?.next_poll.is_some());
    incoming.send(Ok(json!({"id":1,"result":{"capabilities":{}}})))?;
    assert!(client.poll(&tabs, false)?.next_poll.is_none());
    let url = uri(tabs.current().path().ok_or("sin ruta")?)?;
    let publish = |version| {
        incoming.send(Ok(json!({
        "method":"textDocument/publishDiagnostics",
        "params":{"uri":url,"version":version,"diagnostics":vec![json!({"message":"error","severity":1});501]}
    })))
    };
    publish(1)?;
    client.poll(&tabs, false)?;
    assert_eq!(client.diagnostics(&tabs).len(), 500);
    tabs.execute(Command::Insert("nuevo".into()))?;
    assert!(client.diagnostics(&tabs).is_empty());
    client.poll(&tabs, false)?;
    publish(1)?;
    client.poll(&tabs, false)?;
    assert!(client.diagnostics(&tabs).is_empty());
    publish(2)?;
    client.poll(&tabs, false)?;
    assert_eq!(client.diagnostics(&tabs)[0].message(), "error");
    for _ in 0..64 {
        incoming.try_send(Ok(json!({"method":"window/logMessage"})))?;
    }
    assert_eq!(client.poll(&tabs, false)?.next_poll, Some(Duration::ZERO));
    assert!(client.poll(&tabs, false)?.next_poll.is_none());
    Ok(())
}

#[test]
fn show_message_preserves_the_most_severe_notice_and_ignores_logs() -> Result {
    let dir = tempfile::tempdir()?;
    let tabs = Workspace::default();
    let (pipe, _outgoing, incoming) = Transport::pair();
    let mut client = Client::connect(dir.path(), pipe)?;
    incoming.send(Ok(json!({"id":1,"result":{"capabilities":{}}})))?;
    let notice = |kind, text| {
        incoming.send(Ok(json!({"method":"window/showMessage",
            "params":{"type":kind,"message":text}})))
    };
    notice(2, "Aviso")?;
    notice(1, "No se pudo cargar\n el proyecto 東京")?;
    notice(3, "Información")?;
    let Some(Response::Message(text)) = client.poll(&tabs, true)?.response else {
        panic!("Falta el aviso de carga");
    };
    assert_eq!(
        text,
        "rust-analyzer · Error · No se pudo cargar el proyecto 東京"
    );
    assert!(client.ready());
    notice(1, "   ")?;
    notice(0, "Inválido")?;
    notice(4, "Traza")?;
    incoming.send(Ok(json!({"method":"window/logMessage",
        "params":{"type":1,"message":"Registro"}})))?;
    assert!(client.poll(&tabs, false)?.response.is_none());
    Ok(())
}

#[test]
fn completion_and_notification_in_one_batch_are_both_delivered() -> Result {
    let dir = tempfile::tempdir()?;
    let root = dir.path().canonicalize()?;
    let mut tabs = Workspace::default();
    tabs.save(&root.join("lib.rs"))?;
    let (pipe, _outgoing, incoming) = Transport::pair();
    let mut client = Client::connect(&root, pipe)?;
    incoming.send(Ok(json!({"id":1,"result":{"capabilities":{}}})))?;
    client.poll(&tabs, false)?;
    client.request(&tabs, Query::Complete)?;
    incoming.send(Ok(json!({"method":"window/showMessage",
        "params":{"type":2,"message":"Aviso del servidor"}})))?;
    incoming.send(Ok(
        json!({"id":client.sequence, "result":[{"label":"saludo"}]}),
    ))?;
    let update = client.poll(&tabs, false)?;
    let Some(Response::Completion(items)) = update.response else {
        panic!("Faltan sugerencias");
    };
    assert_eq!(update.next_poll, Some(Duration::ZERO));
    let update = client.poll(&tabs, false)?;
    assert!(matches!(update.response, Some(Response::Message(text))
        if text == "rust-analyzer · Aviso · Aviso del servidor"));
    assert!(update.next_poll.is_none());
    assert!(items.current(&client, &tabs));
    assert!(client.poll(&tabs, false)?.response.is_none());
    Ok(())
}
