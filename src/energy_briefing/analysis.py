import json
from urllib.request import Request, urlopen

from energy_briefing.models import SourceItem


def summarize(items: list[SourceItem], ollama_url: str, model: str) -> str:
    if not items:
        return "最近 7 日內沒有新增符合能源關鍵字的法規或中央能源動態。"

    source_lines = []
    for index, item in enumerate(items, start=1):
        details = f"\n摘要片段：{item.description[:220]}" if item.description else ""
        source_lines.append(
            f"[{index}] 類別：{item.category}\n日期：{item.published_at or '未提供'}"
            f"\n來源：{item.source}\n標題：{item.title}{details}"
        )

    prompt = """你是台灣能源政策與法規研究助理。請用繁體中文整理下列官方來源。
只依據資料，不得補造事實或因果；法規草案、預告、已發布規定要區分。不確定就明說。結論以 [編號] 標註依據，新聞請改寫。
輸出格式：
一、本期重點（最多 3 點，每點交代重要事實）
二、法規與政策（列出每筆相關公告的日期、名稱與明示階段）
三、能源動態（分開整理來源事實與觀察）
四、後續追蹤（最多 3 點）
用完整句子寫成可直接傳送的繁體中文摘要，保留重要項目，不要在句中截斷；法規狀態以主管機關原文為準。

來源資料：
""" + "\n\n".join(source_lines)

    payload = json.dumps(
        {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"num_ctx": 4096, "num_predict": 900},
        },
        ensure_ascii=False,
    ).encode("utf-8")
    request = Request(
        f"{ollama_url}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=None) as response:
            result = json.loads(response.read().decode("utf-8"))
    except OSError as error:
        raise RuntimeError(
            f"Cannot reach Ollama at {ollama_url}; start Ollama and verify the model '{model}'."
        ) from error

    answer = result.get("response", "").strip()
    if not answer:
        raise RuntimeError("Ollama returned an empty summary.")
    return answer