import unittest

from fastapi.testclient import TestClient

from main import app


class AppStartupTests(unittest.TestCase):
    def test_root_endpoint_is_available(self):
        response = TestClient(app).get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"message": "PeopleSoft RAG Running"})


if __name__ == "__main__":
    unittest.main()
