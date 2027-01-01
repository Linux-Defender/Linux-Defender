use linux_defender_core::common::{Context, Paths};
use linux_defender_core::dispatch;
use serde_json::json;
use std::path::PathBuf;
use std::process::Command;
use uuid::Uuid;

struct TestContext {
    root: PathBuf,
    context: Context,
}

impl TestContext {
    fn new() -> Self {
        let root = std::env::temp_dir().join(format!("linux-defender-clamav-{}", Uuid::new_v4()));
        let paths = Paths {
            home: root.join("home"),
            config_dir: root.join("config/linux-defender"),
            data_dir: root.join("data/linux-defender"),
        };
        Self {
            context: Context::with_paths(paths).expect("context"),
            root,
        }
    }
}

impl Drop for TestContext {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.root);
    }
}

fn host_has_tool(tool: &str) -> bool {
    Command::new(tool)
        .arg("--version")
        .output()
        .is_ok_and(|output| output.status.success())
}

#[test]
fn config_report_returns_redacted_host_diagnostics_when_clamconf_is_available() {
    if !host_has_tool("clamconf") {
        return;
    }
    let fixture = TestContext::new();
    let result = dispatch(
        &fixture.context,
        "clamav.config_report",
        json!({"full": false}),
    )
    .expect("clamconf report");
    assert_eq!(result["success"], true);
    let content = result["content"].as_str().unwrap_or_default();
    assert!(!content.trim().is_empty());
}

#[test]
fn signature_tools_report_bounded_host_results_when_sigtool_is_available() {
    if !host_has_tool("sigtool") {
        return;
    }
    let fixture = TestContext::new();
    match dispatch(&fixture.context, "clamav.signature_info", json!({})) {
        Ok(result) => {
            assert_eq!(result["success"], true);
            assert!(result["signatures"].is_array());
        }
        Err(error) => {
            assert!(
                error.contains("database directory"),
                "unexpected sigtool error: {error}"
            );
        }
    }
    let search = dispatch(
        &fixture.context,
        "clamav.signature_search",
        json!({"query": "Eicar"}),
    );
    match search {
        Ok(result) => {
            assert_eq!(result["success"], true);
            assert!(result["content"].is_string());
        }
        Err(error) => {
            assert!(
                error.contains("database directory"),
                "unexpected search error: {error}"
            );
        }
    }
}

#[test]
fn daemon_monitor_never_exposes_an_unbounded_or_missing_result() {
    let fixture = TestContext::new();
    let result = dispatch(&fixture.context, "clamav.daemon_monitor", json!({}))
        .expect("daemon monitor payload");
    assert!(result["available"].is_boolean());
    assert!(result["connected"].is_boolean());
    if result["available"] == true {
        assert!(result["stats"]
            .as_str()
            .is_some_and(|stats| !stats.is_empty()));
    } else {
        assert!(result["detail"]
            .as_str()
            .is_some_and(|detail| !detail.is_empty()));
    }
}

#[test]
fn file_hash_hashes_a_selected_regular_file_without_uploading_it() {
    if !host_has_tool("sigtool") {
        return;
    }
    let fixture = TestContext::new();
    std::fs::create_dir_all(&fixture.root).unwrap();
    let sample = fixture.root.join("sample.txt");
    std::fs::write(&sample, b"linux-defender-hash-test").unwrap();
    let result = dispatch(
        &fixture.context,
        "clamav.file_hash",
        json!({"path": sample.to_string_lossy(), "algorithm": "sha256"}),
    )
    .expect("sigtool hash");
    assert_eq!(result["success"], true);
    assert_eq!(result["algorithm"], "sha256");
    assert!(result["content"]
        .as_str()
        .is_some_and(|content| content.contains("sample.txt")));
}

#[test]
fn submit_refuses_without_explicit_confirmation_before_running_clamsubmit() {
    let fixture = TestContext::new();
    let error = dispatch(
        &fixture.context,
        "clamav.submit",
        json!({
            "kind": "false_negative",
            "path": "/tmp/sample",
            "email": "analyst@example.org",
            "name": "Analyst"
        }),
    )
    .expect_err("unconfirmed submit must fail");
    assert!(error.contains("explicit confirmation"), "{error}");
}

#[test]
fn on_access_log_read_returns_a_structured_bounded_payload() {
    let fixture = TestContext::new();
    let result = dispatch(&fixture.context, "logs.on_access", json!({"lines": 20}))
        .expect("on-access log payload");
    assert!(result["success"].is_boolean());
    assert!(result["content"].is_string());
    assert!(result["detections"].is_u64());
    assert!(result["source"].is_string() || result["source"].is_null());
}
