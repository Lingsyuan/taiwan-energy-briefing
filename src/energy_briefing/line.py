import json
from urllib.request import Request, urlopen


def format_report_message(summary: str, preview_url: str, raw_url: str) -> str:
    message = (
        f"台灣能源法規與新聞日報\n\n{summary}\n\n"
        f"PDF 預覽：{preview_url}\n"
        f"原始 PDF 下載（請在外部瀏覽器開啟）：{raw_url}"
    )
    if len(message) > 5000:
        raise RuntimeError(
            "The complete briefing exceeds LINE's 5000-character text limit."
        )
    return message


def reply_message(reply_token: str, text: str, channel_access_token: str) -> None:
    payload = json.dumps(
        {
            "replyToken": reply_token,
            "messages": [{"type": "text", "text": text}],
        },
        ensure_ascii=False,
    ).encode("utf-8")
    request = Request(
        "https://api.line.me/v2/bot/message/reply",
        data=payload,
        headers={
            "Authorization": f"Bearer {channel_access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(request, timeout=30):
        pass


def push_message(user_id: str, text: str, channel_access_token: str) -> None:
    if not user_id:
        raise ValueError("A LINE user ID is required for a targeted push message.")

    payload = json.dumps(
        {
            "to": user_id,
            "messages": [{"type": "text", "text": text}],
        },
        ensure_ascii=False,
    ).encode("utf-8")
    request = Request(
        "https://api.line.me/v2/bot/message/push",
        data=payload,
        headers={
            "Authorization": f"Bearer {channel_access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(request, timeout=30):
        pass


def reply_report(
    reply_token: str,
    summary: str,
    preview_url: str,
    raw_url: str,
    channel_access_token: str,
) -> None:
    reply_message(
        reply_token,
        format_report_message(summary, preview_url, raw_url),
        channel_access_token,
    )


def broadcast_report(
    summary: str, preview_url: str, raw_url: str, channel_access_token: str
) -> None:
    message = format_report_message(summary, preview_url, raw_url)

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