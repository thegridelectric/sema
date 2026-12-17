/// `^[a-z][a-z0-9]*(\.[a-z0-9]+)*$`: lowercase alphanumeric words joined by dots, the first
/// starting with a letter.
fn is_left_right_dot(v: String) -> Result<String, SemaError> {
    let mut words = v.split('.');
    let first = words.next().unwrap_or("");
    let first_ok = first.chars().next().is_some_and(|c| c.is_ascii_lowercase())
        && first.chars().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit());
    let rest_ok = words.all(|w| !w.is_empty() && w.chars().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit()));
    if first_ok && rest_ok {
        return Ok(v);
    }
    Err(SemaError::invalid(format!("<{v}>: Fails LeftRightDot format.")))
}

str_format!(LeftRightDot, is_left_right_dot);
