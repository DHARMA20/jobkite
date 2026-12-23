"""Degrees in the words forms use: "B.Tech" = "Bachelor of Technology", "B.Com" = "Bachelor of Commerce (B.Com)", "MBBS" = "Bachelor of Medicine...".

One reference table for every profession (like the state codes). `match(degree, options)` picks the row for a degree: the same degree, else its
sister (B.E. and B.Tech: many lists hold only one of them), else the one plain level row ("Bachelor's degree"). A row that names another subject
or level is never taken: "Bachelor of Arts" does not stand for B.Com."""
from __future__ import annotations

import re
import unicodedata

# key: (level, names). The first name is the full one.
TABLE: dict[str, tuple[str, list[str]]] = {
    "be": ("bachelor", ["bachelor of engineering", "be"]),
    "btech": ("bachelor", ["bachelor of technology", "btech"]),
    "bsc": ("bachelor", ["bachelor of science", "bsc", "bs"]),
    "ba": ("bachelor", ["bachelor of arts", "ba"]),
    "bcom": ("bachelor", ["bachelor of commerce", "bcom"]),
    "bba": ("bachelor", ["bachelor of business administration", "bba"]),
    "bms": ("bachelor", ["bachelor of management studies", "bms"]),
    "bca": ("bachelor", ["bachelor of computer applications", "bachelor of computer application", "bca"]),
    "bed": ("bachelor", ["bachelor of education", "bed"]),
    "bpharm": ("bachelor", ["bachelor of pharmacy", "bpharm", "bpharma"]),
    "barch": ("bachelor", ["bachelor of architecture", "barch"]),
    "bdes": ("bachelor", ["bachelor of design", "bdes"]),
    "bfa": ("bachelor", ["bachelor of fine arts", "bfa"]),
    "bpt": ("bachelor", ["bachelor of physiotherapy", "bpt"]),
    "bhm": ("bachelor", ["bachelor of hotel management", "bhm"]),
    "llb": ("bachelor", ["bachelor of laws", "bachelor of law", "bachelor of legislative law", "llb"]),
    "mbbs": ("bachelor", ["bachelor of medicine and bachelor of surgery", "bachelor of medicine bachelor of surgery", "bachelor of medicine", "mbbs"]),
    "bds": ("bachelor", ["bachelor of dental surgery", "bds"]),
    "me": ("master", ["master of engineering", "me"]),
    "mtech": ("master", ["master of technology", "mtech"]),
    "msc": ("master", ["master of science", "msc", "ms"]),
    "ma": ("master", ["master of arts", "ma"]),
    "mcom": ("master", ["master of commerce", "mcom"]),
    "mba": ("master", ["master of business administration", "masters in business administration", "mba"]),
    "mca": ("master", ["master of computer applications", "master of computer application", "mca"]),
    "med": ("master", ["master of education", "med"]),
    "mpharm": ("master", ["master of pharmacy", "mpharm", "mpharma"]),
    "msw": ("master", ["master of social work", "msw"]),
    "llm": ("master", ["master of laws", "master of law", "llm"]),
    "pgdm": ("master", ["post graduate diploma in management", "postgraduate diploma in management", "pgdm"]),
    "phd": ("doctorate", ["doctor of philosophy", "phd"]),
    "gnm": ("diploma", ["general nursing and midwifery", "general nursing midwifery", "gnm"]),
    "anm": ("diploma", ["auxiliary nursing and midwifery", "auxiliary nursing midwifery", "anm"]),
}
SISTER = {"be": "btech", "btech": "be", "me": "mtech", "mtech": "me"}
LEVELS: dict[str, list[str]] = {
    "bachelor": ["bachelors degree", "bachelor degree", "bachelors", "bachelor", "undergraduate degree", "undergraduate", "under graduate", "ug"],
    "master": ["masters degree", "master degree", "masters", "master", "postgraduate degree", "postgraduate", "post graduate", "post graduation", "pg"],
    "doctorate": ["doctorate degree", "doctoral degree", "doctorate", "doctoral"],
    "diploma": ["diploma"],
}
_FILLER = {"degree", "of", "in", "the", "and", "or", "equivalent", "hons", "honours", "honors", "course", "level", "completed", "full", "time", "year", "years", "3", "4", "5"}


def _norm(text: str) -> str:
    """'B. Tech. (Hons)' -> 'btech hons', "Bachelor's" -> 'bachelors'."""
    t = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower().replace("'", "")
    t = re.sub(r"[^a-z0-9]+", " ", t.replace(".", "")).strip()
    return re.sub(r"\b(ph) (d)\b", r"\1\2", re.sub(r"\b([bm]) (tech|sc|com|ed|pharm|arch|des|e|a)\b", r"\1\2", t))   # "b tech", "ph d"


def _take(text: str) -> tuple[list[str], str]:
    """The degrees a text names, and the words left over."""
    found = []
    names = sorted(((n, k) for k, (_l, ns) in TABLE.items() for n in ns), key=lambda x: -len(x[0]))
    for n, k in names:
        new = re.sub(rf"\b{n}\b", " ", text)
        if new != text:
            text = new
            if k not in found:
                found.append(k)
    return found, text


def _level(text: str) -> tuple[str, str]:
    for lv, names in LEVELS.items():
        for n in names:
            if re.search(rf"\b{n}\b", text):
                return lv, re.sub(rf"\b{n}\b", " ", text)
    return "", text


def degree_of(value: str) -> str:
    """The degree a value STARTS with ("B.Sc Nursing" -> bsc), '' when it is not a degree."""
    t = _norm(value)
    hits = [(len(n), k) for k, (_l, ns) in TABLE.items() for n in ns if re.match(rf"{n}\b", t)]
    return max(hits)[1] if hits else ""


def level_of(value: str) -> str:
    """bachelor / master / doctorate / diploma, '' when unknown."""
    k = degree_of(value)
    return TABLE[k][0] if k else _level(_norm(value))[0]


def names(value: str) -> list[str]:
    """Other ways to write the same degree, for searching a list."""
    k = degree_of(value)
    return [n for n in TABLE[k][1] if n != _norm(value) and len(n) > 2] if k else []


def match(value: str, options: list[str]) -> str:
    """The option for this degree; '' when none fits or several do."""
    key = degree_of(value)
    lv = level_of(value)
    if not lv:
        return ""
    own = set(_take(_norm(value))[1].split()) | _FILLER | ({"engineering", "technology"} if key in SISTER else set())
    rows = []
    for o in options:
        keys, rest = _take(_norm(o))
        olv, rest = _level(rest)
        rows.append((o, keys, olv or (TABLE[keys[0]][0] if keys else ""), set(rest.split()) - own))
    for want in ([key, SISTER.get(key, "")] if key else []):
        # a row for this degree: names no other level ("B.Tech + M.Tech") and no subject the candidate did not write ("B.Sc Agriculture")
        fit = [(len(keys), o) for o, keys, _lv, extra in rows if want and want in keys and not extra and {TABLE[k][0] for k in keys} == {TABLE[want][0]}]
        if fit:
            best = [o for n, o in fit if n == min(fit)[0]]
            return best[0] if len(best) == 1 else ""
    plain = [o for o, keys, olv, extra in rows if olv == lv and not keys and not extra]
    return plain[0] if len(plain) == 1 else ""
