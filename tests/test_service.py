import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import service
from pipeline.validate import validate


class ServiceTests(unittest.TestCase):
    client = TestClient(service.app)

    def test_metadata(self):
        self.assertEqual(self.client.get("/health").json()["status"], "ok")
        self.assertIn("version", self.client.get("/version").json())

    @patch("service.ask_model")
    def test_invalid(self, model):
        for topic in ("", "  ", "x"*1001):
            self.assertEqual(self.client.post("/ask", json={"topic":topic}).status_code, 422)
        model.assert_not_called()

    @patch("service.search", return_value=[dict(source="учебный текст", chunk_index=3, text="Пример.")])
    @patch("service.ask_model", return_value="Сценарий")
    def test_answer(self, model, search):
        response = self.client.post("/ask", json={"topic":"Пример"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["answer"], "Сценарий")
        self.assertEqual(response.json()["chunks"], [3])
        self.assertTrue(response.headers["X-Request-ID"])

    def test_gate(self):
        self.assertTrue(validate([1]*7+[0], False)[1])
        self.assertFalse(validate([1]*5+[0,1,1], True)[1])

class ReleaseInputTests(unittest.TestCase):
    def test_input_shapes(self):
        for scores, survey in (([1]*7, False), ([1]*7+[0.5], False), ([1]*8, True)):
            with self.assertRaises(ValueError):
                validate(scores, survey)

    def test_ambiguous_and_missing_sources(self):
        with patch.object(service, "VERSION", "v6"), patch("service.ask_model") as model:
            response = ServiceTests.client.post("/ask", json={"topic":"Расскажи подробнее"})
            self.assertIn("?", response.json()["answer"])
            with patch("service.search_window", return_value=[]):
                response = ServiceTests.client.post("/ask", json={"topic":"опрос 2087 года"})
                self.assertIn("недостаточно", response.json()["answer"])
            model.assert_not_called()
