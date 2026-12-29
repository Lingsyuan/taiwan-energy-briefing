import json
from urllib.request import Request, urlopen


def format_report_message(summary: str, pdf_url: str) -> str:
    message = f"台灣能源法規與新聞日報\n\n{summary}\n\nPDF 報告：{pdf_url}"
    if len(message) > 5000:
        raise RuntimeError(
            "The complete briefing exceeds LINE's 5000-character text limit."
        )
    return message


def broadcast_report(summary: str, pdf_url: str, channel_access_token: str) -> None:
    message = format_report_message(summary, pdf_url)

    payload = json.dumps(
        {"messages": [{"type": "text", "text": message}]}, ensure_ascii=False
    ).encode("utf-8")
    request = Request(
        "https://api.line.me/v2/bot/message/broadcast",
        data=payload,
        headers={
            "Authorization": f"Bearer {channel_access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(request, timeout=30):
        pass