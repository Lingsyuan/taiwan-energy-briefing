# 台灣能源法規與新聞日報 Agent

在 Windows 本機每日收集能源相關法規動態與 RSS 新聞，交由本機 Ollama 產生繁體中文分析，輸出 PDF、上傳至公開 GitHub repository，再透過 LINE Official Account 廣播摘要與 PDF 連結。

## 目前來源

- 法規：法務部全國法規資料庫「最新訊息」頁，依能源關鍵字篩選。該資料庫說明法規整編資料每週更新，並非即時法規公告；原始主管機關公告仍是最終依據。
- 中央新聞與公告：經濟部能源署官方 RSS「焦點新聞」與「公布欄」、中央社財經與科技 RSS，依中英文能源關鍵字篩選；徵才公告會排除。
- 永續與國際能源新聞：Carbon Brief RSS、環境資訊中心新聞頁及 IEA 新聞頁。無可用 RSS 的兩個新聞頁會讀取官方文章清單，只納入有日期且符合最近 7 日範圍的項目。PDF 會保留來源名稱與原文連結；中央社僅使用 RSS 標題、前言與連結。
- 地方政策：已確認桃園市政府提供官方市政新聞 RSS，但目前本機收集器連線遇到網站防護重新導向／逾時，尚未啟用，避免每日報告靜默漏抓。Ember 目前未提供可用的近期 RSS 項目，因此也尚未加入。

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

- `NEWS_FEEDS`：設定能源署、中央社及 Carbon Brief RSS；多個網址以分號分隔。
- `NEWS_PAGES`：設定環境資訊中心與 IEA 官方新聞清單頁；多個網址以分號分隔。
- `LINE_CHANNEL_ACCESS_TOKEN`：LINE Developers Console 的 channel access token。LINE API 不接受 PDF 檔案訊息，因此報告會放在公開 GitHub repository。LINE 訊息包含 GitHub PDF 預覽連結，以及可下載的原始 PDF 連結；下載連結請在外部瀏覽器開啟。
- 新好友自動收到最近完成的報告需設定 `LINE_CHANNEL_SECRET`，並提供可由 LINE 連入的公開 HTTPS webhook。新好友事件會使用已儲存的 summary 與 PDF 連結回覆，不會再次呼叫 Ollama。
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

若當天報告已準備或已發送，排程時間以外要傳送時可執行：

```powershell
uv run python -m energy_briefing --resend-today
```

此命令重用已儲存的摘要；報告已發送時只重新廣播 LINE，不會重新上傳 PDF 或呼叫 Ollama。若只有已準備、尚未發送的報告，會使用快取摘要完成上傳與發送。未帶參數的手動執行在當日摘要已快取時也會使用相同行為；排程的 `--prepare` 與 `--send-prepared` 流程不變。

若要單獨測試 LINE 通道，只傳給一位好友（需提供該好友的 LINE userId）：

```powershell
uv run python -m energy_briefing --test-line-user Uxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

此命令只發送一則簡短測試訊息，不會群發、上傳 PDF 或執行 Ollama。實際測試前須確認 userId 正確，並且該好友已加入官方帳號。

成功後可執行 `scripts\register_task.ps1`，預設每天上午 7:00 先抓資料、分析並產生 PDF，上午 8:00 再上傳及發送完整摘要到 LINE（本機時間）。若 8:00 時報告仍在產生，發送工作會等待準備完成後再送出。任務需以互動登入使用者執行，Ollama 服務也必須可用。日誌寫入 `logs\agent.log`，已發布項目以 SQLite 記錄於 `data\seen.sqlite3`。

同一天若已產生報告、之後重跑又沒有新項目，流程會保留原報告並略過重複 LINE 發送；若當天有新項目，則更新同一份 PDF 並保留該日先前收錄的所有項目。新的一天即使沒有新項目，仍會產生清楚標示「本期無新增」的報告。

## 新好友收到最近一份日報

這個功能使用 LINE `follow` webhook 事件，將最近一份已成功發送的摘要、PDF 預覽連結及原始 PDF 下載連結，以單獨回覆傳給新好友；不會重新執行 Ollama。下載連結請在外部瀏覽器開啟。若尚無任何已完成報告，會回覆目前尚無日報的提示。

未認證 LINE Official Account 無法使用好友 ID 清單 API 做本機輪詢，因此需自行提供公開 HTTPS 網址連到這台電腦。請先準備自有網域、可公開連線的 IP、路由器／防火牆轉發及與網域相符的 TLS 憑證，再於 `.env` 設定：

- `LINE_CHANNEL_SECRET`：Messaging API channel secret；只存在本機 `.env`，不要提交或貼到聊天。
- `WEBHOOK_HOST`、`WEBHOOK_PORT`：Webhook listener 綁定位址與連接埠，預設 `0.0.0.0:8443`。
- `WEBHOOK_TLS_CERT_PATH`、`WEBHOOK_TLS_KEY_PATH`：TLS 憑證與私鑰檔案路徑。

先在本機前景測試 listener：

```powershell
uv run python -m energy_briefing.webhook
```

公開 HTTPS URL 的路徑固定為 `/line/webhook`。完成網路與 TLS 設定後，將該 HTTPS URL 設定到 LINE Developers Console 的 Webhook URL、啟用 Use webhook 並執行 Verify。Listener 會驗證 LINE 簽章，只處理好友 follow 事件；Webhook server 必須持續運行，電腦關機或網路中斷時，新好友事件無法即時回覆。

完成公開 HTTPS URL 與 LINE Console 驗證後，執行 `scripts\register_webhook_task.ps1`，讓 listener 在登入 Windows 時自動啟動。之後 `scripts\start_workflow.cmd` 也會啟用已註冊的 webhook task。若尚未準備好憑證與網路轉發，先不要註冊或啟用此 task。

## LINE 計費與限制

本工具使用 LINE Messaging API 的 broadcast endpoint，會傳給該官方帳號的好友。主動廣播依收件人數計入官方帳號月訊息額度；免費額度與超額收費依台灣帳號當下方案而異，請在 LINE Official Account Manager 確認。LINE Messaging API 沒有 PDF 附件訊息類型，所以使用公開 GitHub PDF 預覽及原始下載連結；下載請開啟外部瀏覽器。

## 注意事項

- 每日來源抓取、摘要與 PDF 產生都在本機執行；只有 PDF 會上傳至公開 GitHub repository，LINE 會收到公開連結。
- 法規來源頁面、新聞清單或 RSS 格式可能變更；報告納入最近 7 日的項目。每日分析不是法律意見，也不保證涵蓋所有能源公告。
- 本機第一次執行若未安裝 Python、Ollama 模型或尚未設定 LINE/GitHub 憑證，流程不會完整送出。