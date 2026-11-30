#![no_main]

use libfuzzer_sys::fuzz_target;
use linux_defender_core::config::fuzz_config_round_trip;

fuzz_target!(|data: &[u8]| {
    fuzz_config_round_trip(data);
});
