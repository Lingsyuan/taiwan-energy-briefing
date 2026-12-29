import base64
import hashlib
import hmac
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from energy_briefing.config import Settings
from energy_briefing.models import SourceItem
from energy_briefing.state import ItemState, PreparedReport
from energy_briefing.webhook import (
    WEBHOOK_PATH,
    create_request_handler,
    process_events,
    verify_signature,
)


class WebhookTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.settings = Settings(
            root=self.root,
            news_feeds=(),
            ollama_url="http://127.0.0.1:11434",
            ollama_model="qwen2.5:7b",
            line_channel_access_token="line-token",
            line_channel_secret="line-secret",
            github_token="github-token",
            github_repository="owner/repository",
            github_branch="main",
            github_reports_path="reports",
            webhook_host="127.0.0.1",
            webhook_port=8443,
            webhook_tls_cert_path=None,
            webhook_tls_key_path=None,
            database_path=self.root / "state.sqlite3",
            reports_path=self.root / "reports",
        )
        self.state = ItemState(self.settings.database_path)

    def tearDown(self) -> None:
        self.state.close()
        self.directory.cleanup()

    def test_signature_matches_line_hmac_sha256(self) -> None:
        body = b'{"events":[]}'
        digest = hmac.new(b"line-secret", body, hashlib.sha256).digest()
        signature = base64.b64encode(digest).decode("ascii")

        self.assertTrue(verify_signature(body, signature, "line-secret"))
        self.assertFalse(verify_signature(body + b" ", signature, "line-secret"))

    def test_follow_event_replies_with_latest_cached_report(self) -> None:
        item = SourceItem(
            title="能源署公告",
            url="https://example.tw/notice",
            source="能源署",
            category="政策公告",
        )
        report = PreparedReport(
            report_date="2026-12-29",
            summary="完整摘要",
            current_items=[item],
            report_items=[item],
        )
        self.state.begin_preparation(report.report_date)
        self.state.save_prepared_report(report)
        self.state.mark_preparation_sent(report.report_date)

        event = {
            "type": "follow",
            "webhookEventId": "event-1",
            "replyToken": "reply-token",
        }
        with patch("energy_briefing.webhook.reply_report") as send_report:
            process_events([event], self.settings, self.state)

        send_report.assert_called_once_with(
            "reply-token",
            "完整摘要",
            "https://github.com/owner/repository/blob/main/reports/2026-12-29.pdf",
            "https://raw.githubusercontent.com/owner/repository/main/"
            "reports/2026-12-29.pdf",
            "line-token",
        )

    def test_redelivered_follow_event_is_not_replied_to_twice(self) -> None:
        event = {
            "type": "follow",
            "webhookEventId": "event-2",
            "replyToken": "reply-token",
        }
        self.state.mark_webhook_event_processed("event-2", "2026-12-29T00:00:00+00:00")

        with patch("energy_briefing.webhook.reply_message") as send_message:
            with patch("energy_briefing.webhook.reply_report") as send_report:
                process_events([event], self.settings, self.state)

        send_message.assert_not_called()
        send_report.assert_not_called()

    def test_follow_event_without_cached_report_gets_a_clear_notice(self) -> None:
        event = {
            "type": "follow",
            "webhookEventId": "event-3",
            "replyToken": "reply-token",
        }
        with patch("energy_briefing.webhook.reply_message") as send_message:
            process_events([event], self.settings, self.state)

        send_message.assert_called_once()
        self.assertIn("尚無已完成", send_message.call_args.args[1])

    def test_webhook_http_handler_accepts_signed_line_verification_request(self) -> None:
        body = json.dumps({"events": []}).encode("utf-8")
        digest = hmac.new(b"line-secret", body, hashlib.sha256).digest()
        signature = base64.b64encode(digest).decode("ascii")
        server = ThreadingHTTPServer(
            ("127.0.0.1", 0), create_request_handler(self.settings)
        )
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            request = Request(
                f"http://127.0.0.1:{server.server_port}{WEBHOOK_PATH}",
                data=body,
                headers={"X-Line-Signature": signature},
                method="POST",
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_webhook_http_handler_rejects_invalid_signature(self) -> None:
        body = b'{"events":[]}'
        server = ThreadingHTTPServer(
            ("127.0.0.1", 0), create_request_handler(self.settings)
        )
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            request = Request(
                f"http://127.0.0.1:{server.server_port}{WEBHOOK_PATH}",
                data=body,
                headers={"X-Line-Signature": "invalid"},
                method="POST",
            )
            with self.assertRaises(HTTPError) as error:
                urlopen(request, timeout=5)
            self.assertEqual(error.exception.code, 401)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
