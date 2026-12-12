/**
 * Setting keys shared by more than one page.
 *
 * Each key must match the Rust settings default in
 * `crates/linux-defender-core/src/settings.rs` exactly; the desktop settings
 * contract test and `scripts/check-cross-layer.py` fail when one drifts.
 */

/** Power the computer off after an unattended scan that finds no threats. */
export const SHUTDOWN_AFTER_SCAN_SETTING = "shutdown_after_scan";
