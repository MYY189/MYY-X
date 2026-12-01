def clean_name(value):
    """Returns a tidy name (letters, spaces, hyphens, apostrophes, periods; 1 to 30 characters) or None."""
    value = " ".join(str(value or "").split())
    if not 1 <= len(value) <= 30:
        return None
    if not all(ch.isalpha() or ch in " '-." for ch in value):
        return None
    return value if any(ch.isalpha() for ch in value) else None
