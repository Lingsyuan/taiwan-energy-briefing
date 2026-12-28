import json
from urllib.request import Request, urlopen


def broadcast_report(summary: str, pdf_url: str, channel_access_token: str) -> None:
    message = f"台灣能源法規與新聞日報\n\n{summary}\n\nPDF 報告：{pdf_url}"
    if len(message) > 4900:
        message = message[:4880] + "…\n\nPDF 報告：" + pdf_url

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