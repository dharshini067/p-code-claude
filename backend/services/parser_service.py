import json
import logging
import re
import zipfile
from pathlib import Path
from typing import Iterable
from xml.etree import ElementTree

from llama_index.core.schema import Document

logger = logging.getLogger(__name__)

TEXT_EXTENSIONS = {
    ".cbl",
    ".cob",
    ".cpy",
    ".json",
    ".log",
    ".pc",
    ".pcode",
    ".sql",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}


class UnsupportedArtifactFormatError(ValueError):
    pass


def _read_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        xml_content = archive.read("word/document.xml")
    root = ElementTree.fromstring(xml_content)
    paragraphs = []
    for paragraph in root.iter():
        if paragraph.tag.endswith("}p"):
            text = "".join(
                node.text or ""
                for node in paragraph.iter()
                if node.tag.endswith("}t")
            )
            if text.strip():
                paragraphs.append(text)
    return "\n".join(paragraphs)


def _read_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as error:
        raise RuntimeError(
            "PDF extraction requires pypdf. Install backend requirements."
        ) from error

    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _read_artifact(path: Path) -> str:
    suffix = path.suffix.casefold()
    if suffix == ".docx":
        return _read_docx(path)
    if suffix == ".pdf":
        return _read_pdf(path)
    if suffix in TEXT_EXTENSIONS:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    if not suffix:
        content = path.read_bytes()
        if b"\x00" in content:
            raise UnsupportedArtifactFormatError(
                "Extensionless artifacts must be UTF-8 plain text."
            )
        try:
            return content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise UnsupportedArtifactFormatError(
                "Extensionless artifacts must be UTF-8 plain text."
            ) from error
    raise UnsupportedArtifactFormatError(
        f"Unsupported artifact format: {suffix}"
    )


def load_documents(
    input_dir: str,
    file_names: Iterable[str] | None = None,
) -> list[Document]:
    directory = Path(input_dir)
    if file_names is None:
        paths = sorted(path for path in directory.iterdir() if path.is_file())
    else:
        paths = [directory / Path(name).name for name in file_names]

    documents = []
    for path in paths:
        if not path.is_file():
            logger.warning("Skipping missing artifact: %s", path)
            continue
        text = _read_artifact(path)
        if text.strip():
            documents.append(
                Document(
                    text=text,
                    metadata={
                        "file_name": path.name,
                        "artifact_name": path.name,
                        "file_path": str(path),
                    },
                )
            )
    return documents
