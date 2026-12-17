//! The snapshot build's gate: the Rust runtime's round-trip over `samples/`, and its wire
//! bytes against the Python runtime's for every sample, at its own version and upgraded.
//!
//! Usage: gate <samples dir> <python reference json>

use std::process::ExitCode;

use sema_gate::sema::base::SemaError;
use sema_gate::sema::codec::{Decoded, Mode, SemaCodec};
use sema_gate::sema::roundtrip::run_roundtrip;
use serde_json::Value;

fn word_bytes(decoded: Decoded) -> String {
    match decoded {
        Decoded::Word(word) => String::from_utf8(word.to_bytes()).expect("JSON is UTF-8"),
        Decoded::Degraded(_) => unreachable!("strict mode never degrades"),
    }
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().collect();
    let samples = std::path::Path::new(&args[1]);
    let reference: Value = serde_json::from_slice(&std::fs::read(&args[2]).expect("reference")).expect("JSON");
    let mut failures: Vec<String> =
        run_roundtrip(samples).into_iter().map(|f| format!("{}: {}", f.sample, f.reason)).collect();

    let codec = SemaCodec;
    let entries = reference.as_object().expect("reference is an object");
    for (name, entry) in entries {
        let data: Value = serde_json::from_slice(&std::fs::read(samples.join(name)).expect("sample")).expect("JSON");
        match codec.from_dict(&data, Mode::Strict, false) {
            Ok(decoded) => {
                let own = word_bytes(decoded);
                if Some(own.as_str()) != entry["own"].as_str() {
                    failures.push(format!("{name}: bytes differ from Python\n  python {}\n  rust   {own}", entry["own"]));
                }
            }
            Err(e) => failures.push(format!("{name}: decode failed: {e}")),
        }
        let expects_context = entry.get("upgrade_requires_context").is_some();
        if let Some(upgraded) = entry.get("upgraded").and_then(Value::as_str) {
            match codec.from_dict(&data, Mode::Strict, true) {
                Ok(decoded) => {
                    let rust = word_bytes(decoded);
                    if rust != upgraded {
                        failures.push(format!(
                            "{name}: upgraded bytes differ from Python\n  python {upgraded}\n  rust   {rust}"
                        ));
                    }
                }
                Err(e) => failures.push(format!("{name}: upgrade failed: {e}")),
            }
        } else if expects_context {
            match codec.from_dict(&data, Mode::Strict, true) {
                Err(SemaError::UpgradeRequiresContext(_)) => {}
                other => failures.push(format!(
                    "{name}: Python's upgrade needs context; Rust's gave {:?}",
                    other.map(|_| "a word")
                )),
            }
        }
    }

    if failures.is_empty() {
        println!("Rust round-trip OK: {} sample(s) decode, upgrade and re-encode byte-equal to Python.", entries.len());
        ExitCode::SUCCESS
    } else {
        println!("Rust round-trip FAILED for {} check(s):", failures.len());
        for failure in &failures {
            println!("  - {failure}");
        }
        ExitCode::FAILURE
    }
}
