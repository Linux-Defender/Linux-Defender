//! Regression tests for the zbus 5 D-Bus header parsing fixes
//! (RUSTSEC-2026-0724/0740/0741).
//!
//! zbus 5.19.2 is still pulled in by ksni, secret-service 5 and two Tauri
//! plugins. It ignores unknown header field codes and unknown flag bits as the
//! D-Bus specification asks, so one peer cannot cut the connection off by
//! sending them. The workspace and fuzz lockfiles stay on patched releases.

use zbus5::{
    message::Flags,
    zvariant::{
        serialized::{Context, Data},
        Endian,
    },
    Message,
};

fn message_bytes(extra_field_code: Option<u8>, flags: u8) -> Vec<u8> {
    let mut fields = Vec::new();

    // Path field: code 1, signature 'o', value "/".
    fields.extend_from_slice(&[1, 1, b'o', 0]);
    fields.extend_from_slice(&1u32.to_le_bytes());
    fields.extend_from_slice(b"/\0");
    fields.extend_from_slice(&[0; 6]);

    // Member field: code 3, signature 's', value "Ping". The array length excludes
    // trailing struct padding; the next struct starts on the next 8-byte boundary.
    fields.extend_from_slice(&[3, 1, b's', 0]);
    fields.extend_from_slice(&4u32.to_le_bytes());
    fields.extend_from_slice(b"Ping\0");
    assert_eq!(fields.len(), 29);

    if let Some(code) = extra_field_code {
        fields.resize(fields.len().next_multiple_of(8), 0);
        // Extra header field: code, signature 'u', value 42.
        fields.extend_from_slice(&[code, 1, b'u', 0]);
        fields.extend_from_slice(&42u32.to_le_bytes());
    }

    let mut bytes = vec![b'l', 1, flags, 1];
    bytes.extend_from_slice(&0u32.to_le_bytes()); // body length
    bytes.extend_from_slice(&1u32.to_le_bytes()); // serial number
    bytes.extend_from_slice(&(fields.len() as u32).to_le_bytes());
    bytes.extend_from_slice(&fields);
    // The body starts on the next 8-byte boundary after the header.
    bytes.resize(bytes.len().next_multiple_of(8), 0);
    bytes
}

fn parse(bytes: Vec<u8>) -> zbus5::Result<Message> {
    let leaked: &'static mut [u8] = Box::leak(bytes.into_boxed_slice());
    let data = Data::new(&*leaked, Context::new_dbus(Endian::Little, 0));
    // SAFETY: the bytes are a whole, aligned D-Bus message built by the test.
    unsafe { Message::from_bytes(data) }
}

#[test]
fn unknown_header_field_and_flag_bits_are_ignored() {
    // 0x1 is NoReplyExpected; 0x8 and 0x80 are not defined flags.
    let message =
        parse(message_bytes(Some(10), 0x89)).expect("unknown fields/flags must be ignored");

    assert_eq!(message.header().path().unwrap().to_string(), "/");
    assert_eq!(message.header().member().unwrap().to_string(), "Ping");
    assert!(message
        .primary_header()
        .flags()
        .contains(Flags::NoReplyExpected));
    assert_eq!(message.primary_header().flags().bits(), 0x1);
}

#[test]
fn known_flags_still_round_trip() {
    let message = parse(message_bytes(None, 0x1)).expect("ordinary method call must parse");
    assert_eq!(message.header().path().unwrap().to_string(), "/");
    assert_eq!(message.header().member().unwrap().to_string(), "Ping");
    assert_eq!(message.primary_header().flags().bits(), 0x1);
}

#[test]
fn zero_header_field_code_is_still_invalid() {
    assert!(parse(message_bytes(Some(0), 0x1)).is_err());
}
