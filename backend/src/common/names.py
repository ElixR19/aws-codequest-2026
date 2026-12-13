"""Name helpers shared by the API and certgen (PLAN §6 name-check)."""
import re
import unicodedata


def _strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def normalize_name(name):
    """NFKD, strip accents, lowercase, keep only a-z and spaces, collapse spaces.
    "  Ánanya   RAO " -> "ananya rao"."""
    s = _strip_accents(name or "").lower()
    s = re.sub(r"[^a-z ]+", "", s)
    return re.sub(r" +", " ", s).strip()


def initials(name):
    """"Ananya Rao" -> "A. R."   "Ravi" -> "R." """
    words = _strip_accents(name or "").replace("-", " ").split()
    letters = [w[0].upper() for w in words if w[0].isalpha()]
    return " ".join(f"{c}." for c in letters)


def valid_name(name):
    """2-60 chars, letters, spaces and . ' - only, at least 2 letters."""
    if not isinstance(name, str):
        return False
    name = name.strip()
    if not 2 <= len(name) <= 60:
        return False
    if not all(c.isalpha() or c in " .'-" for c in name):
        return False
    return sum(c.isalpha() for c in name) >= 2
