import re

_WORD = re.compile(r"[^\W_]+")


def contains_pattern(text: str) -> str:
    """An ILIKE pattern matching `text` anywhere, with LIKE wildcards escaped (escape='\\')."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def prefix_tsquery(text: str) -> str | None:
    """A to_tsquery string requiring every word, each as a prefix ("back eng" -> back:* & eng:*).

    Only letters and digits reach the query, so user input cannot cause a tsquery syntax
    error. Returns None when `text` has no words.
    """
    words = _WORD.findall(text)
    return " & ".join(f"{word}:*" for word in words) if words else None
