/// At least one character.
fn is_non_empty_string(v: String) -> Result<String, SemaError> {
    if v.is_empty() {
        return Err(SemaError::invalid("String should have at least 1 character"));
    }
    Ok(v)
}

str_format!(NonEmptyString, is_non_empty_string);
