# -*- coding: utf-8 -*-
"""Narration script and slide content for the YouTube videos (plugin 1.4).

Order: 1. features (automatic tracing first)  2. installation  3. sample download
       4. step-by-step operation of every tool on the sample.

Each narration line is either "text" (spoken and subtitled as is) or
("subtitle text", "text for the speech engine").
"""

VOICES = {"zh_TW": "zh-TW-HsiaoChenNeural", "en": "en-US-AvaNeural"}
RATES = {"zh_TW": "+0%", "en": "+0%"}

TITLE = {
    "zh_TW": ("地層邊界自動追蹤", "QGIS 外掛｜功能介紹與操作說明"),
    "en": ("AutoTrace Stratigraphic Boundary", "QGIS plugin · Features and step-by-step tutorial"),
}
FOOTER = {"zh_TW": "地層邊界自動追蹤 AutoTrace Stratigraphic Boundary", "en": "AutoTrace Stratigraphic Boundary · QGIS plugin"}
VERSION = "1.4.1"  # shown on the thumbnail
GITHUB = "github.com/yoshihuang/AutoTraceStratigraphicBoundary"
PLUGINS = "plugins.qgis.org"

SCENES = [
    # ------------------------------------------------------------------ title
    {
        "visual": {"type": "title"},
        "zh_TW": {"lines": [
            ("歡迎使用 QGIS 外掛「地層邊界自動追蹤」。", "歡迎使用 QGIS 外掛，地層邊界自動追蹤。"),
            "這支影片會先介紹功能特色，再說明安裝方式，最後以範例資料，逐步示範所有功能的操作。",
        ]},
        "en": {"lines": [
            "Welcome to AutoTrace Stratigraphic Boundary, a plugin for QGIS.",
            "This video first presents the features, then shows how to install the plugin, "
            "and finally walks through every tool, step by step, with the sample data.",
        ]},
    },
    # ------------------------------------------------------------------ 1. features
    {
        "visual": {"type": "image", "src": "map_trace.png"},
        "zh_TW": {
            "title": "功能特色：地層邊界自動追蹤預判",
            "bullets": ["由露頭位態＋DEM 自動預判地層邊界", "由點往兩側延伸、隨地形彎曲", "遇斷層即停止並接於斷層",
                        "同一邊界的點位自動相接"],
            "lines": [
                "這個外掛最大的特色，是地層邊界的自動追蹤預判。",
                ("只要有地層邊界露頭點的傾角與傾向，再加上數值地形模型，就能自動畫出地層邊界的預判線。",
                 "只要有地層邊界露頭點的傾角與傾向，再加上數值地形模型，就能自動畫出地層邊界的預判線。"),
                "預判線會由露頭點往兩側延伸，隨著地形彎曲，遇到斷層就停止，同一條邊界的點位也會自動相接。",
            ],
        },
        "en": {
            "title": "Key feature: automatic boundary tracing",
            "bullets": ["Predicts boundaries from dips + a DEM", "Grows from the points, follows the terrain",
                        "Stops on faults, ends on the fault", "Joins points of the same boundary"],
            "lines": [
                "The key feature of this plugin is automatic tracing of stratigraphic boundaries.",
                "From the dip and dip direction measured at boundary outcrops and a digital elevation model, "
                "it draws the predicted outcrop lines for you.",
                "Each line grows from its points to both sides and follows the terrain. It stops at faults, "
                "and points of the same boundary are joined automatically.",
            ],
        },
    },
    {
        "visual": {"type": "workflow", "maps": ["map_trace.png", "map_edited.png", "map_geology.png", "viewer_iso.png@model"]},
        "zh_TW": {
            "title": "四項工具，一路完成",
            "steps": ["自動繪製預判線", "編修預判線", "產生地質圖", "3D 模型與剖面"],
            "lines": [
                "完整的作業流程分為四個步驟。",
                "第一，自動繪製地層邊界預判線。第二，在 QGIS 中編修預判線。",
                "第三，由邊界線與斷層，一鍵產生地質圖。",
                ("第四，建立 3D 地質模型與地質剖面，並輸出成 GeoPackage、3D 檢視器與 3D CAD 檔案。",
                 "第四，建立 3D 地質模型與地質剖面，並輸出成 Geo Package、3D 檢視器、與 3D CAD 檔案。"),
                "介面與說明文件支援繁體中文、簡體中文、英文和日文。",
            ],
        },
        "en": {
            "title": "Four tools, one workflow",
            "steps": ["Trace predicted lines", "Edit the lines", "Build the geological map", "3D model and sections"],
            "lines": [
                "The workflow has four steps.",
                "First, trace the predicted boundary lines automatically. Second, edit the lines in QGIS.",
                "Third, build the geological map from the lines and the faults in one click.",
                "Fourth, build a 3D geological model and geological sections, exported to GeoPackage, "
                "a 3D viewer, and 3D CAD files.",
                "The interface and the guide are available in English, Traditional Chinese, Simplified Chinese, and Japanese.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "help:fig1_structure_contours.png"},
        "zh_TW": {
            "title": "預判原理：構造等高線法",
            "bullets": ["藍色虛線：層面的構造等高線", "棕色細線：地形等高線", "紅點：同高程交點", "紅線：預判的地層邊界"],
            "lines": [
                "預判的原理是構造等高線法。",
                "通過露頭點的地層面，有一組平行於走向的構造等高線，也就是圖中的藍色虛線。",
                "構造等高線和同高程的地形等高線相交的地方，就是地層界面出露的位置；把交點連起來，就是預判線。",
            ],
        },
        "en": {
            "title": "How it works: structure contours",
            "bullets": ["Blue dashed: structure contours of the bed", "Brown: topographic contours",
                        "Red dots: crossings at equal elevation", "Red line: the predicted boundary"],
            "lines": [
                "The prediction uses the structure-contour method.",
                "The bedding plane through an outcrop point has structure contours parallel to its strike, "
                "shown here as blue dashed lines.",
                "Where a structure contour crosses a topographic contour of the same elevation, the boundary reaches "
                "the surface. Joining those crossings gives the predicted line.",
            ],
        },
    },
    {
        "visual": {"type": "anim"},
        "zh_TW": {
            "title": "自動追蹤：由點往兩側延伸",
            "bullets": ["隨地形彎入溪谷、繞過山脊", "遇斷層即停止並接於斷層", "同上下層代號的點位端點相接"],
            "lines": [
                ("程式在每一個 DEM 網格計算地表與層面的高差，追蹤高差為零的線，由露頭點往兩側延伸。",
                 "程式在每一個 D E M 網格，計算地表與層面的高差，追蹤高差為零的線，由露頭點往兩側延伸。"),
                "預判線在溪谷彎入、在山脊繞出，遇到斷層就停止，端點正好落在斷層線上。",
                "同一斷塊內，上層與下層代號相同的點位，會以混合層面連成同一條線。",
            ],
        },
        "en": {
            "title": "Automatic tracing in action",
            "bullets": ["Bends into valleys, around ridges", "Stops on faults, ends on the fault",
                        "Same upper/lower codes are joined"],
            "lines": [
                "On every DEM cell the plugin compares the ground with the bedding plane, and follows the line where "
                "they meet, growing from each outcrop point to both sides.",
                "The line bends into valleys and around ridges, and stops exactly on the fault.",
                "In the same fault block, points with the same upper and lower units are blended into one surface, "
                "so they are joined into a single line.",
            ],
        },
    },
    # ------------------------------------------------------------------ 2. installation
    {
        "visual": {"type": "steps"},
        "zh_TW": {
            "title": "安裝",
            "steps": ["QGIS 選單：外掛 ▸ 管理並安裝外掛", "搜尋：AutoTrace Stratigraphic Boundary", "按下「安裝外掛」",
                      "支援 QGIS 3.22 以上與 QGIS 4"],
            "lines": [
                "接下來說明安裝方式。",
                "在 QGIS 的外掛選單，開啟「管理並安裝外掛」，搜尋 AutoTrace Stratigraphic Boundary，按下安裝即可。",
                "外掛支援 QGIS 3.22 以上的版本，以及 QGIS 4。",
            ],
        },
        "en": {
            "title": "Installation",
            "steps": ["QGIS menu: Plugins ▸ Manage and Install Plugins", "Search: AutoTrace Stratigraphic Boundary",
                      "Click “Install Plugin”", "QGIS 3.22 or later, and QGIS 4"],
            "lines": [
                "Next, the installation.",
                "In QGIS, open Plugins, Manage and Install Plugins, search for AutoTrace Stratigraphic Boundary, "
                "and click Install.",
                "The plugin works with QGIS 3.22 or later, and with QGIS 4.",
            ],
        },
    },
    # ------------------------------------------------------------------ 3. sample download
    {
        "visual": {"type": "two", "left": "menu.png", "right": "map_base.png", "left_scale": 2.6},
        "zh_TW": {
            "title": "下載範例資料",
            "captions": ["外掛選單", "範例 case：斜移斷層錯開傾沒褶皺"],
            "lines": [
                "安裝完成後，外掛選單會出現這些功能。",
                ("先選擇「下載範例專案與資料」，指定資料夾後，就會存入 case 資料夾，包含 case.qgz、data.gpkg 與 DEM。",
                 "先選擇「下載範例專案與資料」，指定資料夾後，就會存入 case 資料夾，包含 case 專案、data 資料庫、與 D E M。"),
                "範例是一條斜移斷層錯開傾沒褶皺的地區，可以直接開啟範例專案，跟著以下步驟操作。",
            ],
        },
        "en": {
            "title": "Download the sample",
            "captions": ["Plugin menu", "Sample “case”: oblique-slip fault and plunging fold"],
            "lines": [
                "After installation, the plugin menu offers these tools.",
                "Choose Download sample project and data, pick a folder, and you get the folder case, with case dot "
                "qgz, data dot gpkg, and a DEM.",
                "The sample is an area where an oblique-slip fault displaces a plunging fold. Open the sample project "
                "and follow the steps below.",
            ],
        },
    },
    # ------------------------------------------------------------------ 4. step by step
    {
        "visual": {"type": "image", "src": "dlg_trace.png", "wide": True},
        "zh_TW": {
            "title": "步驟 1：繪製地層邊界預判線",
            "lines": [
                "第一步，執行「繪製地層邊界預判線」。",
                ("對話框會自動帶入露頭點圖層 Stratigraphic Boundary、DEM 和斷層，傾角、傾向與上下層代號欄位也已預設好。",
                 "對話框會自動帶入露頭點圖層、D E M、和斷層，傾角、傾向、與上下層代號欄位，也已經預設好。"),
                "按下執行。",
            ],
        },
        "en": {
            "title": "Step 1: Trace predicted boundary lines",
            "lines": [
                "Step one: run Trace predicted boundary lines.",
                "The dialog is filled in for you: the outcrop points, the DEM, the faults, and the dip, dip direction "
                "and unit code fields.",
                "Click Run.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "map_trace.png"},
        "zh_TW": {
            "title": "步驟 1 成果：預判線",
            "bullets": ["依上層代號著色", "標示「上層/下層」", "upper_side：上層在左(L)或右(R)", "暫存圖層，可直接編修"],
            "lines": [
                "完成後會新增一個暫存圖層，依上層代號著色，並標示上層與下層代號。",
                ("欄位 upper_side 記錄上層位在線的左側或右側，產生地質圖時會用到。",
                 "欄位 upper side，記錄上層位在線的左側或右側，產生地質圖時會用到。"),
            ],
        },
        "en": {
            "title": "Step 1 result: predicted lines",
            "bullets": ["Coloured by upper unit", "Labelled “upper/lower”", "upper_side: upper unit Left or Right",
                        "Temporary layer, ready to edit"],
            "lines": [
                "The result is a temporary layer, coloured by upper unit and labelled with the upper and lower units.",
                ("The field upper_side records on which side of the line the upper unit lies. The geology tool uses it.",
                 "The field upper side records on which side of the line the upper unit lies. The geology tool uses it."),
            ],
        },
    },
    {
        "visual": {"type": "two", "left": "map_trace.png", "right": "map_edited.png"},
        "zh_TW": {
            "title": "步驟 2：編修預判線",
            "captions": ["編修前（自動預判）", "編修後（範例：地層預判界線(修正後)）"],
            "lines": [
                "第二步是編修。預判線只是推估，點位稀疏的地方，線可能分岔或偏離。",
                "請對照野外紀錄與航照，開啟對斷層的鎖點，刪除錯誤分支、接合應相連的線段，再存成永久圖層。",
                "範例中已附上編修後的圖層，可以直接用來進行下一步。",
            ],
        },
        "en": {
            "title": "Step 2: Edit the lines",
            "captions": ["Before: automatic prediction", "After editing (included in the sample)"],
            "lines": [
                "Step two is editing. The lines are predictions; where points are sparse, a line can split or drift.",
                "Compare them with your field notes and aerial photos, snap to the faults, delete wrong branches, "
                "connect lines that should meet, and save the layer.",
                "The sample already contains an edited layer, so you can go straight to the next step.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "dlg_geology.png", "wide": True},
        "zh_TW": {
            "title": "步驟 3：產生地質圖",
            "lines": [
                "第三步，執行「產生地質圖」。",
                ("對話框會自動選用編修後的邊界線與斷層，並加入 bedding 點位與原有的 geology 圖層，作為屬性與樣式範本。",
                 "對話框會自動選用編修後的邊界線與斷層，並加入 bedding 點位、與原有的 geology 圖層，作為屬性與樣式範本。"),
            ],
        },
        "en": {
            "title": "Step 3: Build the geological map",
            "lines": [
                "Step three: run Build geological map.",
                "It picks the edited lines and the faults, adds the bedding points, and uses the existing geology layer "
                "as a template for attributes and style.",
            ],
        },
    },
    {
        "visual": {"type": "two", "left": "map_geology.png", "right": "map_qa.png"},
        "zh_TW": {
            "title": "步驟 3 成果：新的地質圖與檢核",
            "captions": ["新的地質圖 geology", "檢核：qa 欄位與未閉合端點（✕）"],
            "lines": [
                "程式把邊界線、斷層與圖框組成多邊形，依邊界的上下層關係判定地層，名稱與圖例也從範本自動帶入。",
                "如果線段沒有接好，欄位 qa 會標示判定衝突，紅色記號則標出未閉合的端點，修正後再執行一次即可。",
            ],
        },
        "en": {
            "title": "Step 3 result: geological map and check",
            "captions": ["The new geology layer", "Check: qa field and unclosed ends (✕)"],
            "lines": [
                "Lines, faults and the frame become polygons, each unit comes from the sides of its boundaries, "
                "and names and legend are copied from the template.",
                "If lines are not closed, the qa field reports a conflict and red crosses mark the open ends. "
                "Fix them and run again.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "dlg_model3d.png", "wide": True},
        "zh_TW": {
            "title": "步驟 4：產生 3D 地質模型與地質剖面",
            "lines": [
                "第四步，執行「產生 3D 地質模型與地質剖面」。",
                ("可以選擇地質圖、DEM、斷層、褶皺軸、位態點位與剖面線，以及各自的欄位；範例中都已自動帶入。",
                 "可以選擇地質圖、D E M、斷層、褶皺軸、位態點位、與剖面線，以及各自的欄位；範例中都已自動帶入。"),
                "最後指定輸出資料夾與檔名前綴，勾選要輸出的 3D CAD 格式，按下執行。",
            ],
        },
        "en": {
            "title": "Step 4: Build the 3D model and sections",
            "lines": [
                "Step four: run Build 3D geological model and sections.",
                "Choose the geological map, the DEM, faults, fold axes, attitude points and section lines, with their "
                "fields. For the sample, everything is filled in.",
                "Pick an output folder and a file-name prefix, tick the 3D CAD formats, and click Run.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "viewer_iso.png", "wide": True},
        "zh_TW": {
            "title": "3D 地質模型（3D 檢視器）",
            "lines": [
                "模型以隱式位勢場法建立：地質圖上的界線、位態、斷層與褶皺軸都會被納入，與地質圖的地表一致率超過百分之九十九。",
                "完成後會在瀏覽器開啟 3D 檢視器，QGIS 地圖會貼在地形面上，可以切換各地層、調整透明度與垂直誇大。",
            ],
        },
        "en": {
            "title": "The 3D geological model (3D viewer)",
            "lines": [
                "The model is built with an implicit potential-field method, using the map contacts, attitudes, faults "
                "and fold axes. At the ground surface it agrees with the map for more than ninety-nine percent.",
                "The 3D viewer opens in your web browser with the QGIS map draped on the terrain. Switch units on and "
                "off, change transparency and vertical exaggeration.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "viewer_cut.png", "wide": True},
        "zh_TW": {
            "title": "剖面切割",
            "lines": [
                "在切割區選擇剖面與要保留的一側，模型會沿剖面線切開，切面直接以地質剖面呈現。",
                "也可以用東西、南北方向的切割，觀察模型內部的構造。",
            ],
        },
        "en": {
            "title": "Section cut",
            "lines": [
                "In the cut panel, choose a section and the side to keep: the model is cut along the section line, "
                "and the cut face shows the geological section.",
                "East and north cuts let you look inside the model as well.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "layout_0.png", "files": True},
        "zh_TW": {
            "title": "輸出成果：同一資料夾",
            "lines": [
                ("所有成果都輸出到同一個資料夾：GeoPackage、3D 檢視器、DXF 與 OBJ 等 3D CAD 檔案。",
                 "所有成果都輸出到同一個資料夾：Geo Package、3D 檢視器、D X F 與 O B J 等 3D CAD 檔案。"),
                "每一條剖面線都有自己的圖層與 QGIS 專案，並附有列印版面，可以分別開啟、直接輸出 PDF。",
                "剖面座標的 X 由剖面起點的 0 起算，Y 就是高程，原本的專案不會被更動。",
            ],
        },
        "en": {
            "title": "Outputs: one folder",
            "lines": [
                "Everything is written to one folder: the GeoPackage, the 3D viewer, and 3D CAD files such as DXF and OBJ.",
                "Every section line gets its own layers and its own QGIS project with a print layout, ready to open "
                "and export to PDF.",
                "Section coordinates start at zero at the beginning of the section, and Y is the elevation. "
                "Your current project is not changed.",
            ],
        },
    },
    {
        "visual": {"type": "two", "left": "help.png", "right": "menu_lang.png", "right_scale": 2.6, "ratio": 0.68},
        "zh_TW": {
            "title": "說明文件與語言",
            "captions": ["繪製原理與操作說明", "語言選單"],
            "lines": [
                "選單中的「繪製原理與操作說明」提供完整的圖文說明。",
                "也可以在「語言」選單切換介面語言。",
            ],
        },
        "en": {
            "title": "Guide and language",
            "captions": ["Principle and user guide", "Language menu"],
            "lines": [
                "Principle and user guide opens the complete illustrated guide.",
                "And the Language menu switches the interface language.",
            ],
        },
    },
    {
        "visual": {"type": "end"},
        "zh_TW": {
            "title": "謝謝收看",
            "lines": [
                "地層邊界自動追蹤已上架 QGIS 官方外掛庫，原始碼公開在 GitHub。",
                "歡迎下載使用，也歡迎回報問題與建議。謝謝收看！",
            ],
        },
        "en": {
            "title": "Thanks for watching",
            "lines": [
                "AutoTrace Stratigraphic Boundary is available in the official QGIS plugin repository, "
                "and the source code is on GitHub.",
                "Give it a try, and feel free to report issues and ideas. Thanks for watching!",
            ],
        },
    },
]
