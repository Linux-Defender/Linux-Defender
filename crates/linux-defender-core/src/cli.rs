use serde_json::{json, Value};
use std::{fs, path::Path, sync::atomic::AtomicBool, time::Instant};

use crate::{
    common::{atomic_write, expand_path, sanitize_line},
    dispatch,
    headless::HeadlessContext,
    i18n, Context,
};

macro_rules! tr {
    ($message:literal) => {
        $message
    };
}
/// Returns whether arguments select the headless CLI route. `args` excludes argv0.
pub fn is_cli(args: &[String]) -> bool {
    is_cli_in(args, Path::new("."))
}

/// CLI routing relative to a working directory. A bare subcommand spelling
/// that is also an existing path opens that path in the GUI (ClamUI #379);
/// as soon as another argument follows, the subcommand wins.
pub fn is_cli_in(args: &[String], cwd: &Path) -> bool {
    // A leading CLI flag is a promise that the caller wants the headless
    // parser, even when the following token is unknown. Otherwise the primary
    // GUI binary would launch a window for `--json bogus` while the CLI binary
    // reports a parse error.
    if args
        .first()
        .is_some_and(|arg| matches!(arg.as_str(), "--json" | "-v" | "--verbose"))
    {
        return true;
    }
    let command = args
        .iter()
        .find(|arg| !matches!(arg.as_str(), "--json" | "-v" | "--verbose"))
        .map(String::as_str);
    match command {
        Some("--help" | "-h" | "--version" | "-V") => true,
        Some(
            command @ ("scan"
            | "quarantine"
            | "profile"
            | "status"
            | "history"
            | "help"
            | "install-privileged-helper"
            | "yara"),
        ) => args.len() > 1 || !cwd.join(command).exists(),
        // Leading flags alone are still a CLI parse error, never a GUI launch.
        None => args
            .iter()
            .any(|arg| matches!(arg.as_str(), "--json" | "-v" | "--verbose")),
        _ => false,
    }
}

/// Runs the Linux Defender headless CLI. `args` excludes argv0.
pub fn run(args: &[String]) -> i32 {
    // Piping help/JSON into `head` must not panic with BROKEN_PIPE.
    #[cfg(unix)]
    unsafe {
        libc::signal(libc::SIGPIPE, libc::SIG_DFL);
    }
    // The documented global flags may precede the subcommand; normalize them
    // into per-command arguments so they never fall through to the GUI.
    // Only flags the target command actually accepts may precede it; the
    // root help describes them as per-command options, not true globals.
    let leading = args
        .iter()
        .take_while(|arg| matches!(arg.as_str(), "--json" | "-v" | "--verbose"))
        .count();
    if leading > 0 && leading < args.len() {
        let command = args[leading].as_str();
        let flags = &args[..leading];
        // Nested actions own their flags: insert after the action token.
        let insert_at =
            if matches!(command, "quarantine" | "profile" | "yara") && args.len() > leading + 1 {
                leading + 2
            } else {
                leading + 1
            };
        let mut normalized = args[leading..insert_at].to_vec();
        normalized.extend_from_slice(flags);
        normalized.extend_from_slice(&args[insert_at..]);
        return run(&normalized);
    }
    if leading > 0 && leading == args.len() {
        eprintln!("error: a subcommand is required");
        return 2;
    }
    match args.first().map(String::as_str) {
        None | Some("--help") | Some("-h") => root_help(),
        Some("--version") | Some("-V") => {
            println!("linux-defender {}", env!("CARGO_PKG_VERSION"));
            0
        }
        Some("help") => run_help(&args[1..]),
        // Help is a read-only path: it must not install a process-wide SIGINT
        // listener. Doing so in a test harness that runs many CLI processes
        // in parallel let one test's signal land on another test's process.
        Some("scan") if has_help(&args[1..]) => with_context(print_scan_help),
        Some("scan") => with_interrupt_context(|ctx| run_scan(ctx, &args[1..])),
        Some("quarantine") => with_context(|ctx| run_quarantine(ctx, &args[1..])),
        Some("profile") => with_context(|ctx| run_profile(ctx, &args[1..])),
        Some("status") => with_context(|ctx| run_status(ctx, &args[1..])),
        Some("history") => with_context(|ctx| run_history(ctx, &args[1..])),
        Some("install-privileged-helper") => {
            with_context(|ctx| run_install_privileged_helper(ctx, &args[1..]))
        }
        Some("yara") => with_interrupt_context(|ctx| run_yara(ctx, &args[1..])),
        Some(command) => with_context(|ctx| {
            eprintln!(
                "{}: {}",
                tr(Some(ctx), "error"),
                trf(
                    Some(ctx),
                    "Unknown command: {command}",
                    &[("{command}", command)]
                )
            );
            print_root_help(Some(ctx));
            2
        }),
    }
}

/// Prints root CLI help without initializing a GUI runtime.
pub fn root_help() -> i32 {
    match Context::new() {
        Ok(ctx) => print_root_help(Some(&ctx)),
        Err(_) => print_root_help(None),
    }
    0
}

fn with_context(run_command: impl FnOnce(&Context) -> i32) -> i32 {
    match Context::new() {
        Ok(ctx) => run_command(&ctx),
        Err(error) => {
            eprintln!("error: {error}");
            1
        }
    }
}

fn with_interrupt_context(run_command: impl FnOnce(&Context) -> i32) -> i32 {
    match HeadlessContext::new() {
        Ok(headless) => {
            let code = run_command(headless.context());
            headless.signal_exit_code().unwrap_or(code)
        }
        Err(error) => {
            eprintln!("error: {error}");
            1
        }
    }
}

fn tr(ctx: Option<&Context>, message: &str) -> String {
    ctx.map_or_else(|| message.to_owned(), |ctx| i18n::translate(ctx, message))
}

fn trn(ctx: Option<&Context>, singular: &str, plural: &str, count: u64) -> String {
    ctx.map_or_else(
        || {
            if count == 1 {
                singular.to_owned()
            } else {
                plural.to_owned()
            }
        },
        |ctx| i18n::translate_plural(ctx, singular, plural, count),
    )
}

fn trf(ctx: Option<&Context>, message: &str, replacements: &[(&str, &str)]) -> String {
    let mut rendered = tr(ctx, message);
    for (placeholder, value) in replacements {
        rendered = rendered.replace(placeholder, value);
    }
    rendered
}

fn trnf(
    ctx: Option<&Context>,
    singular: &str,
    plural: &str,
    count: u64,
    replacements: &[(&str, &str)],
) -> String {
    let mut rendered = trn(ctx, singular, plural, count);
    for (placeholder, value) in replacements {
        rendered = rendered.replace(placeholder, value);
    }
    rendered
}

fn print_root_help(ctx: Option<&Context>) {
    println!(
        "{}",
        tr(
            ctx,
            // Translators: The em dash separates the application name from its description.
            "Linux Defender — ClamAV antivirus management\n",
        )
    );
    println!("{}", tr(ctx, "Usage:"));
    println!(
        "{}",
        tr(
            ctx,
            // Translators: Keep `linux-defender` unchanged; it is the command name.
            "  linux-defender                   Launch the graphical interface"
        )
    );
    println!(
        "{}",
        tr(
            ctx,
            // Translators: Keep `linux-defender`, `<command>`, and `[args]` unchanged; they are command syntax.
            "  linux-defender <command> [args]   Run a CLI command\n"
        )
    );
    println!(
        "{}",
        tr(
            ctx,
            // Translators: Keep `linux-defender`, `--open`, `--`, and `<path>...` unchanged.
            "  linux-defender --open <path>...  Open paths in the graphical interface\n  linux-defender -- <path>...      Same as --open\n"
        )
    );
    println!(
        "{}",
        tr(
            ctx,
            "An existing file or directory in the current directory takes precedence over a subcommand of the same name only when no other arguments follow."
        )
    );
    println!("{}", tr(ctx, "Commands:"));
    for (name, summary) in command_summaries() {
        println!("  {name:<27} {}", tr(ctx, summary));
    }
    println!("{}", tr(ctx, "\nCommon per-command options:"));
    println!(
        "{}",
        tr(
            ctx,
            // Translators: Keep `--json` and `JSON` unchanged; they are a CLI flag and data format.
            "  --json                   Machine-readable JSON output"
        )
    );
    println!(
        "{}",
        tr(
            ctx,
            // Translators: Keep `-v` and `--verbose` unchanged; they are CLI flags.
            "  -v, --verbose            Verbose output (scan only)",
        )
    );
    println!(
        "{}",
        tr(
            ctx,
            // Translators: Keep `-h` and `--help` unchanged; they are CLI flags.
            "  -h, --help               Show help for any command\n"
        )
    );
    println!(
        "{}",
        tr(
            ctx,
            // Translators: Keep the quoted `linux-defender help <command>` command unchanged.
            "Run 'linux-defender help <command>' for usage examples.",
        )
    );
    println!(
        "{}",
        tr(
            ctx,
            // Translators: Keep the quoted `linux-defender` command unchanged.
            "Run 'linux-defender' without arguments to launch the GUI.",
        )
    );
}

fn command_summaries() -> [(&'static str, &'static str); 8] {
    [
        (
            "scan",
            tr!(
                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                "Scan files or directories for threats"
            ),
        ),
        (
            "quarantine",
            tr!(
                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                "Manage quarantined files"
            ),
        ),
        (
            "profile",
            tr!(
                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                "Manage scan profiles"
            ),
        ),
        (
            "status",
            tr!(
                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                "Show ClamAV and Linux Defender status"
            ),
        ),
        (
            "history",
            tr!(
                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                "View scan history"
            ),
        ),
        (
            "yara",
            tr!(
                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                "Update YARA-X rules and scan with them (optional engine)"
            ),
        ),
        (
            "install-privileged-helper",
            tr!(
                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                "Install the polkit helper for saving system ClamAV configs (native host only)"
            ),
        ),
        (
            "help",
            tr!(
                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                "Show this help message"
            ),
        ),
    ]
}

