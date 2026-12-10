/// Unix milliseconds from 2000-01-01 to 3000-01-01, UTC.
fn is_utc_milliseconds(v: i64) -> Result<i64, SemaError> {
    if v < JAN_1_2000_S * 1000 {
        return Err(SemaError::invalid(format!("{v} must be after Jan 1 2000")));
    }
    if v > JAN_1_3000_S * 1000 {
        return Err(SemaError::invalid(format!("{v} must be before Jan 1 3000")));
    }
    Ok(v)
}

int_format!(UTCMilliseconds, is_utc_milliseconds);
