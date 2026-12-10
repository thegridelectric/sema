//! The snapshot's round-trip: every sample in `samples/` decodes at its own version and
//! re-encodes to the same dict, and a superseded version also upgrades to the latest. A
//! version whose upgrade needs out-of-band context refuses with `UpgradeRequiresContext`,
//! which is an expected outcome.
//!
//! Call `run_roundtrip` from a test with the vendored `samples/` directory.

use std::path::Path;

use serde_json::Value;

use super::base::SemaError;
use super::codec::{current_version, Decoded, Mode, SemaCodec};

/// A sample that did not round-trip, and why.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RoundTripFailure {
    pub sample: String,
    pub reason: String,
}

fn failure(sample: &str, reason: String) -> Option<RoundTripFailure> {
    Some(RoundTripFailure { sample: sample.to_string(), reason })
}

pub fn check_sample(path: &Path) -> Option<RoundTripFailure> {
    let name = path.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default();
    let raw = match std::fs::read(path) {
        Ok(raw) => raw,
        Err(e) => return failure(&name, format!("sample is unreadable: {e}")),
    };
    let data: Value = match serde_json::from_slice(&raw) {
        Ok(data) => data,
        Err(e) => return failure(&name, format!("sample is not valid JSON: {e}")),
    };
    let codec = SemaCodec;
    let word = match codec.from_dict(&data, Mode::Strict, false) {
        Ok(Decoded::Word(word)) => word,
        Ok(Decoded::Degraded(_)) => unreachable!("strict mode never degrades"),
        Err(e) => return failure(&name, format!("decode failed: {e}")),
    };
    let reencoded = Value::Object(word.to_dict());
    if reencoded != data {
        return failure(
            &name,
            format!("re-encoded form differs from the sample. sample={data} reencoded={reencoded}"),
        );
    }
    let type_name = data.get("TypeName").and_then(Value::as_str).unwrap_or_default();
    let version = data.get("Version").and_then(Value::as_str);
    if current_version(type_name).is_some_and(|current| current != version) {
        match codec.from_dict(&data, Mode::Strict, true) {
            Ok(_) | Err(SemaError::UpgradeRequiresContext(_)) => {}
            Err(e) => return failure(&name, format!("upgrade decode-old -> latest failed: {e}")),
        }
    }
    None
}

/// Every sample in `samples_dir`, in name order; the failures.
pub fn run_roundtrip(samples_dir: &Path) -> Vec<RoundTripFailure> {
    let Ok(entries) = std::fs::read_dir(samples_dir) else {
        return Vec::new();
    };
    let mut paths: Vec<_> = entries
        .filter_map(Result::ok)
        .map(|e| e.path())
        .filter(|p| p.extension().is_some_and(|ext| ext == "json"))
        .collect();
    paths.sort();
    paths.iter().filter_map(|p| check_sample(p)).collect()
}