fn run_help(args: &[String]) -> i32 {
    let Ok(ctx) = Context::new() else {
        return root_help();
    };
    if has_help(args) {
        println!(
            "{}",
            tr(
                Some(&ctx),
                // Translators: Keep `linux-defender` and `[COMMAND]` command syntax unchanged; translate the `Usage:` label.
                "Usage: linux-defender help [COMMAND]",
            )
        );
        println!(
            "{}",
            tr(
                Some(&ctx),
                "Display an overview of all commands or detailed help for a specific one."
            )
        );
        return 0;
    }
    if args.len() > 1 {
        eprintln!(
            "{}: {}",
            tr(Some(&ctx), "error"),
            tr(
                Some(&ctx),
                // Translators: Keep `help` unchanged; it is the literal CLI subcommand.
                "help accepts at most one command",
            )
        );
        return 2;
    }
    let Some(topic) = args.first() else {
        print_root_help(Some(&ctx));
        return 0;
    };
    let Some((_, summary)) = command_summaries()
        .into_iter()
        .find(|(name, _)| *name == topic.as_str())
    else {
        eprintln!(
            "{}: {}",
            tr(Some(&ctx), "error"),
            trf(
                Some(&ctx),
                "Unknown command: {name}",
                &[("{name}", topic.as_str())]
            )
        );
        print_root_help(Some(&ctx));
        return 2;
    };
    let translated_summary = tr(Some(&ctx), summary);
    println!(
        "{}",
        trf(
            Some(&ctx),
            // Translators: Keep `{name}` as the command name and `{summary}` as its translated description; the em dash separates them.
            "linux-defender {name} — {summary}\n",
            &[
                ("{name}", topic.as_str()),
                ("{summary}", translated_summary.as_str()),
            ]
        )
    );
    println!("{}", tr(Some(&ctx), "Examples:"));
    for example in command_examples(topic) {
        println!("  $ {example}");
    }
    println!(
        "{}",
        trf(
            Some(&ctx),
            // Translators: Keep the quoted `linux-defender {name} --help` command unchanged; preserve `{name}` as the command name.
            "\nRun 'linux-defender {name} --help' for full option reference.",
            &[("{name}", topic.as_str())]
        )
    );
    0
}

fn command_examples(topic: &str) -> &'static [&'static str] {
    match topic {
        "scan" => &[
            "linux-defender scan /home/user/Downloads",
            "linux-defender scan /tmp --quarantine --json",
            "linux-defender scan . --profile \"Quick Scan\" -v",
            "linux-defender scan file1.txt dir/ --no-recursive",
        ],
        "quarantine" => &[
            "linux-defender quarantine list",
            "linux-defender quarantine list --json",
            "linux-defender quarantine restore 42",
            "linux-defender quarantine delete 42",
        ],
        "profile" => &[
            "linux-defender profile list",
            "linux-defender profile show \"Full Scan\"",
            "linux-defender profile export \"Quick Scan\" backup.json",
            "linux-defender profile import backup.json",
        ],
        "status" => &["linux-defender status", "linux-defender status --json"],
        "history" => &[
            "linux-defender history",
            "linux-defender history --limit 50",
            "linux-defender history --type scan --json",
        ],
        "yara" => &[
            "linux-defender yara status",
            "linux-defender yara update --tier extended",
            "linux-defender yara scan ~/Downloads",
            "linux-defender yara scan --rules my-rules.yar --json file.bin",
        ],
        "install-privileged-helper" => &[
            "sudo linux-defender install-privileged-helper",
            // Translators: "linux-defender" is the installed command and stays unchanged.
            "linux-defender install-privileged-helper --prefix /tmp/stage",
        ],
        "help" => &["linux-defender help", "linux-defender help scan"],
        _ => &[],
    }
}

fn run_scan(ctx: &Context, args: &[String]) -> i32 {
    if has_help(args) {
        return print_scan_help(ctx);
    }

    let mut paths = Vec::new();
    let mut recursive = true;
    let mut profile_name = None;
    let mut quarantine = false;
    let mut json_output = false;
    let mut verbose = false;
    let mut options = true;
    let mut index = 0;
    while index < args.len() {
        let arg = &args[index];
        if options && arg == "--" {
            options = false;
        } else if options && arg == "--no-recursive" {
            recursive = false;
        } else if options && arg == "--quarantine" {
            quarantine = true;
        } else if options && arg == "--json" {
            json_output = true;
        } else if options && arg == "--verbose" {
            verbose = true;
        } else if options && arg == "--profile" {
            index += 1;
            let Some(value) = args.get(index) else {
                return argument_error(
                    ctx,
                    tr!(
                        // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                        "--profile requires NAME"
                    ),
                );
            };
            profile_name = Some(value.clone());
        } else if options && arg.starts_with("--profile=") {
            profile_name = Some(arg["--profile=".len()..].to_owned());
        } else if options && arg.starts_with('-') && arg != "-" {
            let short = &arg.as_bytes()[1..];
            let mut short_index = 0;
            while short_index < short.len() {
                match short[short_index] {
                    b'v' => verbose = true,
                    b'q' => quarantine = true,
                    b'h' => return print_scan_help(ctx),
                    b'p' => {
                        if short_index + 1 < short.len() {
                            profile_name = Some(arg[short_index + 2..].to_owned());
                        } else {
                            index += 1;
                            let Some(value) = args.get(index) else {
                                return argument_error(
                                    ctx,
                                    tr!(
                                        // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                                        "--profile requires NAME"
                                    ),
                                );
                            };
                            profile_name = Some(value.clone());
                        }
                        break;
                    }
                    _ => {
                        return argument_error(
                            ctx,
                            &trf(
                                Some(ctx),
                                "unrecognized argument: {argument}",
                                &[("{argument}", arg)],
                            ),
                        )
                    }
                }
                short_index += 1;
            }
        } else {
            paths.push(arg.clone());
        }
        index += 1;
    }
    if paths.is_empty() {
        return argument_error(
            ctx,
            tr!(
                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                "the following arguments are required: PATH"
            ),
        );
    }

    let (valid_paths, missing_targets) = validate_scan_paths(ctx, &paths);
    if valid_paths.is_empty() {
        eprintln!(
            "{}: {}",
            tr(Some(ctx), "error"),
            tr(Some(ctx), "No valid paths to scan")
        );
        if json_output {
            // A caller parsing the JSON must learn which targets were missing,
            // not just that the scan failed.
            print_json(&json!({
                "status": "error",
                "scanned_files": 0,
                "infected_count": 0,
                "duration_seconds": 0.0,
                "targets": paths,
                "threats": [],
                "errors": missing_targets,
            }));
        }
        return 2;
    }

    let availability = match dispatch(ctx, "scanner.status", json!({})) {
        Ok(status) => status,
        Err(error) => {
            eprintln!("{}: {error}", tr(Some(ctx), "error"));
            return 2;
        }
    };
    if !availability["available"].as_bool().unwrap_or(false) {
        let error = availability["error"].as_str().unwrap_or_default();
        eprintln!(
            "error: {}",
            trf(
                Some(ctx),
                "ClamAV not available: {error}",
                &[("{error}", error)]
            )
        );
        return 2;
    }
    if verbose {
        let version = availability["version"].as_str().unwrap_or_default();
        eprintln!(
            "{}",
            trf(
                Some(ctx),
                "ClamAV version: {version}",
                &[("{version}", version)]
            )
        );
    }

    let profile = match profile_name {
        Some(name) => match find_profile(ctx, &name) {
            Ok(profile) => Some(profile),
            Err(message) => {
                eprintln!("{}: {message}", tr(Some(ctx), "error"));
                return 2;
            }
        },
        None => None,
    };
    if verbose {
        if let Some(profile) = &profile {
            let name = profile["name"].as_str().unwrap_or_default();
            eprintln!(
                "{}",
                trf(Some(ctx), "Using profile: {name}", &[("{name}", name)])
            );
        }
    }

    let mut request = json!({
        "paths": valid_paths,
        "recursive": recursive,
    });
    if let Some(profile) = &profile {
        request["profile_id"] = profile["id"].clone();
        request["profile_name"] = profile["name"].clone();
        request["exclusions"] = profile["exclusions"].clone();
    }
    if verbose {
        for path in request["paths"].as_array().into_iter().flatten() {
            let path = path.as_str().unwrap_or_default();
            eprintln!(
                "{}",
                trf(Some(ctx), "Scanning: {path}", &[("{path}", path)])
            );
        }
    }

    let output_targets = request["paths"].clone();
    let started = Instant::now();
    let result = match dispatch(ctx, "scanner.scan", request) {
        Ok(result) => result,
        Err(error) => {
            eprintln!("{}: {error}", tr(Some(ctx), "error"));
            return 2;
        }
    };
    if let Some(scan_id) = result.get("id").and_then(Value::as_str) {
        crate::virustotal::wait_for_auto_hash(ctx, scan_id);
    }
    let duration = started.elapsed().as_secs_f64();
    let threats = collect_threats(&result);
    let infected_count = result["infected_count"]
        .as_u64()
        .unwrap_or(threats.len() as u64);
    // A target the user named that does not exist is an error in its own right:
    // reporting "clean" for a scan that silently skipped half its inputs is how
    // a missing file looks like a clean bill of health. Infected targets can
    // also carry an error message (a file found and then unreadable), so they
    // are collected before the error decision, not after it.
    let errors = scan_errors(&result);
    let has_errors = !missing_targets.is_empty() || !errors.is_empty() || scan_has_errors(&result);
    let cancelled = scan_is_cancelled(&result);
    let infected = infected_count > 0 || scan_is_infected(&result);

    let quarantine_info = if quarantine && !threats.is_empty() {
        Some(quarantine_threats(ctx, &threats))
    } else {
        None
    };

    if json_output {
        let engines = scan_output_engines(&result);
        let mut output = json!({
            "status": if cancelled { "cancelled" } else if infected { "infected" } else if has_errors { "error" } else { "clean" },
            "scanned_files": result["scanned_files"].as_u64().unwrap_or(0),
            "infected_count": infected_count,
            "duration_seconds": round_hundredths(duration),
            "backend": result["backend"].clone(),
            "engines": engines,
            "targets": result["targets"].clone(),
            "threats": threats.iter().map(|threat| {
                let mut item = json!({
                    "file": threat["file_path"].clone(),
                    "threat_name": threat["threat_name"].clone(),
                    "category": threat["category"].clone(),
                    "severity": threat["severity"].clone(),
                });
                if let Some(engine) = threat.get("engine").and_then(Value::as_str) {
                    item["engine"] = json!(engine);
                }
                item
            }).collect::<Vec<_>>(),
        });
        if output["targets"].is_null() {
            output["targets"] = result["paths"].clone();
        }
        if output["targets"].is_null() {
            output["targets"] = output_targets;
        }
        if output["backend"].is_null() {
            output["backend"] = result["per_target_results"]
                .as_array()
                .and_then(|results| results.first())
                .and_then(|target| target.get("backend"))
                .cloned()
                .unwrap_or(Value::Null);
        }
        output["skipped_count"] = json!(scan_count(&result, "skipped_count"));
        output["excluded_count"] = json!(scan_count(&result, "excluded_count"));
        output["skipped_symlink_count"] = json!(scan_count(&result, "skipped_symlink_count"));
        let skipped_files = scan_array(&result, "skipped_files");
        if !skipped_files.is_empty() {
            output["skipped_files"] = Value::Array(skipped_files);
        }
        let excluded_rules = scan_array(&result, "excluded_rules");
        if !excluded_rules.is_empty() {
            output["excluded_rules"] = Value::Array(excluded_rules);
        }
        let nonfatal_warnings = scan_array(&result, "nonfatal_warnings");
        if !nonfatal_warnings.is_empty() {
            output["nonfatal_warnings"] = Value::Array(nonfatal_warnings);
        }
        if let Some(warning) = scan_warning_message(&result) {
            output["warning_message"] = json!(warning);
        }
        if let Some((quarantined, failures)) = &quarantine_info {
            output["quarantined"] = json!(quarantined);
            if !failures.is_empty() {
                output["quarantine_failures"] = Value::Array(failures.clone());
            }
        }
        let mut errors = missing_targets.clone();
        errors.extend(scan_errors(&result));
        if !errors.is_empty() {
            output["errors"] = json!(errors);
        }
        print_json(&output);
    } else {
        print_scan_text(
            ctx,
            &result,
            duration,
            &threats,
            quarantine_info.as_ref(),
            has_errors,
            infected,
        );
    }

    if cancelled {
        130
    } else if infected {
        1
    } else if has_errors {
        2
    } else {
        0
    }
}

