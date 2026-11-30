# Fuzz harnesses (test-only)

Optional `cargo-fuzz` targets for the ClamAV transcript parsers and config
validation. They are not part of any shipped package. Run with:

```bash
cargo fuzz run scan_output
cargo fuzz run clamav_config
cargo fuzz run freshclam_output
```

The harness functions are gated behind the core `fuzzing` feature. Seeds live
under `fuzz/seeds/`. This harness is adapted from upstream ClamUI PR #391.

Upstream raw-text config/daemon seeds are inapplicable to our JSON config
harness and standalone scanner harness; equivalent in-format seeds are used
instead. No production behavior depends on this workspace.
