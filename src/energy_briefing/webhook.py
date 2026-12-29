import base64
import hashlib
import hmac
import json
import logging
import ssl
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from energy_briefing.config import Settings
from energy_briefing.line import reply_message, reply_report
from energy_briefing.publisher import pdf_preview_url, pdf_raw_url
from energy_briefing.state import ItemState

WEBHOOK_PATH = "/line/webhook"
MAX_WEBHOOK_BODY_BYTES = 1_000_000
NO_REPORT_MESSAGE = "目前尚無已完成的能源日報，請稍後再查看官方帳號的最新訊息。"


def verify_signature(body: bytes, signature: str, channel_secret: str) -> bool:
    digest = hmac.new(
        channel_secret.encode("utf-8"), body, hashlib.sha256
    ).digest()
    expected = base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected, signature)


def process_events(events: list[dict[str, Any]], settings: Settings, state: ItemState) -> None:
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("Webhook events must be JSON objects.")
        if event.get("type") != "follow":
            continue

        event_id = event.get("webhookEventId")
        if isinstance(event_id, str) and state.has_processed_webhook_event(event_id):
            continue
        reply_token = event.get("replyToken")
        if not isinstance(reply_token, str) or not reply_token:
            raise ValueError("Follow event is missing its reply token.")

        report = state.latest_prepared_report()
        if report is None:
            reply_message(
                reply_token,
                NO_REPORT_MESSAGE,
                settings.line_channel_access_token,
            )
        else:
            preview_url = pdf_preview_url(
                settings.github_repository,
                settings.github_branch,
                settings.github_reports_path,
                report.report_date,
            )
            raw_url = pdf_raw_url(
                settings.github_repository,
                settings.github_branch,
                settings.github_reports_path,
                report.report_date,
            )
            reply_report(
                reply_token,
                report.summary,
                preview_url,
                raw_url,
                settings.line_channel_access_token,
            )

        if isinstance(event_id, str) and event_id:
            state.mark_webhook_event_processed(
                event_id, datetime.now(timezone.utc).isoformat()
            )


def create_request_handler(settings: Settings) -> type[BaseHTTPRequestHandler]:
    class LineWebhookRequestHandler(BaseHTTPRequestHandler):
        def _respond(self, status: int) -> None:
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_POST(self) -> None:
            if self.path != WEBHOOK_PATH:
                self._respond(404)
                return

            try:
                content_length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                self._respond(400)
                return
            if not 0 <= content_length <= MAX_WEBHOOK_BODY_BYTES:
                self._respond(413)
                return

            body = self.rfile.read(content_length)
            if len(body) != content_length:
                self._respond(400)
                return

            signature = self.headers.get("X-Line-Signature", "")
            if not verify_signature(body, signature, settings.line_channel_secret):
                self._respond(401)
                return

            try:
                payload = json.loads(body)
                if not isinstance(payload, dict) or not isinstance(payload.get("events"), list):
                    raise ValueError("Webhook payload must contain an events array.")
                state = ItemState(settings.database_path)
                try:
                    process_events(payload["events"], settings, state)
                finally:
                    state.close()
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
                logging.exception("Rejected malformed LINE webhook payload")
                self._respond(400)
                return
            except Exception:
                logging.exception("Failed to process LINE webhook request")
                self._respond(500)
                return

            self._respond(200)

    return LineWebhookRequestHandler


def serve(settings: Settings) -> None:
    settings.validate_webhook()
    (settings.root / "logs").mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(settings.root / "logs" / "agent.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    certificate = settings.webhook_tls_cert_path
    private_key = settings.webhook_tls_key_path
    if certificate is None or private_key is None:
        raise RuntimeError("Webhook TLS certificate and key paths are required.")
    context.load_cert_chain(certfile=str(certificate), keyfile=str(private_key))
    server = ThreadingHTTPServer(
        (settings.webhook_host, settings.webhook_port),
        create_request_handler(settings),
    )
    try:
        server.socket = context.wrap_socket(server.socket, server_side=True)
        logging.info(
            "LINE webhook listening on https://%s:%d%s",
            settings.webhook_host,
            settings.webhook_port,
            WEBHOOK_PATH,
        )
        server.serve_forever()
    finally:
        server.server_close()


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    load_dotenv(root / ".env")
    serve(Settings.from_env(root))


if __name__ == "__main__":
    main()