fn print_scan_help(ctx: &Context) -> i32 {
    println!(
        "{}",
        tr(
            Some(ctx),
            // Translators: Keep `linux-defender`, uppercase metavariables, brackets, and all `--` flags unchanged; they are CLI syntax.
            "Usage: linux-defender scan PATH [PATH ...] [--no-recursive] [--profile NAME] [--quarantine] [--json] [--verbose]"
        )
    );
    println!(
        "{}",
        tr(
            Some(ctx),
            // Translators: Preserve the numeric exit-code meanings.
            "Scan one or more files or directories with ClamAV.\nExit codes: 0 = clean, 1 = threats found, 2 = error, 130 = cancelled."
        )
    );
    0
}

/// Splits the requested targets into the ones that can be scanned and the
/// diagnostics for the rest, so a caller can report exactly what was skipped.
fn validate_scan_paths(ctx: &Context, paths: &[String]) -> (Vec<String>, Vec<String>) {
    let mut valid = Vec::new();
    let mut missing = Vec::new();
    for path in paths {
        match resolve_scan_path(path) {
            Some(resolved) => valid.push(resolved),
            None => {
                let error = trf(Some(ctx), "Path not found: {path}", &[("{path}", path)]);
                eprintln!("error: {error}");
                missing.push(error);
            }
        }
    }
    (valid, missing)
}

/// Canonicalize one CLI target and keep it byte-preserving. A UTF-8 argument
/// can resolve through a symlink to a path that is not valid UTF-8; converting
/// that with `Path::display` would scan a corrupted replacement-character path.
fn resolve_scan_path(path: &str) -> Option<String> {
    let expanded = expand_path(path);
    if crate::common::is_flatpak() {
        // The sandbox cannot resolve host paths, but the host scanner can.
        // Keep the user's path rather than canonicalizing it inside the
        // sandbox, which would reject Downloads and other host-only targets.
        let host = crate::scanner::host_count::host_path(Path::new(&expanded)).ok()?;
        let cancelled = AtomicBool::new(false);
        return match crate::scanner::host_count::probe(&host, &cancelled) {
            Ok(
                crate::scanner::host_count::EntryKind::File
                | crate::scanner::host_count::EntryKind::Directory,
            ) => Some(crate::common::path_to_wire(&host)),
            _ => None,
        };
    }
    fs::canonicalize(&expanded)
        .ok()
        .map(|resolved| crate::common::path_to_wire(&resolved))
}

fn find_profile(ctx: &Context, name: &str) -> Result<Value, String> {
    let profiles = dispatch(ctx, "profiles.list", json!({}))?;
    let profiles = profiles["profiles"]
        .as_array()
        .or_else(|| profiles.as_array())
        .ok_or_else(|| "Invalid profiles response".to_owned())?;
    profiles
        .iter()
        .find(|profile| profile["name"].as_str() == Some(name))
        .cloned()
        .ok_or_else(|| trf(Some(ctx), "Profile not found: {name}", &[("{name}", name)]))
}

fn collect_threats(result: &Value) -> Vec<Value> {
    result["threat_details"]
        .as_array()
        .cloned()
        .or_else(|| {
            result["per_target_results"].as_array().map(|targets| {
                targets
                    .iter()
                    .flat_map(|target| {
                        target["threat_details"]
                            .as_array()
                            .into_iter()
                            .flatten()
                            .cloned()
                    })
                    .collect()
            })
        })
        .unwrap_or_default()
}

fn scan_is_infected(result: &Value) -> bool {
    result["status"].as_str() == Some("infected")
        || result["per_target_results"]
            .as_array()
            .is_some_and(|targets| {
                targets
                    .iter()
                    .any(|target| target["status"].as_str() == Some("infected"))
            })
}

fn scan_has_errors(result: &Value) -> bool {
    result["status"].as_str() == Some("error")
        || result["per_target_results"]
            .as_array()
            .is_some_and(|targets| {
                targets
                    .iter()
                    .any(|target| target["status"].as_str() == Some("error"))
            })
}

fn scan_is_cancelled(result: &Value) -> bool {
    result["status"].as_str() == Some("cancelled")
        || result["per_target_results"]
            .as_array()
            .is_some_and(|targets| {
                targets
                    .iter()
                    .any(|target| target["status"].as_str() == Some("cancelled"))
            })
}

fn scan_errors(result: &Value) -> Vec<String> {
    result["per_target_results"]
        .as_array()
        .into_iter()
        .flatten()
        .filter(|target| matches!(target["status"].as_str(), Some("error" | "infected")))
        .filter_map(|target| target["error_message"].as_str().map(ToOwned::to_owned))
        .collect()
}

fn quarantine_threats(ctx: &Context, threats: &[Value]) -> (u64, Vec<Value>) {
    let mut quarantined = 0;
    let mut failures = Vec::new();
    for threat in threats
        .iter()
        .filter(|threat| !crate::scanner::is_rule_match(threat))
    {
        let path = threat["file_path"].as_str().unwrap_or_default();
        let threat_name = threat["threat_name"].as_str().unwrap_or_default();
        match dispatch(ctx, "quarantine.quarantine", json!({ "path": path, "threat_name": threat_name })) {
            Ok(value) if value["status"].as_str() == Some("success") || value["success"].as_bool() == Some(true) => quarantined += 1,
            Ok(value) => failures.push(json!({
                "file": path,
                "error": value["error_message"].as_str().unwrap_or_else(|| value["status"].as_str().unwrap_or("error")),
            })),
            Err(error) => failures.push(json!({ "file": path, "error": error })),
        }
    }
    (quarantined, failures)
}

/// Engines for a scan JSON report. Current scanner results carry the ordered
/// list directly; legacy results without it (or with an empty list) fall back
/// to the per-target lists and finally to ClamAV only, matching the text
/// output and the desktop provenance helper.
fn scan_output_engines(result: &Value) -> Vec<Value> {
    let direct = result
        .get("engines")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter(|engine| engine.as_str().is_some_and(|name| !name.trim().is_empty()))
        .cloned()
        .collect::<Vec<_>>();
    if !direct.is_empty() {
        return direct;
    }
    let mut engines: Vec<Value> = Vec::new();
    for engine in result
        .get("per_target_results")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter_map(|target| target.get("engines"))
        .filter_map(Value::as_array)
        .flatten()
    {
        if engine.as_str().is_none_or(|name| name.trim().is_empty()) {
            continue;
        }
        if !engines.contains(engine) {
            engines.push(engine.clone());
        }
    }
    if engines.is_empty() {
        engines.push(json!("clamav"));
    }
    engines
}

/// Counts coverage fields from the aggregate result, falling back to the sum
/// over per-target results for older or partial result shapes.
fn scan_count(result: &Value, key: &str) -> u64 {
    result.get(key).and_then(Value::as_u64).unwrap_or_else(|| {
        result
            .get("per_target_results")
            .and_then(Value::as_array)
            .into_iter()
            .flatten()
            .filter_map(|target| target.get(key).and_then(Value::as_u64))
            .sum()
    })
}

/// Reads a diagnostic array from the aggregate result, falling back to the
/// per-target arrays for legacy results that do not carry an aggregate copy.
fn scan_array(result: &Value, key: &str) -> Vec<Value> {
    if let Some(values) = result.get(key).and_then(Value::as_array) {
        return values.clone();
    }
    result
        .get("per_target_results")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter_map(|target| target.get(key).and_then(Value::as_array))
        .flatten()
        .cloned()
        .collect()
}

fn scan_warning_message(result: &Value) -> Option<String> {
    result
        .get("warning_message")
        .and_then(Value::as_str)
        .filter(|warning| !warning.trim().is_empty())
        .map(str::to_owned)
        .or_else(|| {
            result
                .get("per_target_results")
                .and_then(Value::as_array)
                .into_iter()
                .flatten()
                .find_map(|target| {
                    target
                        .get("warning_message")
                        .and_then(Value::as_str)
                        .filter(|warning| !warning.trim().is_empty())
                        .map(str::to_owned)
                })
        })
}

fn print_scan_coverage(ctx: &Context, result: &Value) {
    let excluded = scan_count(result, "excluded_count");
    if excluded > 0 {
        println!("{}: {excluded}", tr(Some(ctx), "Excluded by rules"));
        let rules = scan_array(result, "excluded_rules");
        if !rules.is_empty() {
            println!("{}:", tr(Some(ctx), "Excluded paths by rule"));
            for entry in rules {
                let rule = sanitize_line(entry["rule"].as_str().unwrap_or_default());
                let count = entry["count"].as_u64().unwrap_or(0);
                let kind = if entry["kind"].as_str() == Some("directory") {
                    tr(Some(ctx), "directory")
                } else {
                    tr(Some(ctx), "pattern")
                };
                println!("  {rule} ({kind}): {count}");
            }
        }
    }
    let symlinks = scan_count(result, "skipped_symlink_count");
    if symlinks > 0 {
        println!("{}: {symlinks}", tr(Some(ctx), "Skipped symlinks"));
    }
    let skipped = scan_count(result, "skipped_count");
    if skipped > 0 {
        println!("{}: {skipped}", tr(Some(ctx), "Not accessible"));
    }
    if let Some(warning) = scan_warning_message(result) {
        println!("{}", sanitize_line(&warning));
    }
    for warning in scan_array(result, "nonfatal_warnings")
        .iter()
        .filter_map(Value::as_str)
    {
        println!("{}", sanitize_line(warning));
    }
}

