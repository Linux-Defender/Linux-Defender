#!/usr/bin/env bash
# Prove the tray icon works on a LIVE desktop session, not just in unit tests.
#
# The Rust tests in desktop/src-tauri/src/tray.rs cover the menu model and the
# event mapping. This script covers the half they cannot: that a real Status
# Notifier Item registers with the session's watcher, publishes its menu over
# DBusMenu, and delivers a click back into Rust.
#
# It builds a throwaway probe crate (ksni, the same crate the app uses, but no
# GTK or WebKit), runs it on the current session bus, then uses dbus-python to
# read the watcher's item list, open the menu, click the item, and read the
# probe's output. Nothing touches the real app, the real tray, or the network.
#
# Usage:
#   bash scripts/verify-tray-session.sh
#   DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus \
#     bash scripts/verify-tray-session.sh        # from a shell without a bus
#
# Exits 0 only when the item registered, the menu listed, and the click fired.
# Exits 77 (skip) when there is no session bus, no StatusNotifierWatcher, no
# dbus-python, or no cargo — the caller can treat that as "not applicable".
set -uo pipefail

skip() { echo "SKIP: $*"; exit 77; }
fail() { echo "FAIL: $*" >&2; exit 1; }

command -v cargo >/dev/null 2>&1 || skip "cargo is not installed"
command -v dbus-send >/dev/null 2>&1 || skip "dbus tools are not installed"
python3 -c 'import dbus' 2>/dev/null || skip "python3 dbus bindings are not installed"
[ -n "${DBUS_SESSION_BUS_ADDRESS:-}" ] || skip "no DBUS_SESSION_BUS_ADDRESS (not a desktop session)"

KSKI_VERSION="${KSKI_VERSION:-0.3.8}"
work=$(mktemp -d "${TMPDIR:-/tmp}/ld-tray-probe.XXXXXX")
probe_pid=""
cleanup() {
    [ -n "$probe_pid" ] && kill "$probe_pid" 2>/dev/null
    rm -rf -- "$work"
}
trap cleanup EXIT

cat >"$work/Cargo.toml" <<EOF
[package]
name = "ld-tray-probe"
version = "0.0.0"
edition = "2021"

[dependencies]
ksni = { version = "=$KSKI_VERSION", features = ["blocking"] }
EOF

mkdir -p "$work/src"
cat >"$work/src/main.rs" <<'EOF'
// Minimal StatusNotifierItem: one menu entry that prints when clicked.

struct Probe;

impl ksni::Tray for Probe {
    fn id(&self) -> String {
        "linux-defender-tray-probe".into()
    }
    fn title(&self) -> String {
        "Linux Defender tray probe".into()
    }
    fn icon_name(&self) -> String {
        "security-high".into()
    }
    fn activate(&mut self, _x: i32, _y: i32) {
        println!("ACTIVATE");
    }
    fn menu(&self) -> Vec<ksni::MenuItem<Self>> {
        vec![ksni::menu::StandardItem {
            label: "Probe Item".into(),
            activate: Box::new(|_| println!("CLICKED")),
            ..Default::default()
        }
        .into()]
    }
}

fn main() {
    match ksni::blocking::TrayMethods::spawn(Probe) {
        Ok(handle) => {
            println!("REGISTERED");
            std::thread::sleep(std::time::Duration::from_secs(120));
            let _ = handle.shutdown();
        }
        Err(error) => {
            eprintln!("SPAWN FAILED: {error}");
            std::process::exit(2);
        }
    }
}
EOF

echo "Building probe with ksni $KSKI_VERSION..."
if ! cargo build --quiet --manifest-path "$work/Cargo.toml" >"$work/build.log" 2>&1; then
    cat "$work/build.log" >&2
    fail "probe crate did not build"
fi

# The watcher must be on the bus before an item can be hosted by it.
watcher=$(dbus-send --session --dest=org.freedesktop.DBus --type=method_call --print-reply \
    /org/freedesktop/DBus org.freedesktop.DBus.NameHasOwner \
    string:org.kde.StatusNotifierWatcher 2>/dev/null | awk '/boolean/ {print $2}')
[ "$watcher" = "true" ] || skip "no org.kde.StatusNotifierWatcher on this session (no tray host)"

"$work/target/debug/ld-tray-probe" >"$work/probe.log" 2>&1 &
probe_pid=$!
for _ in $(seq 1 50); do
    grep -q REGISTERED "$work/probe.log" 2>/dev/null && break
    kill -0 "$probe_pid" 2>/dev/null || break
    sleep 0.1
done
grep -q REGISTERED "$work/probe.log" || { cat "$work/probe.log" >&2; fail "probe item never registered"; }
echo "PASS: item registered with org.kde.StatusNotifierWatcher"

clicked=$(python3 - "$probe_pid" <<'PY'
import sys
import dbus

pid = sys.argv[1]
bus = dbus.SessionBus()
watcher = bus.get_object("org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher")
props = "org.freedesktop.DBus.Properties"
items = [str(i) for i in watcher.Get(
    "org.kde.StatusNotifierWatcher", "RegisteredStatusNotifierItems", dbus_interface=props)]
# Only our own item: the session may host the user's real tray icons too.
own = [i for i in items if i.startswith("org.kde.StatusNotifierItem-") and "/" in i]
if not own:
    print("no StatusNotifierItem names in the watcher list")
    raise SystemExit(1)
name = None
for candidate in own:
    service, path = candidate.split("/", 1)
    try:
        owner = str(bus.get_object("org.freedesktop.DBus", "/org/freedesktop/DBus").GetNameOwner(
            service, dbus_interface=props))
    except dbus.exceptions.DBusException:
        continue
    if owner.split(".")[-1] == str(pid) or owner == f":1.{pid}":
        name = (service, path)
if name is None:
    # NameOwner is a unique name, not the PID; fall back to the newest item.
    name = own[-1].split("/", 1)
service, path = name
item = bus.get_object(service, "/" + path)
menu_path = str(item.Get("org.kde.StatusNotifierItem", "Menu", dbus_interface=props))
menu = bus.get_object(service, menu_path)
root = int(menu.GetLayout(0, 0, [], dbus_interface="com.canonical.dbusmenu")[1][0])
tree = menu.GetLayout(1, root, [], dbus_interface="com.canonical.dbusmenu")

def leaves(node):
    item_id, properties, children = node[0], node[1], node[2]
    if "label" in properties:
        yield int(item_id), str(properties["label"])
    for child in children:
        yield from leaves(child)

items = list(leaves(tree[1]))
if not items:
    print("menu published no labelled items")
    raise SystemExit(1)
print("menu items:", ", ".join(f"{label!r}" for _, label in items))
target = next((item_id for item_id, label in items if label == "Probe Item"), None)
if target is None:
    print("the probe's own menu item is missing")
    raise SystemExit(1)
menu.Event(target, "clicked", dbus.Int32(0), dbus.UInt32(0), dbus_interface="com.canonical.dbusmenu")
PY
)
status=$?
echo "$clicked"
[ $status -eq 0 ] || fail "could not open the menu or click the item"
echo "PASS: menu published over DBusMenu and a click was dispatched"

for _ in $(seq 1 50); do
    grep -q CLICKED "$work/probe.log" && break
    sleep 0.1
done
if grep -q CLICKED "$work/probe.log"; then
    echo "PASS: the click reached the Rust handler"
else
    fail "the click never reached the Rust handler"
fi

echo "Tray verified on this live session."
