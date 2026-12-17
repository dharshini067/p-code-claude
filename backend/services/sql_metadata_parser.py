import re

from services.query_models import SQLMetadata

IDENTIFIER = r'(?:"[^"]+"|[A-Za-z_][A-Za-z0-9_$#]*)'

TABLE_PATTERN = re.compile(
    rf"\bCREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?P<name>{IDENTIFIER})",
    re.IGNORECASE,
)
VIEW_PATTERN = re.compile(
    rf"\bCREATE\s+(?:OR\s+REPLACE\s+)?VIEW\s+(?P<name>{IDENTIFIER})",
    re.IGNORECASE,
)
INDEX_PATTERN = re.compile(
    rf"\bCREATE\s+(?:UNIQUE\s+)?INDEX\s+(?P<name>{IDENTIFIER})",
    re.IGNORECASE,
)
CONSTRAINT_PATTERN = re.compile(
    rf"\bALTER\s+TABLE\s+(?P<table>{IDENTIFIER})\s+"
    rf"ADD\s+CONSTRAINT\s+(?P<name>{IDENTIFIER})\s+"
    r"(?P<definition>.*?)(?=;|$)",
    re.IGNORECASE | re.DOTALL,
)
SCRIPT_DEPENDENCY_PATTERN = re.compile(
    r"(?:called\s+from|run)\s+(?:the\s+)?(?P<name>[A-Za-z0-9_.-]+\.sql)\b",
    re.IGNORECASE,
)


def _identifier(value: str) -> str:
    return value.strip('"')


def _unique(values: list[str]) -> list[str]:
    result = []
    seen = set()
    for value in values:
        normalized = value.strip()
        key = normalized.casefold()
        if normalized and key not in seen:
            result.append(normalized)
            seen.add(key)
    return result


def _strip_comments(sql: str) -> str:
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    sql = re.sub(r"(?im)^[ \t]*REM\b[^\r\n]*", "", sql)
    return re.sub(r"--[^\r\n]*", "", sql)


def _read_parenthesized(sql: str, opening_index: int) -> str | None:
    depth = 0
    quote = None
    index = opening_index

    while index < len(sql):
        char = sql[index]
        if quote is not None:
            if char == quote:
                if index + 1 < len(sql) and sql[index + 1] == quote:
                    index += 2
                    continue
                quote = None
        elif char in {"'", '"'}:
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return sql[opening_index + 1:index]
        index += 1

    return None


def _constraint_columns(definition: str, keyword: str) -> str | None:
    match = re.search(rf"\b{keyword}\s*\(", definition, re.IGNORECASE)
    if match is None:
        return None
    return _read_parenthesized(definition, match.end() - 1)


def _check_expression(definition: str) -> str | None:
    match = re.search(r"\bCHECK\s*\(", definition, re.IGNORECASE)
    if match is None:
        return None
    expression = _read_parenthesized(definition, match.end() - 1)
    if expression is None:
        return None
    return re.sub(r"\s+", " ", expression).strip()


def extract_sql_metadata(sql: str, artifact_name: str = "artifact.sql") -> SQLMetadata:
    source_dependencies = [
        match.group("name")
        for match in SCRIPT_DEPENDENCY_PATTERN.finditer(sql)
    ]
    source = _strip_comments(sql)

    tables = [
        _identifier(match.group("name"))
        for match in TABLE_PATTERN.finditer(source)
    ]
    views = [
        _identifier(match.group("name"))
        for match in VIEW_PATTERN.finditer(source)
    ]
    indexes = [
        _identifier(match.group("name"))
        for match in INDEX_PATTERN.finditer(source)
    ]

    primary_keys = []
    foreign_keys = []
    dependencies = []
    business_rules = []

    for match in CONSTRAINT_PATTERN.finditer(source):
        table_name = _identifier(match.group("table"))
        constraint_name = _identifier(match.group("name"))
        definition = match.group("definition")

        if re.search(r"\bPRIMARY\s+KEY\s*\(", definition, re.IGNORECASE):
            primary_keys.append(constraint_name)

        foreign_key = re.search(
            rf"\bFOREIGN\s+KEY\s*\(.*?\)\s*REFERENCES\s+(?P<table>{IDENTIFIER})",
            definition,
            re.IGNORECASE | re.DOTALL,
        )
        if foreign_key is not None:
            foreign_keys.append(constraint_name)
            referenced_table = _identifier(foreign_key.group("table"))
            dependencies.append(f"{table_name} -> {referenced_table}")

        check_expression = _check_expression(definition)
        if check_expression is not None:
            business_rules.append(
                f"{table_name}.{constraint_name}: CHECK ({check_expression})"
            )

        unique_columns = _constraint_columns(definition, "UNIQUE")
        if unique_columns is not None:
            normalized_columns = re.sub(r"\s+", " ", unique_columns).strip()
            business_rules.append(
                f"{table_name}.{constraint_name}: UNIQUE ({normalized_columns})"
            )

    dependencies.extend(
        f"{caller} -> {artifact_name}"
        for caller in source_dependencies
    )

    return SQLMetadata(
        tables=_unique(tables),
        views=_unique(views),
        indexes=_unique(indexes),
        primary_keys=_unique(primary_keys),
        foreign_keys=_unique(foreign_keys),
        business_rules=_unique(business_rules),
        dependencies=_unique(dependencies),
    )