fn print_scan_text(
    ctx: &Context,
    result: &Value,
    duration: f64,
    threats: &[Value],
    quarantine_info: Option<&(u64, Vec<Value>)>,
    has_errors: bool,
    infected: bool,
) {
    let count = result["scanned_files"].as_u64().unwrap_or(0);
    let count_display = count.to_string();
    let duration = format!("{duration:.1}");
    let backend = result["backend"]
        .as_str()
        .or_else(|| {
            result["per_target_results"]
                .as_array()
                .and_then(|results| results.first())
                .and_then(|target| target.get("backend"))
                .and_then(Value::as_str)
        })
        .unwrap_or("clamscan");
    let mut engine_names: Vec<String> = result["engines"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_str)
        .map(|engine| match engine {
            "clamav" if backend == "daemon" => "ClamAV (clamd)".to_owned(),
            "clamav" => "ClamAV (clamscan)".to_owned(),
            "yara-x" => "YARA-X".to_owned(),
            other => other.to_owned(),
        })
        .collect();
    if engine_names.is_empty() {
        engine_names.push(if backend == "daemon" {
            "ClamAV (clamd)".to_owned()
        } else {
            "ClamAV (clamscan)".to_owned()
        });
    }
    let engine_display = engine_names.join(", ");
    println!(
        "{}",
        trf(
            Some(ctx),
            // Translators: Product names in the value stay unchanged.
            "Engines: {engines}",
            &[("{engines}", &engine_display)]
        )
    );
    let mut targets: Vec<String> = result["targets"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_str)
        .map(sanitize_line)
        .collect();
    if targets.is_empty() {
        if let Some(path) = result["path"].as_str().filter(|path| !path.is_empty()) {
            targets.push(sanitize_line(path));
        }
    }
    for target in targets {
        println!(
            "{}",
            trf(
                Some(ctx),
                // Translators: The value is a literal filesystem path kept unchanged.
                "Target: {path}",
                &[("{path}", &target)]
            )
        );
    }
    println!(
        "{}",
        trnf(
            Some(ctx),
            "Scanned {count} file in {duration:.1f}s",
            "Scanned {count} files in {duration:.1f}s",
            count,
            &[("{count}", &count_display), ("{duration:.1f}", &duration)]
        )
    );
    print_scan_coverage(ctx, result);
    // A cancelled scan covered only part of its targets, so it must say so
    // instead of sounding like a clean result.
    let cancelled = scan_is_cancelled(result);
    if cancelled {
        println!("{}", tr(Some(ctx), "Scan cancelled by user"));
    }
    if !threats.is_empty() {
        let count = threats.len() as u64;
        let count_display = count.to_string();
        println!(
            "{}",
            trnf(
                Some(ctx),
                "\nThreat found: {count}",
                "\nThreats found: {count}",
                count,
                &[("{count}", &count_display)]
            )
        );
        for threat in threats {
            println!(
                "  {}",
                sanitize_line(threat["file_path"].as_str().unwrap_or_default())
            );
            println!(
                "    {} [{}/{}]",
                sanitize_line(threat["threat_name"].as_str().unwrap_or_default()),
                sanitize_line(threat["category"].as_str().unwrap_or_default()),
                sanitize_line(threat["severity"].as_str().unwrap_or_default())
            );
        }
        if let Some((quarantined, failures)) = quarantine_info {
            let rule_matches = threats
                .iter()
                .filter(|threat| crate::scanner::is_rule_match(threat))
                .count() as u64;
            if rule_matches > 0 {
                let count = rule_matches.to_string();
                println!(
                    "{}",
                    trnf(
                        Some(ctx),
                        // Translators: YARA is a product name; keep it unchanged.
                        "\nLeft in place: {count} YARA rule match. Check it before you move it to quarantine.",
                        "\nLeft in place: {count} YARA rule matches. Check them before you move them to quarantine.",
                        rule_matches,
                        &[("{count}", &count)]
                    )
                );
            }
            if *quarantined > 0 {
                let count = quarantined.to_string();
                println!(
                    "{}",
                    trnf(
                        Some(ctx),
                        "\nQuarantined: {count} file",
                        "\nQuarantined: {count} files",
                        *quarantined,
                        &[("{count}", &count)]
                    )
                );
            }
            if !failures.is_empty() {
                println!("{}", tr(Some(ctx), "\nFailed to quarantine:"));
                for failure in failures {
                    println!(
                        "  {}: {}",
                        sanitize_line(failure["file"].as_str().unwrap_or_default()),
                        sanitize_line(failure["error"].as_str().unwrap_or_default())
                    );
                }
            }
        }
    } else {
        if infected {
            println!("{}", tr(Some(ctx), "Threats Detected"));
        }
        if has_errors {
            println!("{}", tr(Some(ctx), "\nScan completed with errors:"));
            for error in scan_errors(result) {
                println!("  {}", sanitize_line(&error));
            }
        } else if !infected && !cancelled && threats.is_empty() {
            println!("{}", tr(Some(ctx), "No threats found."));
        }
    }
}

fn run_quarantine(ctx: &Context, args: &[String]) -> i32 {
    if args.is_empty() || matches!(args.first().map(String::as_str), Some("--help" | "-h")) {
        println!(
            "{}",
            tr(
                Some(ctx),
                // Translators: Keep `linux-defender`, angle-bracket choices, and `[args]` unchanged; they are CLI syntax.
                "Usage: linux-defender quarantine <list|restore|delete> [args]"
            )
        );
        return 0;
    }
    if has_help(args) {
        let usage = match args[0].as_str() {
            "list" => tr!(
                // Translators: Keep `linux-defender`, `list`, and `--json` unchanged; they are CLI syntax.
                "Usage: linux-defender quarantine list [--json]"
            ),
            "restore" => tr!(
                // Translators: Keep `linux-defender`, `restore`, and `ID` unchanged; they are CLI syntax.
                "Usage: linux-defender quarantine restore ID"
            ),
            "delete" => tr!(
                // Translators: Keep `linux-defender`, `delete`, and `ID` unchanged; they are CLI syntax.
                "Usage: linux-defender quarantine delete ID"
            ),
            _ => tr!(
                // Translators: Keep `linux-defender`, angle-bracket choices, and `[args]` unchanged; they are CLI syntax.
                "Usage: linux-defender quarantine <list|restore|delete> [args]"
            ),
        };
        println!("{}", tr(Some(ctx), usage));
        return 0;
    }
    match args[0].as_str() {
        "list" => {
            if args.iter().skip(1).any(|arg| arg != "--json") {
                return argument_error(
                    ctx,
                    tr!(
                        // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                        "quarantine list accepts only --json"
                    ),
                );
            }
            let json_output = args.iter().any(|arg| arg == "--json");
            let response = match dispatch(ctx, "quarantine.list", json!({})) {
                Ok(response) => response,
                Err(error) => return operation_error(ctx, error),
            };
            let entries = response["entries"]
                .as_array()
                .cloned()
                .or_else(|| response.as_array().cloned())
                .unwrap_or_default();
            if json_output {
                print_json(&Value::Array(entries));
                return 0;
            }
            if entries.is_empty() {
                println!("{}", tr(Some(ctx), "No quarantined files."));
                return 0;
            }
            let rows: Vec<Vec<String>> = entries
                .iter()
                .map(|entry| {
                    vec![
                        entry["id"].to_string(),
                        sanitize_line(entry["original_path"].as_str().unwrap_or_default()),
                        sanitize_line(entry["threat_name"].as_str().unwrap_or_default()),
                        format_timestamp(entry["detection_date"].as_str()),
                        format_size(entry["file_size"].as_u64().unwrap_or(0)),
                    ]
                })
                .collect();
            print_table(
                &[
                    tr(Some(ctx), "ID"),
                    tr(Some(ctx), "File"),
                    tr(Some(ctx), "Threat"),
                    tr(Some(ctx), "Date"),
                    tr(Some(ctx), "Size"),
                ],
                &rows,
            );
            let total_size = response["total_size"].as_u64().unwrap_or_else(|| {
                entries
                    .iter()
                    .map(|entry| entry["file_size"].as_u64().unwrap_or(0))
                    .sum()
            });
            let count = entries.len() as u64;
            let count_display = count.to_string();
            let size = format_size(total_size);
            println!(
                "\n{}",
                trnf(
                    Some(ctx),
                    "{count} entry ({size} total)",
                    "{count} entries ({size} total)",
                    count,
                    &[("{count}", &count_display), ("{size}", &size)]
                )
            );
            0
        }
        "restore" | "delete" => {
            let (before, after) = split_terminator(&args[1..]);
            let (entry_id, allow_negative_separator) = match after {
                None => match before {
                    [entry_id] => (entry_id, false),
                    _ => {
                        return argument_error(
                            ctx,
                            &trf(
                                Some(ctx),
                                // Translators: Keep `quarantine`, command-valued `{action}`, and `ID` unchanged.
                                "quarantine {action} requires ID",
                                &[("{action}", &args[0])],
                            ),
                        );
                    }
                },
                Some(after) => match (before, after) {
                    ([], [entry_id]) => (entry_id, true),
                    _ => {
                        return argument_error(
                            ctx,
                            &trf(
                                Some(ctx),
                                // Translators: Keep `quarantine`, command-valued `{action}`, and `ID` unchanged.
                                "quarantine {action} requires ID",
                                &[("{action}", &args[0])],
                            ),
                        );
                    }
                },
            };
            let id = match parse_quarantine_entry_id(entry_id, allow_negative_separator) {
                Ok(Some(id)) => id,
                Ok(None) => return quarantine_entry_not_found(ctx, entry_id),
                Err(()) => {
                    return argument_error(
                        ctx,
                        tr!(
                            // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                            "ID must be an integer"
                        ),
                    );
                }
            };
            let entries = match dispatch(ctx, "quarantine.list", json!({})) {
                Ok(value) => value,
                Err(error) => return operation_error(ctx, error),
            };
            let entry = entries["entries"]
                .as_array()
                .or_else(|| entries.as_array())
                .and_then(|all| all.iter().find(|entry| entry["id"].as_i64() == Some(id)))
                .cloned();
            let Some(entry) = entry else {
                return quarantine_entry_not_found(ctx, entry_id);
            };
            let action = if args[0] == "restore" {
                "quarantine.restore"
            } else {
                "quarantine.delete"
            };
            match dispatch(ctx, action, json!({"id": id})) {
                Ok(result)
                    if result["status"].as_str() == Some("success")
                        || result["success"].as_bool() == Some(true)
                        || result["deleted"].as_bool() == Some(true) =>
                {
                    let verb = if args[0] == "restore" {
                        tr(Some(ctx), "Restored")
                    } else {
                        tr(Some(ctx), "Deleted")
                    };
                    let path = crate::common::sanitize_line(
                        entry["original_path"].as_str().unwrap_or_default(),
                    );
                    println!(
                        "{}",
                        trf(
                            Some(ctx),
                            "{verb}: {path}",
                            &[("{verb}", &verb), ("{path}", &path)]
                        )
                    );
                    0
                }
                Ok(result) => {
                    let prefix = if args[0] == "restore" {
                        tr(Some(ctx), "Restore failed")
                    } else {
                        tr(Some(ctx), "Delete failed")
                    };
                    let error = result["error_message"]
                        .as_str()
                        .unwrap_or_else(|| result["status"].as_str().unwrap_or("error"));
                    eprintln!(
                        "error: {}",
                        trf(
                            Some(ctx),
                            "{prefix}: {error}",
                            &[("{prefix}", &prefix), ("{error}", error)]
                        )
                    );
                    1
                }
                Err(error) => operation_error(ctx, error),
            }
        }
        _ => argument_error(
            ctx,
            // Translators: "quarantine" is the literal CLI subcommand and stays unchanged.
            tr!("unknown quarantine action"),
        ),
    }
}

