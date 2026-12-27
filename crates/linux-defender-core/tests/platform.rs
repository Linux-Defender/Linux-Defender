use std::{
    fs,
    path::PathBuf,
    time::{SystemTime, UNIX_EPOCH},
};

use linux_defender_core::platform::{
    device_job_id, install_integration_at, integration_status_at, remove_integration_at,
    DeviceScanPolicy, DeviceType, IntegrationPaths, MountInfo,
};

#[test]
fn bundled_integrations_show_linux_defender_brand_and_valid_dolphin_action() {
    let dolphin = include_str!(
        "../assets/integrations/io.github.linux_defender.linux-defender.service.desktop"
    );
    let nemo =
        include_str!("../assets/integrations/io.github.linux_defender.linux-defender.nemo_action");
    assert!(dolphin.contains("Name=Linux Defender Scanner"));
    assert!(dolphin.contains("Actions=ScanWithLinuxDefender;"));
    assert!(dolphin.contains("[Desktop Action ScanWithLinuxDefender]"));
    assert!(dolphin.contains("Name=Scan with Linux Defender"));
    assert!(nemo.contains("Name=Scan with Linux Defender"));
    assert!(!dolphin.contains("ClamTk"));
    assert!(!nemo.contains("ClamTk"));
}

#[test]
fn bundled_integrations_expose_all_file_types_and_required_desktop_keys() {
    let dolphin = include_str!(
        "../assets/integrations/io.github.linux_defender.linux-defender.service.desktop"
    );
    let virustotal = include_str!(
        "../assets/integrations/io.github.linux_defender.linux-defender-virustotal.desktop"
    );
    let nemo =
        include_str!("../assets/integrations/io.github.linux_defender.linux-defender.nemo_action");

    assert!(dolphin.contains("MimeType=all/allfiles;inode/directory;"));
    assert!(virustotal.contains("MimeType=all/allfiles;"));
    for entry in [dolphin, virustotal] {
        assert!(entry.contains("Type=Service"));
        assert!(entry.contains("ServiceTypes=KonqPopupMenu/Plugin"));
        assert!(entry.contains("X-KDE-Priority=TopLevel"));
        assert!(entry.contains("%F"));
    }
    assert!(nemo.contains("Selection=any"));
    assert!(nemo.contains("Exec=flatpak run io.github.linux_defender.linux-defender %F"));
}

fn temporary_share(name: &str) -> PathBuf {
    let nonce = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("clock before unix epoch")
        .as_nanos();
    let root = std::env::temp_dir().join(format!(
        "linux-defender-platform-{name}-{}-{nonce}",
        std::process::id()
    ));
    fs::create_dir_all(&root).expect("create temporary integration root");
    root
}

fn paths(root: PathBuf, kde_session_version: Option<&str>) -> IntegrationPaths {
    IntegrationPaths {
        local_share: root,
        flatpak: true,
        kde_session_version: kde_session_version.map(str::to_owned),
    }
}

fn status(paths: &IntegrationPaths, manager: &str) -> String {
    integration_status_at(paths, manager)
        .expect("inspect integration")
        .get("status")
        .and_then(serde_json::Value::as_str)
        .expect("status string")
        .to_owned()
}

#[test]
fn device_policy_filters_type_size_unknown_size_and_battery() {
    let removable = MountInfo {
        mount_point: "/media/usb".to_owned(),
        device_name: "USB".to_owned(),
        device_type: DeviceType::Removable,
        volume_uuid: "usb-1".to_owned(),
        size_bytes: 0,
    };
    let policy = DeviceScanPolicy {
        enabled: true,
        allowed_types: vec![DeviceType::Removable, DeviceType::External],
        max_size_gb: 32,
        skip_on_battery: true,
        on_battery: false,
    };
    assert!(policy.permits(&removable), "unknown size must fail open");

    let too_large = MountInfo {
        size_bytes: 33 * 1024 * 1024 * 1024,
        ..removable.clone()
    };
    assert!(!policy.permits(&too_large));
    assert!(!DeviceScanPolicy {
        on_battery: true,
        ..policy.clone()
    }
    .permits(&removable));
    assert!(!DeviceScanPolicy {
        allowed_types: vec![DeviceType::External],
        ..policy
    }
    .permits(&removable));
}

#[test]
fn nemo_install_repair_and_remove_are_stateful_and_idempotent() {
    let root = temporary_share("nemo");
    let paths = paths(root.clone(), None);
    assert_eq!(status(&paths, "nemo"), "not_installed");

    install_integration_at(&paths, "nemo", false).expect("install nemo integration");
    assert_eq!(status(&paths, "nemo"), "installed");
    assert!(root
        .join("nemo/actions/io.github.linux_defender.linux-defender.nemo_action")
        .is_file());

    fs::remove_file(
        root.join("nemo/actions/io.github.linux_defender.linux-defender-virustotal.nemo_action"),
    )
    .expect("make partial installation");
    assert_eq!(status(&paths, "nemo"), "partial");
    install_integration_at(&paths, "nemo", true).expect("repair only missing nemo asset");
    assert_eq!(status(&paths, "nemo"), "installed");

    remove_integration_at(&paths, "nemo").expect("remove nemo integration");
    remove_integration_at(&paths, "nemo").expect("idempotent remove");
    assert_eq!(status(&paths, "nemo"), "not_installed");
    fs::remove_dir_all(root).expect("remove temporary integration root");
}

