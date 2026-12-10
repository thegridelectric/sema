/// `^[0-9a-f]{40}(-dirty)?$`: a 40-character lowercase git hash, optionally suffixed -dirty.
fn is_git_commit(v: String) -> Result<String, SemaError> {
    let hash = v.strip_suffix("-dirty").unwrap_or(&v);
    if hash.chars().count() == 40 && hash.chars().all(is_lower_hex) {
        return Ok(v);
    }
    Err(SemaError::invalid(format!(
        "<{v}>: Fails git.commit format (a 40-character lowercase git hash, optionally suffixed -dirty)."
    )))
}

str_format!(GitCommit, is_git_commit);