/// Parses the signed decimal integer syntax accepted for a quarantine ID.
///
/// IDs outside SQLite's signed range and negative IDs are well-formed but
/// cannot refer to a normal quarantine entry, so callers report them as an
/// operational not-found result rather than a CLI syntax error.
fn parse_quarantine_entry_id(
    value: &str,
    allow_negative_separator: bool,
) -> Result<Option<i64>, ()> {
    let (negative, digits) = parse_ascii_integer(value)?;
    if negative {
        if !allow_negative_separator && value.starts_with('-') && digits.contains(&b'_') {
            return Err(());
        }
        return Ok(None);
    }

    let mut id = 0_i64;
    for digit in digits {
        if *digit == b'_' {
            continue;
        }
        let Some(next) = id
            .checked_mul(10)
            .and_then(|current| current.checked_add(i64::from(*digit - b'0')))
        else {
            return Ok(None);
        };
        id = next;
    }
    Ok(Some(id))
}

fn parse_ascii_integer(value: &str) -> Result<(bool, &[u8]), ()> {
    let bytes = value
        .trim_matches(|character: char| character.is_ascii_whitespace())
        .as_bytes();
    let (negative, digits) = match bytes.first() {
        Some(b'-') => (true, &bytes[1..]),
        Some(b'+') => (false, &bytes[1..]),
        Some(_) => (false, bytes),
        None => return Err(()),
    };
    if digits.is_empty() {
        return Err(());
    }
    let mut previous_was_digit = false;
    for (index, digit) in digits.iter().enumerate() {
        match digit {
            b'0'..=b'9' => previous_was_digit = true,
            b'_' if previous_was_digit && digits.get(index + 1).is_some_and(u8::is_ascii_digit) => {
                previous_was_digit = false;
            }
            _ => return Err(()),
        }
    }
    Ok((negative, digits))
}

fn quarantine_entry_not_found(ctx: &Context, entry_id: &str) -> i32 {
    eprintln!(
        "error: {}",
        trf(
            Some(ctx),
            "Quarantine entry not found: {id}",
            &[("{id}", entry_id)]
        )
    );
    1
}

fn run_profile(ctx: &Context, args: &[String]) -> i32 {
    if args.is_empty() || matches!(args.first().map(String::as_str), Some("--help" | "-h")) {
        println!(
            "{}",
            tr(
                Some(ctx),
                // Translators: Keep `linux-defender`, angle-bracket choices, and `[args]` unchanged; they are CLI syntax.
                "Usage: linux-defender profile <list|show|export|import> [args]"
            )
        );
        return 0;
    }
    if has_help(args) {
        let usage = match args[0].as_str() {
            "list" => tr!(
                // Translators: Keep `linux-defender`, `list`, and `--json` unchanged; they are CLI syntax.
                "Usage: linux-defender profile list [--json]"
            ),
            "show" => tr!(
                // Translators: Keep `linux-defender`, `show`, `NAME`, and `--json` unchanged; they are CLI syntax.
                "Usage: linux-defender profile show NAME [--json]"
            ),
            "export" => tr!(
                // Translators: Keep `linux-defender`, `export`, `NAME`, and `FILE` unchanged; they are CLI syntax.
                "Usage: linux-defender profile export NAME FILE"
            ),
            "import" => tr!(
                // Translators: Keep `linux-defender`, `import`, and `FILE` unchanged; they are CLI syntax.
                "Usage: linux-defender profile import FILE"
            ),
            _ => tr!(
                // Translators: Keep `linux-defender`, angle-bracket choices, and `[args]` unchanged; they are CLI syntax.
                "Usage: linux-defender profile <list|show|export|import> [args]"
            ),
        };
        println!("{}", tr(Some(ctx), usage));
        return 0;
    }
    match args[0].as_str() {
        "list" => {
            if args.iter().skip(1).any(|arg| arg != "--json") {
                return argument_error(
                    ctx,
                    tr!(
                        // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                        "profile list accepts only --json"
                    ),
                );
            }
            let profiles = match dispatch(ctx, "profiles.list", json!({})) {
                Ok(value) => value,
                Err(error) => return operation_error(ctx, error),
            };
            let profiles = profiles["profiles"]
                .as_array()
                .cloned()
                .or_else(|| profiles.as_array().cloned())
                .unwrap_or_default();
            if args.iter().any(|arg| arg == "--json") {
                print_json(&Value::Array(profiles));
                return 0;
            }
            if profiles.is_empty() {
                println!("{}", tr(Some(ctx), "No scan profiles configured."));
                return 0;
            }
            let rows: Vec<Vec<String>> = profiles
                .iter()
                .map(|profile| {
                    let targets = profile["targets"].as_array().cloned().unwrap_or_default();
                    let mut display = targets
                        .iter()
                        .take(2)
                        .filter_map(Value::as_str)
                        .map(sanitize_line)
                        .collect::<Vec<_>>()
                        .join(", ");
                    if targets.len() > 2 {
                        let remaining = (targets.len() - 2).to_string();
                        display.push_str(&trf(Some(ctx), " (+{n} more)", &[("{n}", &remaining)]));
                    }
                    vec![
                        sanitize_line(profile["name"].as_str().unwrap_or_default()),
                        if display.is_empty() {
                            tr(Some(ctx), "(none)")
                        } else {
                            display
                        },
                        if profile["is_default"].as_bool().unwrap_or(false) {
                            tr(Some(ctx), "yes")
                        } else {
                            tr(Some(ctx), "no")
                        },
                        format_timestamp(profile["updated_at"].as_str()),
                    ]
                })
                .collect();
            print_table(
                &[
                    tr(Some(ctx), "Name"),
                    tr(Some(ctx), "Targets"),
                    tr(Some(ctx), "Default"),
                    tr(Some(ctx), "Updated"),
                ],
                &rows,
            );
            let count = profiles.len() as u64;
            let count_display = count.to_string();
            println!(
                "\n{}",
                trnf(
                    Some(ctx),
                    "{count} profile",
                    "{count} profiles",
                    count,
                    &[("{count}", &count_display)]
                )
            );
            0
        }
        "show" => {
            let (name, json_output) = match parse_named_json(ctx, &args[1..], "profile show") {
                Ok(value) => value,
                Err(code) => return code,
            };
            let profile = match find_profile(ctx, &name) {
                Ok(profile) => profile,
                Err(message) => {
                    eprintln!("{}: {message}", tr(Some(ctx), "error"));
                    return 1;
                }
            };
            if json_output {
                print_json(&profile);
                return 0;
            }
            print_profile(ctx, &profile);
            0
        }
        "export" => {
            let (before, after) = split_terminator(&args[1..]);
            let (name, file) = match after {
                None => match before {
                    [name, file] => (name, file),
                    _ => {
                        return argument_error(
                            ctx,
                            tr!(
                                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                                "profile export requires NAME and FILE"
                            ),
                        );
                    }
                },
                Some(after) => match (before, after) {
                    ([name], [file]) | ([], [name, file]) => (name, file),
                    _ => {
                        return argument_error(
                            ctx,
                            tr!(
                                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                                "profile export requires NAME and FILE"
                            ),
                        );
                    }
                },
            };
            let profile = match find_profile(ctx, name) {
                Ok(profile) => profile,
                Err(message) => {
                    eprintln!("{}: {message}", tr(Some(ctx), "error"));
                    return 1;
                }
            };
            match dispatch(ctx, "profiles.export", json!({"id": profile["id"]})) {
                Ok(exported) => {
                    let Some(content) = exported["content"].as_str() else {
                        return operation_error(ctx, "Invalid profile export response".to_owned());
                    };
                    if let Err(error) = atomic_write(Path::new(file), content.as_bytes(), 0o600) {
                        return operation_error(ctx, error);
                    }
                    let name = profile["name"].as_str().unwrap_or_default();
                    println!(
                        "{}",
                        trf(
                            Some(ctx),
                            // Translators: Preserve `{name}` as the profile name and `{path}` as its destination; quotation marks may be localized.
                            "Exported '{name}' to {path}",
                            &[("{name}", name), ("{path}", file)]
                        )
                    );
                    0
                }
                Err(error) => operation_error(ctx, error),
            }
        }
        "import" => {
            let (before, after) = split_terminator(&args[1..]);
            let file = match after {
                None => match before {
                    [file] => file,
                    _ => {
                        return argument_error(
                            ctx,
                            tr!(
                                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                                "profile import requires FILE"
                            ),
                        );
                    }
                },
                Some(after) => match (before, after) {
                    ([], [file]) => file,
                    _ => {
                        return argument_error(
                            ctx,
                            tr!(
                                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                                "profile import requires FILE"
                            ),
                        );
                    }
                },
            };
            match dispatch(ctx, "profiles.import", json!({"path": file})) {
                Ok(profile) => {
                    let name = profile["name"].as_str().unwrap_or_default();
                    println!(
                        "{}",
                        trf(Some(ctx), "Imported profile: {name}", &[("{name}", name)])
                    );
                    0
                }
                Err(error) => operation_error(ctx, error),
            }
        }
        _ => argument_error(
            ctx,
            // Translators: "profile" is the literal CLI subcommand and stays unchanged.
            tr!("unknown profile action"),
        ),
    }
}

