# YouTube 影片：地層邊界自動追蹤（AutoTrace Stratigraphic Boundary）

本資料夾有兩組影片，都附字幕檔（.srt）、縮圖與 YouTube 標題說明文字：

| 影片 | 版本 | 內容 | YouTube |
|---|---|---|---|
| [實作教學：範例 c22](#實作教學範例-c22外掛-15) | 1.5 | 以範例 c22 逐步實作：檢核點位 → 預判線 → 地質圖 → 3D 模型與剖面 | [中文](https://youtu.be/Pe6jOgQQ1Mo) · [English](https://youtu.be/n-wolRDxy5o) |
| [功能介紹與操作說明](#功能介紹與操作說明外掛-14) | 1.4 | 功能特色、安裝，以範例 case 示範四項工具 | [中文](https://youtu.be/5PLR4HU3O1w) · [English](https://youtu.be/risDZpzG0dE) |

---

## 實作教學：範例 c22（外掛 1.5）

以外掛內附的範例 c22（不整合之下的褶皺與斷層，河谷有沖積層）逐步示範 1.5 版的完整流程。

### 檔案清單

| 用途 | 中文版 | 英文版 |
|---|---|---|
| 影片（1920×1080、30fps、H.264／AAC） | `AutoTraceStratBoundary_c22_tutorial_zh-TW.mp4`（10:29，29 MB） | `AutoTraceStratBoundary_c22_tutorial_en.mp4`（10:00，29 MB） |
| 音軌 | 台灣女聲 曉臻（`zh-TW-HsiaoChenNeural`） | 英文女聲 Ava（`en-US-AvaNeural`） |
| 字幕檔（.srt） | `AutoTraceStratBoundary_c22_tutorial_zh-TW.srt`（173 段） | `AutoTraceStratBoundary_c22_tutorial_en.srt`（126 段） |
| 縮圖（1280×720） | `AutoTraceStratBoundary_c22_tutorial_zh-TW_thumbnail.png` | `AutoTraceStratBoundary_c22_tutorial_en_thumbnail.png` |
| 標題、說明、章節 | `AutoTraceStratBoundary_c22_tutorial_zh-TW_youtube.txt` | `AutoTraceStratBoundary_c22_tutorial_en_youtube.txt` |

### 影片結構（中文版時間）

| 時間 | 段落 |
|---|---|
| 0:00 | 開場 |
| 0:18 | 本集流程（步驟 0–4） |
| 0:42 | 下載範例 c22（外掛選單、選擇範例專案） |
| 1:00 | 範例 c22：不整合下的褶皺與斷層（原始地質圖） |
| 1:29 | 專案中的圖層 |
| 1:57 | 地層界線點的欄位（接觸類型 C／U／I） |
| 2:26 | 步驟 0：示範用，故意改錯四個點 |
| 2:51 | 步驟 0：檢核地層界線點（對話框） |
| 3:18 | 檢核成果：四個問題全部找出（地圖＋清單） |
| 3:48 | 確認後套用檢核建議（apply = 1／2） |
| 4:16 | 預判原理：構造等高線法 |
| 4:37 | 步驟 1：繪製地層邊界預判線（對話框：接觸類型、自動擬合、褶皺軸） |
| 5:09 | 自動追蹤：由點往兩側延伸（動畫） |
| 5:29 | 步驟 1 成果：26 條預判線 |
| 5:56 | 步驟 2：對照編修（預判線疊在原始地質圖上） |
| 6:24 | 步驟 3：產生地質圖（對話框） |
| 6:49 | 步驟 3 成果：新地質圖與原始地質圖 |
| 7:09 | qa 欄位：每個地質區的判定依據 |
| 7:33 | 步驟 4：產生 3D 地質模型與地質剖面（對話框） |
| 8:03 | 3D 地質模型（3D 檢視器） |
| 8:31 | 沿剖面線切開模型 |
| 8:48 | 地質剖面 A–A′（列印版面） |
| 9:20 | 輸出成果：同一資料夾 |
| 9:36 | 重點回顧 |
| 10:01 | 說明文件與語言 |
| 10:13 | 結尾 |

英文版段落相同，時間略有差異，請以 `AutoTraceStratBoundary_c22_tutorial_en_youtube.txt` 中的章節為準。

畫面皆由外掛 1.5.0 以「下載範例」解壓出的 c22 實際執行產生：
- 地圖由 QGIS 繪製；對話框、選單為中、英文介面實際擷取。
- 3D 檢視器畫面為實際輸出的 HTML 檢視器截圖；剖面為實際輸出的剖面專案列印版面。
- 為了示範檢核功能，擷取程式把四個界線點改錯：
  - 31 號上下層對調；
  - 37 號 M3 打成 M33；
  - 20 號 C 標成 U；
  - 33 號傾向 107 改成 287。

  旁白與畫面都明說是刻意改錯。檢核工具找出這四點，套用建議後再檢核為 0 個問題；之後的步驟都使用修正後的點位。
- 實際數據：
  - 預判線 26 條；
  - 地質圖 7 個地層、0 個未閉合端點，其中 M2 的 qa 為 conflict，影片中有說明；
  - 模型與地質圖的地表一致率 96.8%。
- 範例 c22 只有一條剖面線 A–A′。

### 品質檢查紀錄

- 已檢視全部投影片、動畫畫面與縮圖。
- 兩支影片的視訊與音訊軌正常；旁白平均音量約 −23～−24 dB，峰值約 −6 dB。
- 字幕時間依每句語音的實際長度計算。
- 尚未實際播放聆聽，上傳前請自行確認讀音。

---

## 功能介紹與操作說明（外掛 1.4）

中文版與英文版的「功能介紹與操作說明」影片。

### 檔案清單

| 用途 | 中文版 | 英文版 |
|---|---|---|
| 影片（1920×1080、30fps、H.264／AAC） | `AutoTraceStratBoundary_zh-TW.mp4`（6:34，19 MB） | `AutoTraceStratBoundary_en.mp4`（6:18，18 MB） |
| 音軌 | 台灣女聲 曉臻（`zh-TW-HsiaoChenNeural`） | 英文女聲 Ava（`en-US-AvaNeural`） |
| 字幕檔（.srt） | `AutoTraceStratBoundary_zh-TW.srt`（109 段，繁體中文） | `AutoTraceStratBoundary_en.srt`（80 段） |
| 縮圖（1280×720） | `AutoTraceStratBoundary_zh-TW_thumbnail.png` | `AutoTraceStratBoundary_en_thumbnail.png` |
| 標題、說明、章節 | `AutoTraceStratBoundary_zh-TW_youtube.txt` | `AutoTraceStratBoundary_en_youtube.txt` |

### 影片結構（中文版時間）

| 時間 | 段落 |
|---|---|
| **1. 功能特色** | |
| 0:00 | 開場 |
| 0:15 | 功能特色：地層邊界自動追蹤預判 |
| 0:41 | 四項工具，一路完成 |
| 1:16 | 預判原理：構造等高線法 |
| 1:40 | 自動追蹤：由點往兩側延伸（動畫） |
| **2. 安裝** | |
| 2:06 | 安裝 |
| **3. 下載範例** | |
| 2:26 | 下載範例資料（case：case.qgz、data.gpkg、DEM） |
| **4. 逐步操作** | |
| 2:52 | 步驟 1：繪製地層邊界預判線（對話框） |
| 3:11 | 步驟 1 成果：預判線 |
| 3:28 | 步驟 2：編修預判線（編修前後） |
| 3:54 | 步驟 3：產生地質圖（對話框） |
| 4:10 | 步驟 3 成果：新的地質圖與檢核 |
| 4:32 | 步驟 4：產生 3D 地質模型與地質剖面（對話框） |
| 4:58 | 3D 地質模型（3D 檢視器，地形面貼上 QGIS 地圖） |
| 5:22 | 剖面切割 |
| 5:39 | 輸出成果：同一資料夾、各剖面專案與列印版面 |
| 6:07 | 說明文件與語言 |
| 6:19 | 結尾 |

英文版段落相同，時間略有差異，請以 `AutoTraceStratBoundary_en_youtube.txt` 中的章節為準。

畫面皆由外掛 1.4.1 以範例 `case` 實際執行產生：地圖由 QGIS 繪製；對話框、選單為中、英文介面實際擷取；
3D 檢視器畫面為實際輸出的 HTML 檢視器截圖；剖面為實際輸出的剖面專案列印版面。影片為投影片加旁白的形式。

### 品質檢查紀錄

- 已檢視投影片與縮圖；兩支影片視訊、音訊軌正常；旁白平均音量約 −23～−25 dB，峰值約 −6 dB。
- 字幕時間依每句語音的實際長度計算，與旁白同步。
- 尚未實際播放聆聽，上傳前請自行確認。

---

## 上傳到 YouTube（兩組影片相同）

1. 上傳 mp4，標題與說明欄位複製對應 `_youtube.txt` 的內容（含章節時間軸、外掛庫與 GitHub 連結、hashtag）。
2. 「字幕」→ 上傳對應的 `.srt`，語言選「中文（台灣）」或「英文」。字幕為獨立軌，未燒進畫面。
3. 「縮圖」→ 上傳對應的 png。

上傳前請完整看一遍。如有讀音不自然之處，修改 `dev/video/script.py` 中該句的語音文字後重新產生即可。

## 旁白語音授權

語音以 edge-tts 透過微軟 Edge「大聲朗讀」線上服務合成。若影片要開啟營利，正式授權管道為 Azure 語音服務（同一個曉臻聲音）。

## 重新產生

製作程式在 `dev/video/`：

| 檔案 | 用途 | 執行環境 |
|---|---|---|
| `capture.py` | 1.4 影片：以範例 case 執行四項工具，擷取地圖、對話框、選單、說明、3D 檢視器與剖面版面 | QGIS Python（需 Chrome 擷取檢視器畫面） |
| `capture_c22.py` | c22 教學：解壓範例、改錯四點、檢核與套用建議、追蹤、地質圖、3D 模型，擷取全部畫面 | QGIS Python（需 Chrome） |
| `script.py` | 1.4 影片的中、英文旁白腳本與投影片文字 | — |
| `script_c22.py` | c22 教學的旁白腳本、投影片文字、縮圖文字與 YouTube 說明 | — |
| `youtube_text.py` | 1.4 影片的 YouTube 標題與說明 | — |
| `build.py` | 語音合成、字幕、投影片、動畫、影片、縮圖、YouTube 說明（含章節） | Python 3.9+（`pip install edge-tts imageio-ffmpeg pillow`） |

```bat
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\video\capture.py zh_TW
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\video\capture.py en
python dev\video\build.py zh_TW en

rem c22 實作教學
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\video\capture_c22.py zh_TW
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\video\capture_c22.py en
python dev\video\build.py --script script_c22 zh_TW en

rem 只重做縮圖（縮圖上方為套件名稱與版本，版本取自 metadata.txt）
python dev\video\build.py --script script_c22 --thumbs zh_TW en
```

中間檔案在 `video/build/`（c22 教學在 `video/build/c22/`）（已列入 `.gitignore`）；mp4 檔案較大，建議不要放進 GitHub 儲存庫。
