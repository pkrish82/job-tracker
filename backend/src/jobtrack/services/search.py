def contains_pattern(text: str) -> str:
    """An ILIKE pattern matching `text` anywhere, with LIKE wildcards escaped (escape='\\')."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
