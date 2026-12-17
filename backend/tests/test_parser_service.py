import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app
from services.parser_service import (
    UnsupportedArtifactFormatError,
    load_documents,
)


class ParserServiceTests(unittest.TestCase):
    def test_loads_extensionless_utf8_text_artifact(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "JOB_DATA"
            path.write_text("If %Mode = 'A' Then\n   Save();\nEnd-If;", encoding="utf-8")

            documents = load_documents(temporary_directory)

        self.assertEqual(len(documents), 1)
        self.assertIn("Save();", documents[0].text)
        self.assertEqual(documents[0].metadata["file_name"], "JOB_DATA")

    def test_rejects_binary_extensionless_artifact(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "binary"
            path.write_bytes(b"\x00\x01")

            with self.assertRaises(UnsupportedArtifactFormatError):
                load_documents(temporary_directory)

    def test_upload_returns_bad_request_and_rolls_back_unsupported_artifact(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            artifact_directory = root / "artifacts"
            artifact_directory.mkdir()
            registry_path = root / "metadata" / "artifacts.json"
            registry_path.parent.mkdir()

            with (
                patch("api.upload.ARTIFACT_DIR", artifact_directory),
                patch("api.upload.REGISTRY_PATH", registry_path),
                patch(
                    "api.upload.build_index",
                    side_effect=UnsupportedArtifactFormatError(
                        "Extensionless artifacts must be UTF-8 plain text."
                    ),
                ),
            ):
                response = TestClient(app).post(
                    "/upload",
                    files=[
                        (
                            "files",
                            ("binary", b"\x00\x01", "application/octet-stream"),
                        )
                    ],
                )

            self.assertEqual(response.status_code, 400)
            self.assertFalse(registry_path.exists())
            self.assertEqual(list(artifact_directory.iterdir()), [])

    def test_upload_allows_names_with_stale_registry_entries(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            artifact_directory = root / "artifacts"
            artifact_directory.mkdir()
            registry_path = root / "metadata" / "artifacts.json"
            registry_path.parent.mkdir()
            registry_path.write_text(
                json.dumps(
                    [
                        {
                            "artifact_name": "SRCCAADD.cbl",
                            "artifact_type": "application/octet-stream",
                        }
                    ]
                ),
                encoding="utf-8",
            )

            with (
                patch("api.upload.ARTIFACT_DIR", artifact_directory),
                patch("api.upload.REGISTRY_PATH", registry_path),
                patch("api.upload.build_index", return_value=2),
            ):
                client = TestClient(app)
                response = client.post(
                    "/upload",
                    files=[
                        (
                            "files",
                            ("SRCCAADD.cbl", b"DISPLAY 'hello'.", "text/plain"),
                        )
                    ],
                )
                artifacts_response = client.get("/artifacts")

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["uploaded"], ["SRCCAADD.cbl"])
            self.assertEqual(
                [item["artifact_name"] for item in artifacts_response.json()["artifacts"]],
                ["SRCCAADD.cbl"],
            )
            stored_registry = json.loads(registry_path.read_text(encoding="utf-8"))
            self.assertEqual(
                [entry["artifact_name"] for entry in stored_registry],
                ["SRCCAADD.cbl"],
            )


if __name__ == "__main__":
    unittest.main()
