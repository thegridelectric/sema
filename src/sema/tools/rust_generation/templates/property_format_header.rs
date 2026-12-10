//! Property formats: each a newtype over its JSON primitive that validates on decode.

#[allow(unused_imports)]
use std::fmt;
#[allow(unused_imports)]
use std::ops::Deref;

use super::base::SemaError;

/// A format over a JSON integer, validated by `$check`.
#[allow(unused_macros)]
macro_rules! int_format {
    ($name:ident, $check:ident) => {
        #[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, serde::Serialize, serde::Deserialize)]
        #[serde(try_from = "i64", into = "i64")]
        pub struct $name(i64);

        impl $name {
            pub fn new(value: i64) -> Result<Self, SemaError> {
                $check(value).map($name)
            }

            pub fn get(self) -> i64 {
                self.0
            }
        }

        impl TryFrom<i64> for $name {
            type Error = SemaError;
            fn try_from(value: i64) -> Result<Self, SemaError> {
                $name::new(value)
            }
        }

        impl From<$name> for i64 {
            fn from(value: $name) -> i64 {
                value.0
            }
        }

        impl Deref for $name {
            type Target = i64;
            fn deref(&self) -> &i64 {
                &self.0
            }
        }

        impl fmt::Display for $name {
            fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                self.0.fmt(f)
            }
        }
    };
}

/// A format over a JSON string, validated by `$check`.
#[allow(unused_macros)]
macro_rules! str_format {
    ($name:ident, $check:ident) => {
        #[derive(Clone, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, serde::Serialize, serde::Deserialize)]
        #[serde(try_from = "String", into = "String")]
        pub struct $name(String);

        impl $name {
            pub fn new(value: impl Into<String>) -> Result<Self, SemaError> {
                $check(value.into()).map($name)
            }

            pub fn as_str(&self) -> &str {
                &self.0
            }
        }

        impl TryFrom<String> for $name {
            type Error = SemaError;
            fn try_from(value: String) -> Result<Self, SemaError> {
                $name::new(value)
            }
        }

        impl From<$name> for String {
            fn from(value: $name) -> String {
                value.0
            }
        }

        impl Deref for $name {
            type Target = str;
            fn deref(&self) -> &str {
                &self.0
            }
        }

        impl fmt::Display for $name {
            fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                self.0.fmt(f)
            }
        }
    };
}

// The support below serves whichever formats a snapshot holds; a snapshot without the
// formats that use one leaves it unused.

/// Unix seconds of 2000-01-01 and 3000-01-01, UTC.
#[allow(dead_code)]
const JAN_1_2000_S: i64 = 946_684_800;
#[allow(dead_code)]
const JAN_1_3000_S: i64 = 32_503_680_000;

#[allow(dead_code)]
fn is_lower_hex(c: char) -> bool {
    c.is_ascii_digit() || ('a'..='f').contains(&c)
}