#[test]
fn nemo_repair_restores_modified_managed_asset_bytes() {
    let root = temporary_share("nemo-repair");
    let paths = paths(root.clone(), None);
    install_integration_at(&paths, "nemo", false).expect("install nemo integration");

    let action = root.join("nemo/actions/io.github.linux_defender.linux-defender.nemo_action");
    fs::write(&action, b"[Nemo Action]\nName=Stale\n").expect("simulate a stale managed asset");
    assert_eq!(status(&paths, "nemo"), "installed");

    install_integration_at(&paths, "nemo", true).expect("repair stale asset bytes");
    assert_eq!(
        fs::read(&action).expect("read repaired asset"),
        include_bytes!(
            "../assets/integrations/io.github.linux_defender.linux-defender.nemo_action"
        )
        .to_vec()
    );
    fs::remove_dir_all(root).expect("remove temporary integration root");
}

#[test]
fn dolphin_repair_migrates_stale_legacy_service_menu() {
    let root = temporary_share("dolphin");
    let legacy = paths(root.clone(), Some("5"));
    install_integration_at(&legacy, "dolphin", false).expect("install legacy dolphin menu");

    let modern = paths(root.clone(), Some("6"));
    assert_eq!(status(&modern, "dolphin"), "partial");
    install_integration_at(&modern, "dolphin", true).expect("repair dolphin into modern directory");
    assert_eq!(status(&modern, "dolphin"), "installed");
    assert!(root
        .join("kio/servicemenus/io.github.linux_defender.linux-defender.service.desktop")
        .is_file());
    assert!(!root
        .join("kservices5/ServiceMenus/io.github.linux_defender.linux-defender.service.desktop")
        .exists());
    fs::remove_dir_all(root).expect("remove temporary integration root");
}

#[test]
fn nautilus_install_renames_the_managed_scan_script_and_removes_legacy_label() {
    let root = temporary_share("nautilus");
    let paths = paths(root.clone(), None);
    let scripts = root.join("nautilus/scripts");
    fs::create_dir_all(&scripts).expect("create existing Nautilus scripts directory");
    fs::write(scripts.join("Scan with ClamUI"), b"managed legacy launcher")
        .expect("write legacy launcher");

    install_integration_at(&paths, "nautilus", false).expect("install branded Nautilus actions");
    assert!(scripts.join("Scan with Linux Defender").is_file());
    assert!(!scripts.join("Scan with ClamUI").exists());

    remove_integration_at(&paths, "nautilus").expect("remove Nautilus integration");
    fs::remove_dir_all(root).expect("remove temporary integration root");
}

#[test]
fn thunar_sendto_installs_multi_file_scan_and_explicit_virustotal_actions() {
    let root = temporary_share("thunar");
    let paths = paths(root.clone(), None);
    assert_eq!(status(&paths, "thunar"), "not_installed");

    install_integration_at(&paths, "thunar", false).expect("install Thunar Send To actions");
    assert_eq!(status(&paths, "thunar"), "installed");

    let scan = fs::read_to_string(
        root.join("Thunar/sendto/io.github.linux_defender.linux-defender.thunar-scan.desktop"),
    )
    .expect("read Thunar scanner action");
    assert!(scan.contains("Exec=flatpak run io.github.linux_defender.linux-defender %F"));

    let virustotal =
        fs::read_to_string(root.join(
            "Thunar/sendto/io.github.linux_defender.linux-defender.thunar-virustotal.desktop",
        ))
        .expect("read Thunar VirusTotal action");
    assert!(virustotal.contains("--virustotal %F"));

    remove_integration_at(&paths, "thunar").expect("remove Thunar actions");
    assert_eq!(status(&paths, "thunar"), "not_installed");
    fs::remove_dir_all(root).expect("remove temporary integration root");
}

#[cfg(unix)]
#[test]
fn installation_rejects_a_symlinked_destination_parent() {
    use std::os::unix::fs::symlink;

    let root = temporary_share("symlink");
    let outside = temporary_share("outside");
    symlink(&outside, root.join("nemo")).expect("create unsafe destination symlink");
    let paths = paths(root.clone(), None);
    let error =
        install_integration_at(&paths, "nemo", false).expect_err("reject symlink destination");
    assert!(error.contains("symlink"));
    fs::remove_dir_all(root).expect("remove temporary integration root");
    assert!(
        !outside.join("actions").exists(),
        "validation must reject the symlink before creating directories through it"
    );
    fs::remove_dir_all(outside).expect("remove temporary external root");
}

