/// An integer above zero.
fn is_positive_int(v: i64) -> Result<i64, SemaError> {
    if v <= 0 {
        return Err(SemaError::invalid(format!("{v} must be positive")));
    }
    Ok(v)
}

int_format!(PositiveInt, is_positive_int);
