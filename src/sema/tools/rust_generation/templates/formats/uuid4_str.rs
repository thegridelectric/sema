/// `^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$`: a lowercase
/// version-4 UUID in canonical text form.
fn is_uuid4_str(v: String) -> Result<String, SemaError> {
    let groups: Vec<&str> = v.split('-').collect();
    let lengths_ok = groups.len() == 5 && groups.iter().map(|g| g.len()).eq([8, 4, 4, 4, 12]);
    let hex_ok = groups.iter().all(|g| g.chars().all(is_lower_hex));
    let version_ok = lengths_ok && groups[2].starts_with('4');
    let variant_ok = lengths_ok && groups[3].starts_with(['8', '9', 'a', 'b']);
    if lengths_ok && hex_ok && version_ok && variant_ok {
        return Ok(v);
    }
    Err(SemaError::invalid(format!("<{v}>: Fails uuid4.str format.")))
}

str_format!(UUID4Str, is_uuid4_str);
