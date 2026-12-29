# 台灣能源法規與新聞日報 Agent

在 Windows 本機每日收集能源相關法規動態與 RSS 新聞，交由本機 Ollama 產生繁體中文分析，輸出 PDF、上傳至公開 GitHub repository，再透過 LINE Official Account 廣播摘要與 PDF 連結。

## 目前來源

- 法規：法務部全國法規資料庫「最新訊息」頁，依能源關鍵字篩選。該資料庫說明法規整編資料每週更新，並非即時法規公告；原始主管機關公告仍是最終依據。
- 中央新聞與公告：MVP 使用經濟部能源署官方 RSS「焦點新聞」與「公布欄」，依能源關鍵字篩選；後者只列標題含能源關鍵字的公告。PDF 會保留來源名稱與原文連結。
- 地方政策：法規動態包含法務部資料庫列出的地方法規；各縣市政府官方公告尚未納入，後續可逐一驗證並加入 RSS。

## 先備條件

- Windows 電腦每日執行時需開機、登入並可連網。
- Python 3.10 或更新版本，以及 [uv](https://docs.astral.sh/uv/)。
- 安裝 Ollama，啟動服務並下載繁體中文能力合適的模型，例如 `ollama pull qwen2.5:7b`。模型由本機執行，不需模型 API key；下載大小與推論速度依模型而異。
- LINE Official Account 已啟用 Messaging API，並取得 channel access token。
- 一個**公開** GitHub repository，以及具該 repository `Contents: Read and write` 權限的 fine-grained token。每日 PDF 會公開可讀，任何取得連結的人都能開啟。

## 安裝與設定

在專案根目錄執行：

```powershell
uv sync --python 3.12
Copy-Item .env.example .env
```

雙擊 `scripts\start_workflow.cmd` 可一鍵啟動整套每日流程：確認 Ollama API 與 `qwen2.5:7b` 模型可用，並啟用報告準備與 LINE 發送兩個排程。此操作不會立即發送 LINE；排程會在設定時間執行。若只要啟動 Ollama，雙擊 `scripts\start_ollama.cmd`。

編輯 `.env`：

- `NEWS_FEEDS`：預設使用能源署焦點新聞與公布欄 RSS；多個網址以分號分隔。可在確認來源格式與使用規範後自行增減。
- `LINE_CHANNEL_ACCESS_TOKEN`：LINE Developers Console 的 channel access token。LINE API 不接受 PDF 檔案訊息，因此報告會放在公開 GitHub repository，LINE 收到摘要與 GitHub PDF 預覽頁連結。
- `GITHUB_TOKEN`、`GITHUB_REPOSITORY`：公開 repository 的上傳憑證及 `owner/repository`。
- `OLLAMA_MODEL`：改成已下載的本機模型名稱。

第一次先測試本機收集與產檔，不會上傳或發送：

```powershell
uv run python -m energy_briefing --dry-run
```

確認後執行一次正式流程：

```powershell
uv run python -m energy_briefing
```

成功後可執行 `scripts\register_task.ps1`，預設每天上午 7:00 先抓資料、分析並產生 PDF，上午 8:00 再上傳及發送完整摘要到 LINE（本機時間）。若 8:00 時報告仍在產生，發送工作會等待準備完成後再送出。任務需以互動登入使用者執行，Ollama 服務也必須可用。日誌寫入 `logs\agent.log`，已發布項目以 SQLite 記錄於 `data\seen.sqlite3`。

同一天若已產生報告、之後重跑又沒有新項目，流程會保留原報告並略過重複 LINE 發送；若當天有新項目，則更新同一份 PDF 並保留該日先前收錄的所有項目。新的一天即使沒有新項目，仍會產生清楚標示「本期無新增」的報告。

## LINE 計費與限制

本工具使用 LINE Messaging API 的 broadcast endpoint，會傳給該官方帳號的好友。主動廣播依收件人數計入官方帳號月訊息額度；免費額度與超額收費依台灣帳號當下方案而異，請在 LINE Official Account Manager 確認。LINE Messaging API 沒有 PDF 附件訊息類型，所以使用公開 GitHub PDF 預覽頁連結。

## 注意事項

- 每日來源抓取、摘要與 PDF 產生都在本機執行；只有 PDF 會上傳至公開 GitHub repository，LINE 會收到公開連結。
- 法規來源頁面、RSS 格式或政策可能變更；中央官方 RSS 可能非每日更新，報告納入最近 7 日的項目。每日分析不是法律意見，也不保證涵蓋所有能源公告。
- 本機第一次執行若未安裝 Python、Ollama 模型或尚未設定 LINE/GitHub 憑證，流程不會完整送出。