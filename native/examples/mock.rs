// Tests start an isolated session bus. Never replace an existing Plasma service.
use dbus::{
    blocking::Connection,
    channel::{MatchingReceiver, Sender},
    message::MatchRule,
};
use std::{fs, io::Write, time::Duration};
fn main() -> dusk::Result<()> {
    let conn = Connection::new_session()?;
    if conn.request_name("org.kde.plasmashell", false, false, true)?
        != dbus::blocking::stdintf::org_freedesktop_dbus::RequestNameReply::PrimaryOwner
    {
        return Err("Mock bus is not isolated".into());
    }
    let root = dusk::home();
    conn.start_receive(
        MatchRule::new_method_call(),
        Box::new(move |msg, c| {
            let js = msg.get1::<&str>().unwrap();
            let mut log = fs::OpenOptions::new()
                .append(true)
                .create(true)
                .open(root.join("calls"))
                .unwrap();
            let text = if js.contains("function readTree") {
                writeln!(log, "read").unwrap();
                fs::read_to_string(root.join("panels")).unwrap()
            } else if js.contains("var geometry") {
                r#"[{"screen":0,"x":0,"y":0,"width":2743,"height":1543}]"#.to_owned()
            } else if js.starts_with("var profile=") {
                writeln!(log, "write").unwrap();
                if root.join("accept").exists() {
                    let (v, _) = js
                        .strip_prefix("var profile=")
                        .unwrap()
                        .split_once("; var destinationIds=")
                        .unwrap();
                    let mut value: serde_json::Value = serde_json::from_str(v).unwrap();
                    value["id"] = 8.into();
                    value["screen"] = 0.into();
                    fs::write(root.join("panels"), serde_json::json!([value]).to_string()).unwrap();
                }
                String::new()
            } else {
                panic!("unexpected call")
            };
            c.send(msg.method_return().append1(text)).unwrap();
            true
        }),
    );
    fs::write(dusk::home().join("ready"), "")?;
    loop {
        conn.process(Duration::from_secs(2))?;
    }
}
