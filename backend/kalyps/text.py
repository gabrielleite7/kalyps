"""Concordância e comparação de textos em português."""

import re
import unicodedata


def count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def terms(text: str) -> list[str]:
    """Palavras sem acento, em minúsculas e no singular, para comparar 'permissões' com 'permissao'."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    out = []
    for w in re.findall(r"[a-z0-9_]{2,}", plain):
        if w.endswith("oes"):
            w = w[:-3] + "ao"
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out
