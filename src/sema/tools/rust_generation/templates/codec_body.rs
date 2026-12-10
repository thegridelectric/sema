/// A best-effort decode of a version this snapshot does not hold. Not a valid word: never
/// use it for control logic.
#[derive(Clone, Debug, PartialEq)]
pub struct DegradedSemaType {
    pub type_name: String,
    pub version: Option<Value>,
    pub raw: Map<String, Value>,
    pub known_fields: Map<String, Value>,
    pub unknown_fields: Map<String, Value>,
}

/// A decode's result: a word, or in degraded mode a best-effort reading.
#[derive(Clone, Debug, PartialEq)]
pub enum Decoded {
    Word(SemaWord),
    Degraded(Box<DegradedSemaType>),
}

/// Strict refuses what the snapshot cannot decode; degraded reads it best-effort.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Mode {
    Strict,
    Degraded,
}

fn type_name_text(value: &Value) -> String {
    match value {
        Value::String(s) => s.clone(),
        other => other.to_string(),
    }
}

/// Decodes the words of this snapshot.
#[derive(Clone, Copy, Debug, Default)]
pub struct SemaCodec;

impl SemaCodec {
    /// The word `data` names: at its own version, or at the latest when `auto_upgrade`.
    pub fn from_dict(&self, data: &Value, mode: Mode, auto_upgrade: bool) -> Result<Decoded, SemaError> {
        let Value::Object(map) = data else {
            return Err(SemaError::invalid("Input must be dict"));
        };
        let Some(type_name_value) = map.get("TypeName") else {
            return Err(SemaError::invalid("Missing TypeName"));
        };
        if !recursively_pascal(data) {
            return Err(SemaError::invalid("Input must be PascalCase"));
        }
        let type_name = type_name_text(type_name_value);
        let version_value = map.get("Version");
        let version = version_value.and_then(Value::as_str);

        let Some(current) = current_version(&type_name).filter(|_| type_name_value.is_string()) else {
            if mode == Mode::Degraded {
                return Ok(Decoded::Degraded(Box::new(DegradedSemaType {
                    type_name,
                    version: version_value.cloned(),
                    raw: map.clone(),
                    known_fields: Map::new(),
                    unknown_fields: map.clone(),
                })));
            }
            return Err(SemaError::invalid(format!("Unknown type {type_name}")));
        };

        let version_is_string = version_value.is_none_or(Value::is_string);
        if version_is_string && version == current {
            if let Some(word) = SemaWord::decode_at(&type_name, version, data) {
                return word.map(Decoded::Word);
            }
        }
        if version_is_string && version.is_some() {
            if let Some(word) = SemaWord::decode_at(&type_name, version, data) {
                let word = word?;
                return Ok(Decoded::Word(if auto_upgrade { word.to_latest()? } else { word }));
            }
        }

        if mode == Mode::Strict {
            let shown = version_value.map_or("None".to_string(), type_name_text);
            return Err(SemaError::invalid(format!("Unsupported version {shown} for {type_name}")));
        }

        let (wire_names, snake_names) = current_field_names(&type_name);
        let valid = |key: &str| wire_names.contains(&key) || snake_names.contains(&key);
        let mut known_fields = Map::new();
        let mut unknown_fields = Map::new();
        for (key, value) in map {
            if valid(key) || valid(&pascal_to_snake(key)) {
                known_fields.insert(key.clone(), value.clone());
            } else {
                unknown_fields.insert(key.clone(), value.clone());
            }
        }
        Ok(Decoded::Degraded(Box::new(DegradedSemaType {
            type_name,
            version: version_value.cloned(),
            raw: map.clone(),
            known_fields,
            unknown_fields,
        })))
    }

    /// `from_dict` in strict mode, narrowed to the word `T`.
    pub fn from_dict_as<T>(&self, data: &Value, auto_upgrade: bool) -> Result<T, SemaError>
    where
        T: TryFrom<SemaWord, Error = SemaError>,
    {
        match self.from_dict(data, Mode::Strict, auto_upgrade)? {
            Decoded::Word(word) => T::try_from(word),
            Decoded::Degraded(_) => unreachable!("strict mode never degrades"),
        }
    }

    /// The word in `data`, upgraded to its latest version.
    pub fn from_bytes(&self, data: &[u8], mode: Mode) -> Result<Decoded, SemaError> {
        let value: Value =
            serde_json::from_slice(data).map_err(|e| SemaError::invalid(format!("Invalid JSON: {e}")))?;
        self.from_dict(&value, mode, true)
    }

    pub fn to_bytes<T: SemaType>(&self, msg: &T) -> Vec<u8> {
        msg.to_bytes()
    }
}