fn parse_named_json(ctx: &Context, args: &[String], usage: &str) -> Result<(String, bool), i32> {
    let (before, after) = split_terminator(args);
    match after {
        None => match before {
            [name] => Ok((name.clone(), false)),
            [name, flag] if flag == "--json" => Ok((name.clone(), true)),
            [flag, name] if flag == "--json" => Ok((name.clone(), true)),
            _ => Err(argument_error(
                ctx,
                &trf(
                    Some(ctx),
                    // Translators: Preserve command-valued `{usage}`, `NAME`, and the `--json` CLI flag.
                    "{usage} requires NAME and optional --json",
                    &[("{usage}", usage)],
                ),
            )),
        },
        Some(after) => match (before, after) {
            ([], [name]) => Ok((name.clone(), false)),
            ([flag], [name]) if flag == "--json" => Ok((name.clone(), true)),
            _ => Err(argument_error(
                ctx,
                &trf(
                    Some(ctx),
                    // Translators: Preserve command-valued `{usage}`, `NAME`, and the `--json` CLI flag.
                    "{usage} requires NAME and optional --json",
                    &[("{usage}", usage)],
                ),
            )),
        },
    }
}

fn split_terminator(args: &[String]) -> (&[String], Option<&[String]>) {
    args.iter()
        .position(|arg| arg == "--")
        .map_or((args, None), |index| {
            (&args[..index], Some(&args[index + 1..]))
        })
}

fn print_profile(ctx: &Context, profile: &Value) {
    let name = sanitize_line(profile["name"].as_str().unwrap_or_default());
    println!(
        "{}",
        trf(Some(ctx), "Name:        {name}", &[("{name}", &name)])
    );
    let id = profile["id"].as_str().unwrap_or_default().to_owned();
    println!("{}", trf(Some(ctx), "ID:          {id}", &[("{id}", &id)]));
    let value = if profile["is_default"].as_bool().unwrap_or(false) {
        tr(Some(ctx), "yes")
    } else {
        tr(Some(ctx), "no")
    };
    println!(
        "{}",
        trf(Some(ctx), "Default:     {value}", &[("{value}", &value)])
    );
    if let Some(description) = profile["description"]
        .as_str()
        .filter(|value| !value.is_empty())
    {
        let description = sanitize_line(description);
        println!(
            "{}",
            trf(
                Some(ctx),
                "Description: {description}",
                &[("{description}", &description)]
            )
        );
    }
    let created = format_timestamp(profile["created_at"].as_str());
    println!(
        "{}",
        trf(
            Some(ctx),
            "Created:     {created}",
            &[("{created}", &created)]
        )
    );
    let updated = format_timestamp(profile["updated_at"].as_str());
    println!(
        "{}",
        trf(
            Some(ctx),
            "Updated:     {updated}",
            &[("{updated}", &updated)]
        )
    );
    println!("\n{}", tr(Some(ctx), "Targets:"));
    if let Some(targets) = profile["targets"]
        .as_array()
        .filter(|targets| !targets.is_empty())
    {
        for target in targets {
            println!("  - {}", sanitize_line(target.as_str().unwrap_or_default()));
        }
    } else {
        println!("{}", tr(Some(ctx), "  (none)"));
    }
    let paths = profile["exclusions"]["paths"]
        .as_array()
        .cloned()
        .unwrap_or_default();
    let patterns = profile["exclusions"]["patterns"]
        .as_array()
        .cloned()
        .unwrap_or_default();
    if !paths.is_empty() || !patterns.is_empty() {
        println!("\n{}", tr(Some(ctx), "Exclusions:"));
        for path in paths {
            let path = sanitize_line(path.as_str().unwrap_or_default());
            println!(
                "{}",
                trf(Some(ctx), "  path:    {path}", &[("{path}", &path)])
            );
        }
        for pattern in patterns {
            let pattern = sanitize_line(pattern.as_str().unwrap_or_default());
            println!(
                "{}",
                trf(
                    Some(ctx),
                    "  pattern: {pattern}",
                    &[("{pattern}", &pattern)]
                )
            );
        }
    }
    if let Some(options) = profile["options"]
        .as_object()
        .filter(|options| !options.is_empty())
    {
        println!("\n{}", tr(Some(ctx), "Options:"));
        for (key, value) in options {
            let value = value
                .as_str()
                .map_or_else(|| value.to_string(), ToOwned::to_owned);
            println!("  {}: {}", sanitize_line(key), sanitize_line(&value));
        }
    }
}

fn run_status(ctx: &Context, args: &[String]) -> i32 {
    if has_help(args) {
        println!(
            "{}",
            tr(
                Some(ctx),
                // Translators: Keep `linux-defender` and `--json` unchanged; they are CLI syntax.
                "Usage: linux-defender status [--json]",
            )
        );
        return 0;
    }
    if args.iter().any(|arg| arg != "--json") {
        return argument_error(
            ctx,
            tr!(
                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                "status accepts only --json"
            ),
        );
    }
    let scanner_status = match dispatch(ctx, "scanner.status", json!({})) {
        Ok(value) => value,
        Err(error) => {
            json!({"available": false, "version": null, "error": error, "backend": "unavailable", "daemon_status": "unknown"})
        }
    };
    let daemon_status = scanner_status["daemon_status"].as_str().unwrap_or_else(|| {
        let daemon = &scanner_status["daemon_status"];
        if daemon["connected"].as_bool() == Some(true) {
            "running"
        } else if daemon["clamdscan_available"].as_bool() == Some(true) {
            "stopped"
        } else if daemon.is_object() {
            "not_installed"
        } else {
            "unknown"
        }
    });
    let clamav = json!({
        "available": scanner_status["available"].as_bool().unwrap_or(false),
        "version": scanner_status["version"].clone(),
        "error": scanner_status["error"].clone(),
        "backend": scanner_status["backend"].as_str().unwrap_or("unavailable"),
        "daemon_status": daemon_status,
    });
    let quarantine_status = dispatch(ctx, "quarantine.statistics", json!({}))
        .unwrap_or_else(|_| json!({"entry_count": 0, "total_size": 0}));
    let quarantine = json!({
        "entries": quarantine_status["entries"]
            .as_u64()
            .or_else(|| quarantine_status["entry_count"].as_u64())
            .unwrap_or(0),
        "total_size": quarantine_status["total_size"].as_u64().unwrap_or(0),
    });

    let logs =
        dispatch(ctx, "logs.count", json!({})).unwrap_or_else(|_| json!({"total_entries": 0}));
    let settings = ctx.settings().unwrap_or_else(|_| json!({}));
    if args.iter().any(|arg| arg == "--json") {
        print_json(
            &json!({"clamav": clamav, "quarantine": quarantine, "logs": {"total_entries": logs["total_entries"].as_u64().unwrap_or(0)}, "settings": {"scan_backend": settings["scan_backend"].as_str().unwrap_or("auto"), "notifications_enabled": settings["notifications_enabled"].as_bool().unwrap_or(true)}}),
        );
        return 0;
    }
    println!("{}", tr(Some(ctx), "ClamAV"));
    if clamav["available"].as_bool().unwrap_or(false) {
        let version = clamav["version"].as_str().unwrap_or_default();
        println!(
            "{}",
            trf(
                Some(ctx),
                "  Version:  {version}",
                &[("{version}", version)]
            )
        );
    } else {
        println!("{}", tr(Some(ctx), "  Status:   not available"));
        let error = clamav["error"].as_str().unwrap_or_default();
        println!(
            "{}",
            trf(Some(ctx), "  Error:    {error}", &[("{error}", error)])
        );
    }
    let backend = clamav["backend"].as_str().unwrap_or_default();
    println!(
        "{}",
        trf(
            Some(ctx),
            "  Backend:  {backend}",
            &[("{backend}", backend)]
        )
    );
    let daemon = clamav["daemon_status"].as_str().unwrap_or_default();
    println!(
        "{}",
        trf(Some(ctx), "  Daemon:   {daemon}", &[("{daemon}", daemon)])
    );
    println!("\n{}", tr(Some(ctx), "Quarantine"));
    let quarantine_entries = quarantine["entries"].as_u64().unwrap_or(0).to_string();
    println!(
        "{}",
        trf(
            Some(ctx),
            "  Entries:  {count}",
            &[("{count}", &quarantine_entries)]
        )
    );
    let size = format_size(quarantine["total_size"].as_u64().unwrap_or(0));
    println!(
        "{}",
        trf(Some(ctx), "  Size:     {size}", &[("{size}", &size)])
    );
    println!("\n{}", tr(Some(ctx), "Scan History"));
    let history_entries = logs["total_entries"]
        .as_u64()
        .or_else(|| logs["total_scans"].as_u64())
        .unwrap_or(0)
        .to_string();
    println!(
        "{}",
        trf(
            Some(ctx),
            "  Entries:  {count}",
            &[("{count}", &history_entries)]
        )
    );
    0
}

