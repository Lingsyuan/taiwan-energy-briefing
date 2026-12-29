import json
import unittest
from unittest.mock import patch

from energy_briefing.analysis import summarize
from energy_briefing.models import SourceItem


class AnalysisTests(unittest.TestCase):
    def test_ollama_request_has_no_timeout(self) -> None:
        item = SourceItem(
            title="能源署公告",
            url="https://example.tw/notice",
            source="能源署",
            category="政策公告",
        )
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"response": "完整摘要"}
        ).encode("utf-8")

        with patch("energy_briefing.analysis.urlopen", return_value=response) as open_url:
            result = summarize([item], "http://127.0.0.1:11434", "test-model")

        self.assertEqual(result, "完整摘要")
        self.assertIsNone(open_url.call_args.kwargs["timeout"])


if __name__ == "__main__":
    unittest.main()
