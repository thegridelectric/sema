/// An integer at least zero.
fn is_non_negative_int(v: i64) -> Result<i64, SemaError> {
    if v < 0 {
        return Err(SemaError::invalid("Input should be greater than or equal to 0"));
    }
    Ok(v)
}

int_format!(NonNegativeInt, is_non_negative_int);
