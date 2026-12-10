//! The base of a generated Sema runtime: the error a decode or an upgrade raises, the trait
//! every type implements, the literal `TypeName` and `Version` fields, and the PascalCase
//! check on keys.

use std::fmt;

use serde::de::DeserializeOwned;
use serde::Serialize;
use serde_json::{Map, Value};

/// Why a message did not decode, validate or upgrade.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum SemaError {
    /// The message is not valid for the word it names.
    Invalid(String),
    /// An upgrade needs out-of-band context the message does not carry, so it refuses rather
    /// than fabricating values. A round-trip treats this as an expected outcome.
    UpgradeRequiresContext(String),
}

impl SemaError {
    pub fn invalid(message: impl Into<String>) -> Self {
        SemaError::Invalid(message.into())
    }

    pub fn upgrade_requires_context(message: impl Into<String>) -> Self {
        SemaError::UpgradeRequiresContext(message.into())
    }
}

impl fmt::Display for SemaError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            SemaError::Invalid(message) | SemaError::UpgradeRequiresContext(message) => f.write_str(message),
        }
    }
}

impl std::error::Error for SemaError {}

/// `^[A-Z][a-zA-Z0-9]*$`: a serialized field name.
pub fn is_pascal_case(s: &str) -> bool {
    let mut chars = s.chars();
    chars.next().is_some_and(|c| c.is_ascii_uppercase()) && chars.all(|c| c.is_ascii_alphanumeric())
}

/// Every key that starts with a letter, at every depth, is PascalCase.
pub fn recursively_pascal(value: &Value) -> bool {
    match value {
        Value::Object(map) => map.iter().all(|(key, value)| {
            let starts_with_letter = key.chars().next().is_some_and(char::is_alphabetic);
            (!starts_with_letter || is_pascal_case(key)) && recursively_pascal(value)
        }),
        Value::Array(items) => items.iter().all(recursively_pascal),
        _ => true,
    }
}

/// `GNodeAlias` -> `g_node_alias`: an underscore before every capital but the first.
pub fn pascal_to_snake(name: &str) -> String {
    let mut snake = String::with_capacity(name.len() + 4);
    for (i, c) in name.chars().enumerate() {
        if i > 0 && c.is_ascii_uppercase() {
            snake.push('_');
        }
        snake.extend(c.to_lowercase());
    }
    snake
}

/// A word of the vocabulary that crosses the wire: a type with its `TypeName` and, when
/// versioned, its `Version`.
pub trait SemaType: Serialize + DeserializeOwned + Clone + fmt::Debug + PartialEq {
    const TYPE_NAME: &'static str;
    const VERSION: Option<&'static str>;
    /// The serialized field names, `TypeName` and `Version` first.
    const FIELD_NAMES: &'static [&'static str];

    /// The axioms of every word this one holds, then its own, in order.
    fn validate(&self) -> Result<(), SemaError>;

    fn to_bytes(&self) -> Vec<u8> {
        serde_json::to_vec(self).expect("a sema type always serializes")
    }

    fn to_dict(&self) -> Map<String, Value> {
        match serde_json::to_value(self).expect("a sema type always serializes") {
            Value::Object(map) => map,
            _ => unreachable!("a sema type serializes to an object"),
        }
    }

    fn from_dict(d: &Value) -> Result<Self, SemaError> {
        if !recursively_pascal(d) {
            return Err(SemaError::invalid("Dictionary must be recursively PascalCase"));
        }
        let word: Self =
            serde_json::from_value(d.clone()).map_err(|e| SemaError::invalid(format!("Validation failed: {e}")))?;
        word.validate().map_err(|e| match e {
            SemaError::Invalid(message) => SemaError::invalid(format!("Validation failed: {message}")),
            other => other,
        })?;
        Ok(word)
    }

    fn from_bytes(json_bytes: &[u8]) -> Result<Self, SemaError> {
        let d: Value =
            serde_json::from_slice(json_bytes).map_err(|e| SemaError::invalid(format!("Invalid JSON: {e}")))?;
        Self::from_dict(&d)
    }
}

/// A literal field: `TypeName` or `Version`. It serializes as its one value, refuses any other
/// on decode, and is its value when the field is absent.
macro_rules! sema_literal {
    ($name:ident, $value:literal) => {
        #[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
        pub struct $name;

        impl $name {
            pub const VALUE: &'static str = $value;
        }

        impl serde::Serialize for $name {
            fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
                serializer.serialize_str($value)
            }
        }

        impl<'de> serde::Deserialize<'de> for $name {
            fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
                let value = String::deserialize(deserializer)?;
                if value == $value {
                    Ok($name)
                } else {
                    Err(serde::de::Error::custom(format!("Input should be '{}', got '{}'", $value, value)))
                }
            }
        }
    };
}

pub(crate) use sema_literal;

/// Python's `repr` of a float, for axiom messages: shortest round-trip digits, with an
/// exponent below 1e-4 and from 1e16.
pub fn float_repr(x: f64) -> String {
    if x.is_nan() {
        return "nan".into();
    }
    if x.is_infinite() {
        return if x > 0.0 { "inf".into() } else { "-inf".into() };
    }
    if x == 0.0 {
        return if x.is_sign_negative() { "-0.0".into() } else { "0.0".into() };
    }
    let sci = format!("{x:e}");
    let (mantissa, exp) = sci.split_once('e').expect("{:e} has an exponent");
    let exp: i32 = exp.parse().expect("{:e} exponent is an integer");
    let sign = if mantissa.starts_with('-') { "-" } else { "" };
    let digits: String = mantissa.chars().filter(char::is_ascii_digit).collect();
    if !(-4..16).contains(&exp) {
        let (first, rest) = digits.split_at(1);
        let frac = if rest.is_empty() { String::new() } else { format!(".{rest}") };
        let esign = if exp < 0 { '-' } else { '+' };
        return format!("{sign}{first}{frac}e{esign}{:02}", exp.abs());
    }
    let point = exp + 1;
    let body = if point <= 0 {
        format!("0.{}{digits}", "0".repeat((-point) as usize))
    } else if point as usize >= digits.len() {
        format!("{digits}{}.0", "0".repeat(point as usize - digits.len()))
    } else {
        let (int, frac) = digits.split_at(point as usize);
        format!("{int}.{frac}")
    };
    format!("{sign}{body}")
}

/// Python's `repr` of a list of floats, for axiom messages.
pub fn float_list_repr(values: &[f64]) -> String {
    format!("[{}]", values.iter().map(|v| float_repr(*v)).collect::<Vec<_>>().join(", "))
}
