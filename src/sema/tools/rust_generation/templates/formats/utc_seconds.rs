/// Unix seconds from 2000-01-01 to 3000-01-01, UTC.
fn is_utc_seconds(v: i64) -> Result<i64, SemaError> {
    if v < JAN_1_2000_S {
        return Err(SemaError::invalid(format!("{v}: Fails UTCSeconds format! Must be after Jan 1 2000")));
    }
    if v > JAN_1_3000_S {
        return Err(SemaError::invalid(format!("{v}: Fails UTCSeconds format! Must be before Jan 1 3000")));
    }
    Ok(v)
}

int_format!(UTCSeconds, is_utc_seconds);
