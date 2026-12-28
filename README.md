# 台灣能源法規與新聞日報 Agent

在 Windows 本機每日收集能源相關法規動態與 RSS 新聞，交由本機 Ollama 產生繁體中文分析，輸出 PDF、上傳至公開 GitHub repository，再透過 LINE Official Account 廣播摘要與 PDF 連結。

## 目前來源

- 法規：法務部全國法規資料庫「最新訊息」頁，依能源關鍵字篩選。該資料庫說明法規整編資料每週更新，並非即時法規公告；原始主管機關公告仍是最終依據。
- 新聞：MVP 預設使用中央社官方 RSS 的「產經證券」與「科技」分類，並依能源關鍵字篩選。中央社 RSS 規範限個人、非營利組織的非商業用途，且需標示「中央社」；PDF 來源清單會保留來源名稱與原文連結。若用途不符合該規範，請先取得授權或換用允許再利用的來源。
- 地方政策：法規動態包含資料庫列出的地方法規；地方政府新聞可再加入其官方 RSS。

## 先備條件

- Windows 電腦每日執行時需開機、登入並可連網。
- Python 3.10 或更新版本。
- 安裝 Ollama，啟動服務並下載繁體中文能力合適的模型，例如 `ollama pull qwen2.5:7b`。模型由本機執行，不需模型 API key；下載大小與推論速度依模型而異。
- LINE Official Account 已啟用 Messaging API，並取得 channel access token。
- 一個**公開** GitHub repository，以及具該 repository `Contents: Read and write` 權限的 fine-grained token。每日 PDF 會公開可讀，任何取得連結的人都能開啟。

## 安裝與設定

在專案根目錄執行：

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
Copy-Item .env.example .env
```

編輯 `.env`：

- `NEWS_FEEDS`：預設已放入中央社產經與科技 RSS；多個網址以分號分隔。中央社官方 RSS 使用規範見[RSS服務頁](https://www.cna.com.tw/about/rss.aspx)。
- `LINE_CHANNEL_ACCESS_TOKEN`：LINE Developers Console 的 channel access token。LINE API 不接受 PDF 檔案訊息，因此報告會放在公開 GitHub repository，LINE 收到摘要與下載連結。
- `GITHUB_TOKEN`、`GITHUB_REPOSITORY`：公開 repository 的上傳憑證及 `owner/repository`。
- `OLLAMA_MODEL`：改成已下載的本機模型名稱。

第一次先測試本機收集與產檔，不會上傳或發送：

```powershell
.\.venv\Scripts\python.exe -m energy_briefing --dry-run
```

確認後執行一次正式流程：

```powershell
.\.venv\Scripts\python.exe -m energy_briefing
```

成功後可執行 `scripts\register_task.ps1`，預設每天上午 7:30（本機時間）執行。任務需以互動登入使用者執行，Ollama 服務也必須可用。日誌寫入 `logs\agent.log`，已發布項目以 SQLite 記錄於 `data\seen.sqlite3`。

## LINE 計費與限制

本工具使用 LINE Messaging API 的 broadcast endpoint，會傳給該官方帳號的好友。主動廣播依收件人數計入官方帳號月訊息額度；免費額度與超額收費依台灣帳號當下方案而異，請在 LINE Official Account Manager 確認。LINE Messaging API 沒有 PDF 附件訊息類型，所以使用下載連結。

## 注意事項

- 每日來源抓取、摘要與 PDF 產生都在本機執行；只有 PDF 會上傳至公開 GitHub repository，LINE 會收到公開連結。
- 法規來源頁面、RSS 格式或政策可能變更；每日分析不是法律意見，也不保證涵蓋所有能源公告。
- 本機第一次執行若未安裝 Python、Ollama 模型或尚未設定 LINE/GitHub 憑證，流程不會完整送出。