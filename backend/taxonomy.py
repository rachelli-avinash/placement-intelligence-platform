import re


def _e(name, aliases=(), languages=(), keywords=()):
    return {
        "name": name,
        "aliases": [a.lower() for a in aliases],
        "languages": list(languages),   # GitHub language names that prove the skill
        "keywords": list(keywords),     # words in repo name/description (weaker signal)
    }


TAXONOMY = [
    _e("Python", ["python3", "py"], ["Python"]),
    _e("Java", [], ["Java"]),
    _e("JavaScript", ["js", "ecmascript"], ["JavaScript"]),
    _e("TypeScript", ["ts"], ["TypeScript"]),
    _e("C", [], ["C"]),
    _e("C++", ["cpp"], ["C++"]),
    _e("C#", ["csharp"], ["C#"]),
    _e("Go", ["golang"], ["Go"]),
    _e("Rust", [], ["Rust"]),
    _e("PHP", [], ["PHP"]),
    _e("Kotlin", [], ["Kotlin"]),
    _e("HTML", [], ["HTML"]),
    _e("CSS", [], ["CSS", "SCSS"]),
    _e("SQL", ["mysql", "postgresql", "postgres", "sqlite"],
       ["SQL", "PLpgSQL", "TSQL", "PLSQL"], ["sql", "mysql", "postgres", "postgresql", "sqlite"]),
    _e("Shell", ["bash"], ["Shell"]),
    _e("Docker", [], ["Dockerfile"], ["docker"]),
    _e("React", ["reactjs", "react.js"], [], ["react"]),
    _e("Node.js", ["node", "nodejs"], [], ["nodejs", "node.js", "express"]),
    _e("FastAPI", [], [], ["fastapi"]),
    _e("Django", [], [], ["django"]),
    _e("Flask", [], [], ["flask"]),
    _e("Machine Learning", ["ml"], [], ["machine learning", "tensorflow", "pytorch", "scikit", "sklearn"]),
]


def canonical_name(raw: str) -> str:
    """'python3' -> 'Python'. Unknown skills are kept as typed."""
    cleaned = raw.strip()
    lowered = cleaned.lower()
    for entry in TAXONOMY:
        if lowered == entry["name"].lower() or lowered in entry["aliases"]:
            return entry["name"]
    return cleaned


def keyword_pattern(keywords):
    if not keywords:
        return None
    return re.compile(r"\b(" + "|".join(re.escape(k) for k in keywords) + r")\b")