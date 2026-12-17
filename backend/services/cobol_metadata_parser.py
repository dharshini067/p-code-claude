import re
from pathlib import Path

from services.query_models import MetadataAnalysis

_SQL_KEYWORDS = {
    "SELECT",
    "FROM",
    "WHERE",
    "AND",
    "OR",
    "INTO",
    "VALUES",
    "SET",
    "UPDATE",
    "DELETE",
    "INSERT",
    "JOIN",
    "LEFT",
    "RIGHT",
    "INNER",
    "OUTER",
    "FULL",
    "ON",
    "GROUP",
    "BY",
    "ORDER",
    "HAVING",
    "UNION",
    "ALL",
    "DISTINCT",
    "AS",
    "FOR",
    "WITH",
    "UR",
    "CS",
    "RS",
    "RR",
    "FETCH",
    "FIRST",
    "ROW",
    "ROWS",
    "ONLY",
    "OF",
    "CURSOR",
    "OPEN",
    "CLOSE",
}

_PROGRAM_ID_RE = re.compile(
    r"\bPROGRAM-ID\.\s+([A-Z0-9_-]+)",
    re.IGNORECASE,
)
_COPY_RE = re.compile(
    r"\bCOPY\s+['\"]?([A-Z0-9_$-]+)['\"]?",
    re.IGNORECASE,
)
_CALL_RE = re.compile(
    r"\bCALL\s+['\"]?([A-Z0-9_$-]+)['\"]?",
    re.IGNORECASE,
)
_EXEC_SQL_RE = re.compile(
    r"\bEXEC\s+SQL\b(.*?)\bEND-EXEC\b",
    re.IGNORECASE | re.DOTALL,
)
_SQL_REF_RE = re.compile(
    r"\b(?:FROM|JOIN|INTO|UPDATE)\s+([A-Z0-9_$.-]+)",
    re.IGNORECASE,
)
_SECTION_RE = re.compile(
    r"^\s{0,7}([A-Z0-9-]+)\s+SECTION\b",
    re.IGNORECASE | re.MULTILINE,
)


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = item.strip().strip("'\"")
        if not cleaned:
            continue
        key = cleaned.upper()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


def extract_cobol_metadata(source: str, artifact_name: str) -> MetadataAnalysis:
    stem = Path(artifact_name).stem
    prog_match = _PROGRAM_ID_RE.search(source)
    module_name = prog_match.group(1).upper() if prog_match else stem.upper()

    sql_tables: list[str] = []
    for sql_block in _EXEC_SQL_RE.findall(source):
        # Strip COBOL continuation/comment indicators and host variables (:WS-VAR)
        cleaned_sql = re.sub(r":[A-Z0-9_-]+", "", sql_block, flags=re.IGNORECASE)
        for match in _SQL_REF_RE.findall(cleaned_sql):
            token = match.strip(".,;").upper()
            if token and token not in _SQL_KEYWORDS and not token.startswith(":"):
                sql_tables.append(token)

    copies = _COPY_RE.findall(source)
    calls = _CALL_RE.findall(source)
    dependencies = _dedupe_preserve_order(
        [f"COPY:{c.upper()}" for c in copies] + [f"CALL:{c.upper()}" for c in calls]
    )

    sections = _dedupe_preserve_order(_SECTION_RE.findall(source))
    purpose = (
        f"COBOL program {module_name} with {len(sections)} section(s) "
        f"({', '.join(sections[:5])})"
        if sections
        else f"COBOL program {module_name}"
    )

    business_rules: list[str] = []
    for line in source.splitlines():
        code_part = line[6:] if len(line) > 6 else line
        if re.search(r"\b(EVALUATE|IF)\b", code_part, re.IGNORECASE):
            compact = " ".join(code_part.strip().split())
            if compact and len(compact) <= 140:
                business_rules.append(compact)
        if len(business_rules) >= 15:
            break

    return MetadataAnalysis(
        module_name=module_name,
        purpose=purpose,
        tables=_dedupe_preserve_order(sql_tables),
        views=[],
        indexes=[],
        primary_keys=[],
        foreign_keys=[],
        business_rules=_dedupe_preserve_order(business_rules),
        dependencies=dependencies,
    )