fn run_history(ctx: &Context, args: &[String]) -> i32 {
    if has_help(args) {
        println!(
            "{}",
            tr(
                Some(ctx),
                // Translators: Keep `linux-defender`, all `--` flags, `N`, and type choices unchanged; they are CLI syntax.
                "Usage: linux-defender history [--limit N] [--type scan|update|virustotal|urlscan] [--json]"
            )
        );
        return 0;
    }
    let mut limit = 20_usize;
    let mut log_type = None;
    let mut json_output = false;
    let mut index = 0;
    while index < args.len() {
        match args[index].as_str() {
            "--json" => json_output = true,
            "--limit" | "-n" => {
                index += 1;
                let Some(value) = args.get(index) else {
                    return argument_error(
                        ctx,
                        tr!(
                            // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                            "--limit requires N"
                        ),
                    );
                };
                match parse_positive_history_limit(value) {
                    Ok(value) => limit = value,
                    Err(()) => {
                        return argument_error(
                            ctx,
                            tr!(
                                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                                "--limit must be a positive integer"
                            ),
                        );
                    }
                }
            }
            argument if argument.starts_with("--limit=") => {
                match parse_positive_history_limit(&argument[8..]) {
                    Ok(value) => limit = value,
                    Err(()) => {
                        return argument_error(
                            ctx,
                            tr!(
                                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                                "--limit must be a positive integer"
                            ),
                        );
                    }
                }
            }
            argument if argument.starts_with("-n") && argument.len() > 2 => {
                match parse_positive_history_limit(&argument[2..]) {
                    Ok(value) => limit = value,
                    Err(()) => {
                        return argument_error(
                            ctx,
                            tr!(
                                // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                                "--limit must be a positive integer"
                            ),
                        );
                    }
                }
            }
            "--type" | "-t" => {
                index += 1;
                let Some(value) = args.get(index) else {
                    return argument_error(
                        ctx,
                        tr!(
                            // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                            "--type requires TYPE"
                        ),
                    );
                };
                if !matches!(value.as_str(), "scan" | "update" | "virustotal" | "urlscan") {
                    return argument_error(
                        ctx,
                        tr!(
                            // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                            "--type must be scan, update, virustotal, or urlscan"
                        ),
                    );
                }
                log_type = Some(value.clone());
            }
            argument if argument.starts_with("-t") && argument.len() > 2 => {
                let value = &argument[2..];
                if !matches!(value, "scan" | "update" | "virustotal" | "urlscan") {
                    return argument_error(
                        ctx,
                        tr!(
                            // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                            "--type must be scan, update, virustotal, or urlscan"
                        ),
                    );
                }
                log_type = Some(value.to_owned());
            }
            argument if argument.starts_with("--type=") => {
                let value = &argument[7..];
                if !matches!(value, "scan" | "update" | "virustotal" | "urlscan") {
                    return argument_error(
                        ctx,
                        tr!(
                            // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                            "--type must be scan, update, virustotal, or urlscan"
                        ),
                    );
                }
                log_type = Some(value.to_owned());
            }
            argument => {
                return argument_error(
                    ctx,
                    &trf(
                        Some(ctx),
                        "unrecognized argument: {argument}",
                        &[("{argument}", argument)],
                    ),
                )
            }
        }
        index += 1;
    }
    let mut request = json!({"limit": limit});
    if let Some(log_type) = &log_type {
        request["log_type"] = json!(log_type);
    }
    let entries = match dispatch(ctx, "logs.list", request) {
        Ok(entries) => entries,
        Err(error) => {
            eprintln!(
                "error: {}",
                trf(
                    Some(ctx),
                    "Failed to load history: {error}",
                    &[("{error}", error.as_str())]
                )
            );
            return 1;
        }
    };
    let entries = entries.as_array().cloned().unwrap_or_default();
    if json_output {
        print_json(&Value::Array(entries));
        return 0;
    }
    if entries.is_empty() {
        println!("{}", tr(Some(ctx), "No scan history found."));
        return 0;
    }
    let rows: Vec<Vec<String>> = entries
        .iter()
        .map(|entry| {
            let summary = entry["summary"].as_str().unwrap_or_default();
            let summary = if summary.chars().count() > 60 {
                format!("{}…", summary.chars().take(57).collect::<String>())
            } else {
                summary.to_owned()
            };
            vec![
                format_timestamp(entry["timestamp"].as_str()),
                entry["type"].as_str().unwrap_or_default().to_owned(),
                entry["status"].as_str().unwrap_or_default().to_owned(),
                sanitize_line(&summary),
            ]
        })
        .collect();
    print_table(
        &[
            tr(Some(ctx), "Date"),
            tr(Some(ctx), "Type"),
            tr(Some(ctx), "Status"),
            tr(Some(ctx), "Summary"),
        ],
        &rows,
    );
    let mut count_request = json!({});
    if let Some(log_type) = &log_type {
        count_request["log_type"] = json!(log_type);
    }
    let total = dispatch(ctx, "logs.count", count_request)
        .ok()
        .and_then(|value| value["total_entries"].as_u64())
        .unwrap_or(entries.len() as u64);
    if total > entries.len() as u64 {
        let shown = entries.len().to_string();
        let total_count = total;
        let total = total_count.to_string();
        println!(
            "\n{}",
            trnf(
                Some(ctx),
                // Translators: Preserve `{shown}` and `{total}` as counts and keep the `--limit` CLI flag unchanged.
                "Showing {shown} of {total} entry. Use --limit to see more.",
                // Translators: Preserve `{shown}` and `{total}` as counts and keep the `--limit` CLI flag unchanged.
                "Showing {shown} of {total} entries. Use --limit to see more.",
                total_count,
                &[("{shown}", &shown), ("{total}", &total)]
            )
        );
    }
    0
}

fn parse_positive_history_limit(value: &str) -> Result<usize, ()> {
    let (negative, digits) = parse_ascii_integer(value)?;
    if negative {
        return Err(());
    }
    let limit = digits.iter().fold(0_usize, |limit, digit| {
        if *digit == b'_' {
            limit
        } else {
            limit
                .saturating_mul(10)
                .saturating_add(usize::from(*digit - b'0'))
        }
    });
    (limit > 0).then_some(limit).ok_or(())
}

fn run_install_privileged_helper(ctx: &Context, args: &[String]) -> i32 {
    if has_help(args) {
        println!(
            "{}",
            tr(
                Some(ctx),
                // Translators: Keep `linux-defender install-privileged-helper` unchanged; it is the CLI command.
                "Usage: linux-defender install-privileged-helper [--prefix PATH]",
            )
        );
        return 0;
    }
    let prefix = match args {
        [] => "/",
        [flag, prefix] if flag == "--prefix" && (prefix == "-" || !prefix.starts_with('-')) => {
            prefix
        }
        [flag] if flag.starts_with("--prefix=") => &flag["--prefix=".len()..],
        _ => {
            return argument_error(
                ctx,
                tr!(
                    // Translators: CLI flags, command and action names, and uppercase metavariables are literal tokens kept unchanged.
                    "install-privileged-helper accepts only --prefix PATH"
                ),
            );
        }
    };
    match crate::privileged::install_cli_helper(ctx, Path::new(prefix)) {
        Ok(detail) => {
            println!("{detail}");
            0
        }
        Err(error) => operation_error(ctx, error),
    }
}

/// `linux-defender yara`: manage the optional YARA-X rule package and scan with it (#655).
fn run_yara(ctx: &Context, args: &[String]) -> i32 {
    let usage = || {
        println!(
            "{}",
            tr(
                Some(ctx),
                // Translators: Keep `linux-defender yara`, the subcommands and the options unchanged; they are CLI syntax.
                "Usage: linux-defender yara status\n       linux-defender yara update [--tier core|extended|full] [--force]\n       linux-defender yara scan [--rules FILE] [--json] PATH...",
            )
        );
    };
    if has_help(args) || args.is_empty() {
        usage();
        return if args.is_empty() { 2 } else { 0 };
    }
    match args[0].as_str() {
        "status" => match dispatch(ctx, "yara.status", json!({})) {
            Ok(value) => {
                print_json(&value);
                0
            }
            Err(error) => operation_error(ctx, error),
        },
        "update" => {
            let mut request = json!({});
            let mut index = 1;
            while index < args.len() {
                match args[index].as_str() {
                    "--json" => {}
                    "--force" => request["force"] = json!(true),
                    "--tier" => {
                        index += 1;
                        let Some(tier) = args
                            .get(index)
                            .filter(|tier| matches!(tier.as_str(), "core" | "extended" | "full"))
                        else {
                            return argument_error(ctx, "--tier requires core, extended, or full");
                        };
                        request["tier"] = json!(tier);
                    }
                    value if value.starts_with("--tier=") => {
                        let tier = &value["--tier=".len()..];
                        if !matches!(tier, "core" | "extended" | "full") {
                            return argument_error(ctx, "--tier requires core, extended, or full");
                        }
                        request["tier"] = json!(tier);
                    }
                    _ => return argument_error(ctx, "Unknown option"),
                }
                index += 1;
            }
            match dispatch(ctx, "yara.update", request) {
                Ok(value) => {
                    print_json(&value);
                    0
                }
                Err(error) => operation_error(ctx, error),
            }
        }
        "scan" => run_yara_scan(ctx, &args[1..]),
        _ => {
            usage();
            2
        }
    }
}

#[cfg(not(feature = "yara"))]
fn run_yara_scan(ctx: &Context, _args: &[String]) -> i32 {
    operation_error(
        ctx,
        "This build of Linux Defender does not include the YARA-X engine".into(),
    )
}

