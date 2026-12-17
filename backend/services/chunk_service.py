import csv
import io
import re
from pathlib import Path
from typing import Iterable

from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import Document, TextNode


def get_chunker(chunk_size: int = 512, chunk_overlap: int = 80) -> SentenceSplitter:
    return SentenceSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )


def _split_large_block(text: str, max_chars: int = 900, overlap_lines: int = 4) -> list[str]:
    if len(text) <= max_chars:
        return [text]

    lines = text.splitlines()
    chunks: list[str] = []
    buf: list[str] = []
    buf_len = 0

    for line in lines:
        line_len = len(line) + 1
        if buf and (buf_len + line_len > max_chars):
            chunks.append("\n".join(buf).strip())
            buf = buf[-overlap_lines:] if overlap_lines > 0 else []
            buf_len = sum(len(x) + 1 for x in buf)
        buf.append(line)
        buf_len += line_len

    if buf:
        chunks.append("\n".join(buf).strip())

    return [c for c in chunks if c]


def _split_cobol_blocks(text: str) -> list[tuple[str, str]]:
    lines = text.splitlines()
    blocks: list[tuple[str, str]] = []
    current_header = "COBOL_SECTION"
    current_lines: list[str] = []

    section_pattern = re.compile(
        r"^\s{0,7}([A-Z0-9-]+)\s+(DIVISION|SECTION)\b",
        re.IGNORECASE,
    )
    paragraph_pattern = re.compile(
        r"^\s{7}([A-Z0-9][A-Z0-9-]{1,30})\.\s*$",
    )

    for line in lines:
        sec_match = section_pattern.match(line)
        para_match = paragraph_pattern.match(line)
        if sec_match or para_match:
            if current_lines:
                blocks.append((current_header, "\n".join(current_lines).strip()))
                current_lines = []
            if sec_match:
                current_header = f"{sec_match.group(1).upper()} {sec_match.group(2).upper()}"
            elif para_match:
                current_header = f"PARAGRAPH {para_match.group(1).upper()}"
        current_lines.append(line)

    if current_lines:
        blocks.append((current_header, "\n".join(current_lines).strip()))

    expanded: list[tuple[str, str]] = []
    for header, body in blocks:
        if not body:
            continue
        parts = _split_large_block(body, max_chars=900, overlap_lines=4)
        for idx, part in enumerate(parts, start=1):
            sub_header = f"{header} ({idx}/{len(parts)})" if len(parts) > 1 else header
            expanded.append((sub_header, part))
    return expanded


def _chunk_sql(text: str, file_name: str, max_chars: int = 900) -> list[TextNode]:
    statements = [stmt.strip() for stmt in re.split(r";\s*(?:\r?\n|$)", text) if stmt.strip()]
    if not statements:
        return []

    nodes: list[TextNode] = []
    for idx, stmt in enumerate(statements, start=1):
        table_match = re.search(
            r"\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:TEMP(?:ORARY)?\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([`\"\[]?[\w.$]+[`\"\]]?)",
            stmt,
            re.IGNORECASE,
        )
        if table_match:
            clean_table = table_match.group(1).strip('`"\'[]')
            section_label = f"TABLE {clean_table}"
        else:
            section_label = f"STATEMENT_{idx}"

        for part_idx, part in enumerate(
            _split_large_block(stmt, max_chars=max_chars, overlap_lines=2),
            start=1,
        ):
            label = f"{section_label} ({part_idx})" if part_idx > 1 else section_label
            nodes.append(
                TextNode(
                    text=f"File: {file_name}\nSection: {label}\n\n{part};",
                    metadata={
                        "file_name": file_name,
                        "artifact_name": file_name,
                        "section": label,
                    },
                )
            )
    return nodes

def _chunk_csv(text: str, file_name: str, rows_per_chunk: int = 20) -> list[TextNode]:
    reader = csv.reader(io.StringIO(text))
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        return []

    header = rows[0]
    header_line = ", ".join(col.strip() for col in header)
    data_rows = rows[1:] if len(rows) > 1 else []
    if not data_rows:
        return [
            TextNode(
                text=f"File: {file_name}\nColumns: {header_line}",
                metadata={
                    "file_name": file_name,
                    "artifact_name": file_name,
                    "section": "HEADER",
                },
            )
        ]

    nodes: list[TextNode] = []
    for start in range(0, len(data_rows), rows_per_chunk):
        batch = data_rows[start : start + rows_per_chunk]
        formatted_rows = []
        for idx, row in enumerate(batch, start=start + 1):
            pairs = [
                f"{col.strip()}={val.strip()}"
                for col, val in zip(header, row)
            ]
            formatted_rows.append(f"Row {idx}: " + " | ".join(pairs))

        chunk_text = (
            f"File: {file_name}\n"
            f"Columns: {header_line}\n\n"
            + "\n".join(formatted_rows)
        )
        nodes.append(
            TextNode(
                text=chunk_text,
                metadata={
                    "file_name": file_name,
                    "artifact_name": file_name,
                    "section": f"ROWS_{start + 1}_{start + len(batch)}",
                },
            )
        )
    return nodes


def build_nodes_from_documents(
    documents: Iterable[Document],
    *,
    chunk_size: int = 512,
    chunk_overlap: int = 80,
) -> list[TextNode]:
    splitter = get_chunker(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    all_nodes: list[TextNode] = []

    for doc in documents:
        meta = dict(doc.metadata or {})
        file_name = Path(
            str(meta.get("file_name") or meta.get("artifact_name") or "artifact")
        ).name
        suffix = Path(file_name).suffix.lower()
        text = doc.text or ""
        if not text.strip():
            continue

        if suffix == ".csv":
            all_nodes.extend(_chunk_csv(text, file_name))
            continue

        if suffix == ".sql":
            all_nodes.extend(_chunk_sql(text, file_name))
            continue

        if suffix in {".cbl", ".cob", ".cpy"}:
            blocks = _split_cobol_blocks(text)
            if blocks:
                for header, block_text in blocks:
                    prefixed_doc = Document(
                        text=f"File: {file_name}\nSection: {header}\n\n{block_text}",
                        metadata={
                            **meta,
                            "file_name": file_name,
                            "artifact_name": file_name,
                            "section": header,
                        },
                    )
                    sub_nodes = splitter.get_nodes_from_documents([prefixed_doc])
                    for n in sub_nodes:
                        all_nodes.append(
                            TextNode(
                                text=n.get_content(),
                                metadata={
                                    **meta,
                                    "file_name": file_name,
                                    "artifact_name": file_name,
                                    "section": header,
                                },
                            )
                        )
                continue

        enriched_doc = Document(
            text=f"File: {file_name}\n\n{text}",
            metadata={**meta, "file_name": file_name, "artifact_name": file_name},
        )
        sub_nodes = splitter.get_nodes_from_documents([enriched_doc])
        for n in sub_nodes:
            all_nodes.append(
                TextNode(
                    text=n.get_content(),
                    metadata={**meta, "file_name": file_name, "artifact_name": file_name},
                )
            )

    return all_nodes