#[test]
fn cloned_volume_uuids_receive_distinct_mount_generation_jobs() {
    let first = MountInfo {
        mount_point: "/media/first".to_owned(),
        device_name: "first".to_owned(),
        device_type: DeviceType::Removable,
        volume_uuid: "cloned-filesystem".to_owned(),
        size_bytes: 0,
    };
    let second = MountInfo {
        mount_point: "/media/second".to_owned(),
        ..first.clone()
    };
    assert_ne!(device_job_id(&first, 7), device_job_id(&second, 8));
    assert_ne!(device_job_id(&first, 7), device_job_id(&second, 7));
}

#[cfg(unix)]
#[test]
fn removal_rejects_symlinked_managed_parent_without_touching_target() {
    use std::os::unix::fs::symlink;

    let root = temporary_share("remove-symlink");
    let outside = temporary_share("remove-outside");
    let actions = outside.join("actions");
    fs::create_dir_all(&actions).expect("create external actions");
    let protected = actions.join("io.github.linux_defender.linux-defender.nemo_action");
    fs::write(&protected, b"external integration").expect("create protected external file");
    symlink(&outside, root.join("nemo")).expect("create unsafe managed parent");

    let paths = paths(root.clone(), None);
    assert!(remove_integration_at(&paths, "nemo").is_err());
    assert_eq!(
        fs::read(&protected).expect("external file remains"),
        b"external integration"
    );

    fs::remove_dir_all(root).expect("remove temporary integration root");
    fs::remove_dir_all(outside).expect("remove temporary external root");
}

/// Fedora Atomic (Silverblue, Kinoite, Bazzite) links /home to var/home, so the
/// integration root reached through $HOME has a symlinked ancestor (clamui#566).
/// Walking it from / with O_NOFOLLOW failed with ENOTDIR, so no file manager
/// integration could be installed or removed on those systems.
#[cfg(unix)]
#[test]
fn installation_follows_symlinks_above_the_integration_root() {
    use std::os::unix::fs::symlink;

    let base = temporary_share("atomic-home");
    let var_home = base.join("var/home");
    fs::create_dir_all(var_home.join("user")).expect("create real home");
    symlink("var/home", base.join("home")).expect("link home to var/home");
    let local_share = base.join("home/user/.local/share");

    for (manager, installed) in [
        (
            "dolphin",
            "kio/servicemenus/io.github.linux_defender.linux-defender.service.desktop",
        ),
        (
            "nemo",
            "nemo/actions/io.github.linux_defender.linux-defender.nemo_action",
        ),
        ("nautilus", "nautilus/scripts/Scan with Linux Defender"),
    ] {
        let paths = paths(local_share.clone(), Some("6"));
        install_integration_at(&paths, manager, false)
            .unwrap_or_else(|error| panic!("install {manager} through /home symlink: {error}"));
        assert_eq!(status(&paths, manager), "installed", "{manager}");
        assert!(
            paths.local_share.join(installed).exists(),
            "{manager} integration was not written below the real data directory"
        );
        // Removal walks the same root, so it has to follow the symlink too.
        remove_integration_at(&paths, manager)
            .unwrap_or_else(|error| panic!("remove {manager} through /home symlink: {error}"));
        assert_eq!(status(&paths, manager), "not_installed", "{manager}");
    }

    fs::remove_dir_all(&base).expect("remove temporary integration root");
}

fn native_paths(root: PathBuf) -> IntegrationPaths {
    IntegrationPaths {
        local_share: root,
        flatpak: false,
        kde_session_version: None,
    }
}

#[test]
fn native_builds_install_format_correct_launchers() {
    let root = temporary_share("native-integrations");
    let paths = native_paths(root.clone());
    assert_eq!(status(&paths, "nemo"), "not_installed");

    install_integration_at(&paths, "nemo", false).expect("install native Nemo action");
    install_integration_at(&paths, "nautilus", false).expect("install native Nautilus script");
    install_integration_at(&paths, "dolphin", false).expect("install native Dolphin menu");
    install_integration_at(&paths, "thunar", false).expect("install native Thunar action");

    for manager in ["nemo", "nautilus", "dolphin", "thunar"] {
        assert_eq!(status(&paths, manager), "installed", "{manager}");
    }

    let action = fs::read_to_string(
        root.join("nemo/actions/io.github.linux_defender.linux-defender.nemo_action"),
    )
    .expect("read native Nemo action");
    assert!(action.contains("Exec=linux-defender %F"));
    assert!(!action.contains("flatpak run"));

    let scan = fs::read_to_string(root.join("nautilus/scripts/Scan with Linux Defender"))
        .expect("read native Nautilus script");
    assert!(scan.contains("LAUNCHER=linux-defender"));
    assert!(!scan.contains("flatpak run"));

    for manager in ["nemo", "nautilus", "dolphin", "thunar"] {
        remove_integration_at(&paths, manager).expect("remove native integration");
        assert_eq!(status(&paths, manager), "not_installed", "{manager}");
    }
    fs::remove_dir_all(root).expect("remove temporary integration root");
}
