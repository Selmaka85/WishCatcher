"""
Compară texte după cuvinte, nu după o listă închisă de fraze.
Folosit la frecvență, la combinarea wish-urilor și la clasarea căutărilor.
"""

import re
from typing import Iterable, Set

_TOKEN = re.compile(r"[0-9a-zăâîșțéèáóöü]+", re.IGNORECASE)

_STOP = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "you", "your", "have", "has", "not", "but", "can", "all", "any", "just",
    "și", "sau", "dar", "din", "pentru", "este", "sunt", "un", "o", "la", "în",
    "in", "pe", "cu", "de", "ca", "mai", "nu", "se", "sa", "să", "ce", "cum",
    "care", "daca", "dacă", "fie", "fost", "așa", "asa", "doar", "tot", "iar",
}


def tokens(text: str) -> Set[str]:
    """Cuvinte semnificative, fără semne și fără stop-words."""
    if not text:
        return set()
    found = {match.group(0).lower() for match in _TOKEN.finditer(text)}
    return {word for word in found if len(word) > 2 and word not in _STOP}


def jaccard(left: Iterable[str], right: Iterable[str]) -> float:
    """Similaritate între două mulțimi de cuvinte. 0 când una e goală."""
    a = set(left)
    b = set(right)
    if not a or not b:
        return 0.0
    union = a | b
    if not union:
        return 0.0
    return len(a & b) / len(union)


def looks_romanian(text: str) -> bool:
    """True când textul are diacritice sau cuvinte românești frecvente."""
    if not text:
        return False
    if any(char in text for char in "ăâîșțĂÂÎȘȚ"):
        return True
    lowered = text.lower()
    markers = (
        "vreau", "nu exista", "nu există", "aplicație", "aplicatie",
        "pentru", "lipsește", "lipseste", "aș ", "as vrea", "în românia",
        "in romania", "m-am săturat", "m-am saturat",
    )
    return any(marker in lowered for marker in markers)