#[cfg(feature = "yara")]
fn run_yara_scan(ctx: &Context, args: &[String]) -> i32 {
    let mut rules_file = None;
    let mut json_output = false;
    let mut paths = Vec::new();
    let mut options_done = false;
    let mut index = 0;
    while index < args.len() {
        let arg = args[index].as_str();
        match arg {
            _ if options_done => paths.push(arg.to_owned()),
            "--" => options_done = true,
            "--json" => json_output = true,
            "--rules" => {
                index += 1;
                let Some(file) = args.get(index) else {
                    return argument_error(ctx, "--rules requires FILE");
                };
                rules_file = Some(file.clone());
            }
            value if value.starts_with("--rules=") => {
                rules_file = Some(value["--rules=".len()..].to_owned());
            }
            _ if arg.starts_with('-') && arg != "-" => {
                eprintln!(
                    "{}: {}",
                    tr(Some(ctx), "error"),
                    trf(
                        Some(ctx),
                        "unrecognized argument: {argument}",
                        &[("{argument}", arg)],
                    )
                );
                return 2;
            }
            _ => paths.push(arg.to_owned()),
        }
        index += 1;
    }
    if paths.is_empty() {
        return argument_error(ctx, "No paths specified");
    }
    let compile_started = Instant::now();
    let (rules, compile_report) = match rules_file {
        Some(file) => {
            let source = match fs::read_to_string(expand_path(&file)) {
                Ok(source) => source,
                Err(error) => return scan_failure(ctx, format!("{file}: {error}")),
            };
            let compiled = crate::yara::compile_tolerant(&source);
            if compiled.rules_compiled == 0 {
                return scan_failure(ctx, format!("{file}: no YARA rule could be compiled"));
            }
            let report = json!({
                "rules_total": compiled.rules_total,
                "rules_compiled": compiled.rules_compiled,
                "skipped": compiled.skipped,
            });
            (std::sync::Arc::new(compiled.rules), report)
        }
        None => {
            let tier = match ctx.settings() {
                Ok(settings) => crate::yara::selection(&settings).tier,
                Err(error) => return scan_failure(ctx, error),
            };
            match crate::yara::installed_rules(ctx, tier) {
                Ok(rules) => (rules, Value::Null),
                Err(error) => return scan_failure(ctx, error),
            }
        }
    };
    let load_seconds = compile_started.elapsed().as_secs_f64();
    // SIGINT and SIGTERM cancel registered jobs; use that flag for the walk
    // and the scan.
    let operation_id = format!(
        "yara-{}-{}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map(|elapsed| elapsed.as_nanos())
            .unwrap_or(0)
    );
    let job = match ctx.job(&operation_id) {
        Ok(job) => job,
        Err(error) => return scan_failure(ctx, error),
    };
    let mut path_errors = Vec::new();
    let mut walk_errors = Vec::new();
    let mut files = Vec::new();
    for path in &paths {
        let expanded = expand_path(path);
        let path = Path::new(&expanded);
        if fs::symlink_metadata(path).is_err() {
            let error = trf(
                Some(ctx),
                "Path not found: {path}",
                &[("{path}", &path.to_string_lossy())],
            );
            eprintln!("{}: {}", tr(Some(ctx), "error"), sanitize_line(&error));
            path_errors.push(error);
            continue;
        }
        crate::yara::collect_files(path, true, &job.cancelled, &mut files, &mut walk_errors);
    }
    if path_errors.len() == paths.len() {
        return scan_failure(ctx, tr(Some(ctx), "No valid paths to scan"));
    }
    let scan_started = Instant::now();
    let outcome = crate::yara::scan_files(&rules, &files, &job.cancelled, |_, threat| {
        if let (false, Some(threat)) = (json_output, threat) {
            println!(
                "{}: {} ({})",
                sanitize_line(&threat.file_path),
                sanitize_line(&threat.threat_name),
                threat.severity
            );
        }
    });
    let scan_seconds = scan_started.elapsed().as_secs_f64();
    let cancelled = job.cancelled.load(std::sync::atomic::Ordering::Acquire);
    let mut errors = path_errors;
    errors.extend(walk_errors);
    errors.extend(
        outcome
            .failures
            .iter()
            .map(|(file, reason)| format!("{file}: {reason}")),
    );
    let has_errors = !errors.is_empty() || outcome.errors > 0;
    if json_output {
        let rules_matched = outcome
            .matches
            .iter()
            .map(|(file, rules)| json!({"file_path": file, "rules": rules}))
            .collect::<Vec<_>>();
        let status = if cancelled {
            "cancelled"
        } else if !outcome.threats.is_empty() {
            "infected"
        } else if has_errors {
            "error"
        } else {
            "clean"
        };
        print_json(&json!({
            "status": status,
            "summary": {
                "files": files.len(),
                "scanned": outcome.scanned,
                "errors": outcome.errors,
                "skipped_large": outcome.skipped_large,
                "skipped_virtual": outcome.skipped_virtual,
                "matches": outcome.threats.len(),
                "load_seconds": load_seconds,
                "scan_seconds": scan_seconds,
                "compile": compile_report,
            },
            "threats": outcome.threats,
            "rules_matched": rules_matched,
            "errors": errors,
        }));
    } else {
        let count_display = outcome.scanned.to_string();
        let duration = format!("{scan_seconds:.1}");
        println!(
            "{}",
            trnf(
                Some(ctx),
                "Scanned {count} file in {duration:.1f}s",
                "Scanned {count} files in {duration:.1f}s",
                outcome.scanned,
                &[("{count}", &count_display), ("{duration:.1f}", &duration)]
            )
        );
        if outcome.skipped_large > 0 {
            let large = outcome.skipped_large.to_string();
            println!(
                "{}",
                trf(
                    Some(ctx),
                    "Skipped large files: {count}",
                    &[("{count}", &large)],
                )
            );
        }
        if outcome.skipped_virtual > 0 {
            let virtual_files = outcome.skipped_virtual.to_string();
            println!(
                "{}",
                trf(
                    Some(ctx),
                    "Skipped virtual files: {count}",
                    &[("{count}", &virtual_files)],
                )
            );
        }
        if cancelled {
            println!("{}", tr(Some(ctx), "Scan cancelled by user"));
        }
        if has_errors {
            println!("{}", tr(Some(ctx), "\nScan completed with errors:"));
            for error in &errors {
                println!("  {}", sanitize_line(error));
            }
        } else if outcome.threats.is_empty() && !cancelled {
            println!("{}", tr(Some(ctx), "No threats found."));
        }
    }
    if cancelled {
        130
    } else if !outcome.threats.is_empty() {
        1
    } else if has_errors {
        2
    } else {
        0
    }
}

/// A `linux-defender yara scan` that could not check anything: exit 2 like a
/// failed ClamAV scan, so it is never mistaken for a match (1) or a clean result (0).
#[cfg(feature = "yara")]
fn scan_failure(ctx: &Context, error: String) -> i32 {
    eprintln!("{}: {}", tr(Some(ctx), "error"), sanitize_line(&error));
    2
}

fn has_help(args: &[String]) -> bool {
    args.iter()
        .take_while(|arg| arg.as_str() != "--")
        .any(|arg| arg == "--help" || arg == "-h")
}

fn argument_error(ctx: &Context, message: &str) -> i32 {
    eprintln!("{}: {}", tr(Some(ctx), "error"), tr(Some(ctx), message));
    2
}

fn operation_error(ctx: &Context, error: String) -> i32 {
    eprintln!("{}: {error}", tr(Some(ctx), "error"));
    1
}

fn print_json(value: &Value) {
    println!(
        "{}",
        serde_json::to_string_pretty(value).expect("JSON values serialize")
    );
}

fn format_size(bytes: u64) -> String {
    if bytes < 1024 {
        format!("{bytes} B")
    } else if bytes < 1024 * 1024 {
        format!("{:.1} KB", bytes as f64 / 1024.0)
    } else if bytes < 1024 * 1024 * 1024 {
        format!("{:.1} MB", bytes as f64 / (1024.0 * 1024.0))
    } else {
        format!("{:.1} GB", bytes as f64 / (1024.0 * 1024.0 * 1024.0))
    }
}

fn format_timestamp(timestamp: Option<&str>) -> String {
    let Some(timestamp) = timestamp else {
        return "N/A".to_owned();
    };
    // History and quarantine are read in one place, so show every row in this
    // machine's zone; the stored offset is an implementation detail.
    if let Some(local) = crate::common::local_timestamp(timestamp, "%Y-%m-%d %H:%M") {
        return local;
    }
    // A timestamp with no zone cannot be converted honestly; show it as written.
    jiff::civil::DateTime::strptime("%Y-%m-%dT%H:%M:%S%.f", timestamp)
        .or_else(|_| jiff::civil::DateTime::strptime("%Y-%m-%dT%H:%M:%S", timestamp))
        .ok()
        .map(|parsed| parsed.strftime("%Y-%m-%d %H:%M").to_string())
        .unwrap_or_else(|| crate::common::sanitize_line(timestamp).to_owned())
}

fn print_table(headers: &[String], rows: &[Vec<String>]) {
    if rows.is_empty() {
        return;
    }
    let mut widths = headers.iter().map(String::len).collect::<Vec<_>>();
    for row in rows {
        for (index, cell) in row.iter().enumerate() {
            if index < widths.len() {
                widths[index] = widths[index].max(cell.len());
            }
        }
    }
    let header = headers
        .iter()
        .zip(&widths)
        .map(|(header, width)| format!("{header:<width$}"))
        .collect::<Vec<_>>()
        .join("  ");
    println!("{header}");
    println!("{}", "─".repeat(header.len()));
    for row in rows {
        println!(
            "{}",
            row.iter()
                .enumerate()
                .map(|(index, cell)| if index < widths.len() {
                    format!("{cell:<width$}", width = widths[index])
                } else {
                    cell.clone()
                })
                .collect::<Vec<_>>()
                .join("  ")
        );
    }
}

fn round_hundredths(value: f64) -> f64 {
    (value * 100.0).round() / 100.0
}

#[cfg(test)]
mod tests {
    use super::{format_timestamp, scan_output_engines};
    use serde_json::json;

    #[test]
    fn scan_json_engines_fall_back_to_clamav_for_legacy_and_empty_results() {
        let legacy = json!({
            "status": "clean",
            "backend": "daemon",
            "per_target_results": [{"path": "/a", "backend": "daemon"}]
        });
        assert_eq!(scan_output_engines(&legacy), vec![json!("clamav")]);

        let explicit_empty = json!({"engines": [], "per_target_results": []});
        assert_eq!(scan_output_engines(&explicit_empty), vec![json!("clamav")]);

        let blanks = json!({"engines": [""], "per_target_results": [{"engines": ["  "]}]});
        assert_eq!(scan_output_engines(&blanks), vec![json!("clamav")]);

        let legacy_targets = json!({
            "per_target_results": [
                {"engines": ["clamav", "yara-x"]},
                {"engines": ["clamav"]}
            ]
        });
        assert_eq!(
            scan_output_engines(&legacy_targets),
            vec![json!("clamav"), json!("yara-x")]
        );

        let modern = json!({"engines": ["clamav", "yara-x"]});
        assert_eq!(
            scan_output_engines(&modern),
            vec![json!("clamav"), json!("yara-x")]
        );
    }

    #[test]
    fn listed_timestamps_use_one_zone_whatever_offset_was_stored() {
        // A history is read in one place. Printing each row with the offset it
        // was written with made two rows an hour apart appear out of order.
        let utc = format_timestamp(Some("2026-01-01T10:00:00+00:00"));
        let plus_two = format_timestamp(Some("2026-01-01T12:00:00+02:00"));
        assert_eq!(utc, plus_two, "the same instant must render the same way");
        assert_eq!(format_timestamp(None), "N/A");
        // A timestamp without a zone cannot be converted honestly, so it is
        // shown as written rather than shifted by a guess.
        assert_eq!(
            format_timestamp(Some("2026-01-01T10:00:00")),
            "2026-01-01 10:00"
        );
    }

    use super::{is_cli_in, resolve_scan_path};
    use crate::common::path_to_wire;
    use std::os::unix::ffi::OsStringExt;
    use std::path::Path;

    #[test]
    fn cwd_path_named_like_subcommand_is_cli_only_with_extra_arguments() {
        let root = tempfile::tempdir().expect("tempdir");
        std::fs::create_dir(root.path().join("scan")).expect("scan directory");
        let args = vec!["scan".to_owned()];
        assert!(!is_cli_in(&args, root.path()));
        let with_flags = vec!["scan".to_owned(), "--json".to_owned()];
        assert!(is_cli_in(&with_flags, root.path()));
        assert!(is_cli_in(
            &args,
            Path::new("/nonexistent-cwd-for-cli-tests")
        ));
        assert!(is_cli_in(&["--help".to_owned()], root.path()));
    }

    #[test]
    fn utf8_cli_target_keeps_non_utf8_resolved_bytes() {
        let root = tempfile::tempdir().expect("tempdir");
        let raw = root
            .path()
            .join(std::ffi::OsString::from_vec(b"raw-\xff".to_vec()));
        std::fs::write(&raw, b"test").expect("write target");
        let link = root.path().join("utf8-link");
        std::os::unix::fs::symlink(&raw, &link).expect("symlink");

        let resolved = resolve_scan_path(link.to_str().expect("utf8 link")).expect("resolved");
        assert_eq!(resolved, path_to_wire(&raw));
        assert!(resolved.starts_with("file:"));
    }
}
