# -*- coding: utf-8 -*-
"""Narration and slides of the step-by-step tutorial on sample c22 (plugin 1.5).

Sample c22: folds and a fault below an angular unconformity, alluvium in the valley. Visuals come from
dev/video/capture_c22.py (real runs of the plugin on the downloaded sample).

  python dev/video/build.py --script script_c22 zh_TW en

Each narration line is either "text" (spoken and subtitled as is) or ("subtitle text", "text for the speech engine").
"""

VOICES = {"zh_TW": "zh-TW-HsiaoChenNeural", "en": "en-US-AvaNeural"}
RATES = {"zh_TW": "+0%", "en": "+0%"}
BUILD_SUBDIR = "c22"                              # video/build/c22 (assets, work files)
OUT_NAME = "AutoTraceStratBoundary_c22_tutorial"  # video/<OUT_NAME>_<zh-TW|en>.mp4 / .srt / _thumbnail.png / _youtube.txt

TITLE = {
    "zh_TW": ("地層邊界自動追蹤", "實作教學｜範例 c22：不整合下的褶皺與斷層"),
    "en": ("AutoTrace Stratigraphic Boundary", "Hands-on tutorial · sample c22: folds and a fault below an unconformity"),
}
FOOTER = {"zh_TW": "地層邊界自動追蹤 1.5｜範例 c22 實作教學",
          "en": "AutoTrace Stratigraphic Boundary 1.5 · tutorial on sample c22"}
GITHUB = "github.com/yoshihuang/AutoTraceStratigraphicBoundary"
PLUGINS = "plugins.qgis.org"
UNIT_COL = {}  # line colours of the animation come from the traced layer (geom.json)

THUMB = {
    "zh_TW": ("範例 c22", "逐步實作", "檢核點位 → 自動追蹤 → 地質圖 → 3D 剖面"),
    "en": ("Step by Step", "Sample c22", "check points → trace → map → 3D sections"),
}

DESC = {
    "zh_TW": {
        "title": "地層邊界自動追蹤 QGIS 外掛 1.5｜範例 c22 逐步實作：檢核點位、自動追蹤、地質圖、3D 地質模型與剖面",
        "body": (
            "以外掛內附的範例 c22（不整合之下的褶皺與斷層，河谷有沖積層）逐步示範 1.5 版的完整作業流程：\n"
            "下載範例 → 認識圖層與欄位（接觸類型 C／U／I） → ⓪ 檢核地層界線點與套用建議 → ① 繪製地層邊界預判線"
            "（不整合點自動擬合位態） → ② 對照編修 → ③ 產生地質圖與 qa 檢核 → ④ 產生 3D 地質模型與地質剖面。\n\n"
            "示範中為了說明檢核功能，刻意把四個點位改錯（上下顛倒、代號打錯、接觸類型錯誤、傾向相反），"
            "由「檢核地層界線點」找出並套用建議修正。\n\n"
            "✔ 支援 QGIS 3.22 以上與 QGIS 4\n✔ 介面與說明：繁體中文、简体中文、English、日本語\n\n"
            "安裝：QGIS ▸ 外掛 ▸ 管理並安裝外掛 ▸ 搜尋「AutoTrace Stratigraphic Boundary」\n"
            "QGIS 外掛庫：https://plugins.qgis.org/\n"
            "原始碼：https://github.com/yoshihuang/AutoTraceStratigraphicBoundary\n"
            "問題回報：https://github.com/yoshihuang/AutoTraceStratigraphicBoundary/issues\n"
        ),
        "chapters": "章節",
        "tags": "#QGIS #地質圖 #構造地質 #不整合 #3D地質模型 #地質剖面 #GIS #DEM #構造等高線",
    },
    "en": {
        "title": "AutoTrace Stratigraphic Boundary 1.5 – step-by-step on sample c22: check points, trace, map, 3D model",
        "body": (
            "A hands-on walk through the whole 1.5 workflow on the bundled sample c22 (folds and a fault below an "
            "unconformity, alluvium in the valley):\n"
            "download the sample → layers and fields (contact types C / U / I) → 0 check the boundary points and apply "
            "the suggestions → 1 trace predicted boundary lines (attitudes of unconformity points fitted "
            "automatically) → 2 compare and edit → 3 build the geological map and check qa → 4 build the 3D model "
            "and sections.\n\n"
            "To show the point check, four points are deliberately made wrong (upper and lower swapped, a typo in a "
            "unit code, a wrong contact type, a reversed dip direction); the check finds them and the suggested fixes "
            "are applied.\n\n"
            "✔ QGIS 3.22+ and QGIS 4\n✔ Interface and guide in English, 繁體中文, 简体中文, 日本語\n\n"
            "Install: QGIS ▸ Plugins ▸ Manage and Install Plugins ▸ search “AutoTrace Stratigraphic Boundary”\n"
            "QGIS plugin repository: https://plugins.qgis.org/\n"
            "Source code: https://github.com/yoshihuang/AutoTraceStratigraphicBoundary\n"
            "Issues: https://github.com/yoshihuang/AutoTraceStratigraphicBoundary/issues\n"
        ),
        "chapters": "Chapters",
        "tags": "#QGIS #geology #structuralgeology #unconformity #3Dgeologicalmodel #crosssection #DEM",
    },
}

SCENES = [
    # ------------------------------------------------------------------ title
    {
        "visual": {"type": "title"},
        "zh_TW": {"lines": [
            ("歡迎收看「地層邊界自動追蹤」實作教學。", "歡迎收看，地層邊界自動追蹤，實作教學。"),
            "這一集以外掛內附的範例 c22，從下載資料開始，一步一步完成點位檢核、預判線、地質圖，到 3D 地質模型與剖面。",
        ]},
        "en": {"lines": [
            "Welcome to this hands-on tutorial of AutoTrace Stratigraphic Boundary.",
            "Using the bundled sample c22, we go from downloading the data, step by step, through the point check, the "
            "predicted lines and the geological map, to the 3D model and the sections.",
        ]},
    },
    {
        "visual": {"type": "workflow5", "maps": ["map_check.png", "map_trace.png", "map_trace_on_orig.png",
                                                 "map_geology.png", "viewer_iso.png@model"]},
        "zh_TW": {
            "title": "本集流程",
            "steps": ["檢核點位", "繪製預判線", "對照編修", "產生地質圖", "3D 模型與剖面"],
            "lines": [
                "整個流程分成五個步驟。",
                "第零步，先檢核地層界線點，找出明顯不合理的資料。",
                "第一步，自動繪製地層邊界預判線；第二步，對照編修；第三步，產生地質圖；第四步，建立 3D 地質模型與地質剖面。",
            ],
        },
        "en": {
            "title": "The workflow",
            "steps": ["Check the points", "Trace the lines", "Compare and edit", "Build the map", "3D model, sections"],
            "lines": [
                "The workflow has five steps.",
                "Step zero checks the boundary points and finds data that cannot be right.",
                "Step one traces the predicted boundary lines, step two compares and edits them, step three builds the "
                "geological map, and step four builds the 3D model and the sections.",
            ],
        },
    },
    # ------------------------------------------------------------------ sample download
    {
        "visual": {"type": "two", "left": "menu.png", "right": "dlg_sample_pick.png", "left_scale": 2.4,
                   "right_scale": 1.6},
        "zh_TW": {
            "title": "下載範例 c22",
            "captions": ["外掛選單", "選擇要開啟的範例專案"],
            "lines": [
                "安裝外掛後，在外掛選單中選擇「下載範例專案與資料」，並指定一個資料夾。",
                ("範例共有三個專案，在清單中選擇 c22 斜線 c22.qgz，專案會自動開啟，並縮放到圖層範圍。",
                 "範例共有三個專案，在清單中選擇 c22 的專案檔，專案會自動開啟，並縮放到圖層範圍。"),
            ],
        },
        "en": {
            "title": "Download sample c22",
            "captions": ["Plugin menu", "Pick the sample project to open"],
            "lines": [
                "After installing the plugin, choose Download sample project and data in the plugin menu, and pick a "
                "folder.",
                "There are three sample projects. Pick c22 slash c22 dot qgz. The project opens and zooms to its layers.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "map_geology_orig.png"},
        "zh_TW": {
            "title": "範例 c22：不整合下的褶皺與斷層",
            "bullets": ["M2–M5：褶皺（軸 40°／傾沒 10°），被斷層 F1 錯開", "Y1–Y2：近水平，以不整合覆蓋在上",
                        "Qa：河谷沖積層，切入下方地層", "紫線：剖面線 A–A′"],
            "lines": [
                "先認識這個範例。這是範例附的原始地質圖，等一下可以拿來和我們做出的成果比對。",
                ("較老的 M2 到 M5 形成褶皺，褶皺軸走向 40 度、向東北傾沒約 10 度，並被斷層 F1 錯開。",
                 "較老的 M 2 到 M 5 形成褶皺，褶皺軸走向 40 度、向東北傾沒約 10 度，並被斷層 F 1 錯開。"),
                ("較年輕的 Y1、Y2 幾乎水平，以不整合覆蓋在褶皺之上；中央河谷則有沖積層 Qa。",
                 "較年輕的 Y 1、Y 2 幾乎水平，以不整合覆蓋在褶皺之上；中央河谷則有沖積層 Q a。"),
            ],
        },
        "en": {
            "title": "Sample c22: folds and a fault below an unconformity",
            "bullets": ["M2–M5: folded (axis 40°, plunge 10°), cut by fault F1", "Y1–Y2: nearly flat, unconformably on top",
                        "Qa: alluvium cut into the valley", "Purple: section line A–A′"],
            "lines": [
                "First, the sample. This is the original geological map that comes with it. We will compare our result "
                "with it later.",
                "The older units M2 to M5 are folded, with a fold axis trending 40 degrees and plunging about 10 degrees "
                "to the northeast, and they are cut by fault F1.",
                "The younger units Y1 and Y2 are nearly flat and lie unconformably on the folds, and the central valley "
                "holds alluvium, Qa.",
            ],
        },
    },
    {
        "visual": {"type": "layers"},
        "zh_TW": {
            "title": "專案中的圖層",
            "rows": [["Stratigraphic_Boundary", "地層界線露頭點：位態、上下層代號、接觸類型"],
                     ["bedding", "層理位態點（傾角、傾向、地層代號）"],
                     ["faults／fold_axes", "斷層、褶皺軸跡"],
                     ["DEM／contours", "數值地形（5 m）與等高線"],
                     ["geology", "原始地質圖，也是地層表：層序、層系、岩類、厚度"],
                     ["subcrop", "不整合面下的潛露圖（參考）"],
                     ["section_line", "剖面線 A–A′"]],
            "lines": [
                "專案中有這些圖層。最重要的是 Stratigraphic Boundary，也就是地層界線的露頭點。",
                ("bedding 是層理位態；faults 和 fold axes 是斷層與褶皺軸跡；DEM 是數值地形。",
                 "bedding 是層理位態；faults 和 fold axes 是斷層與褶皺軸跡；D E M 是數值地形。"),
                "geology 是原始地質圖，同時記錄了各地層的層序、層系、岩類與厚度，可以當作地層表使用。",
            ],
        },
        "en": {
            "title": "Layers in the project",
            "rows": [["Stratigraphic_Boundary", "Boundary outcrop points: attitude, upper / lower unit, contact type"],
                     ["bedding", "Bedding attitudes (dip, dip direction, unit)"],
                     ["faults / fold_axes", "Faults and fold axial traces"],
                     ["DEM / contours", "Elevation model (5 m) and contours"],
                     ["geology", "Original map, also the unit table: order, series, kind, thickness"],
                     ["subcrop", "Subcrop map below the unconformity (reference)"],
                     ["section_line", "Section line A–A′"]],
            "lines": [
                "The project has these layers. The key one is Stratigraphic Boundary: the outcrop points of the "
                "boundaries.",
                "Bedding holds bedding attitudes, faults and fold axes are the structures, and the DEM is the terrain.",
                "Geology is the original map. It also records the order, series, kind and thickness of every unit, so it "
                "serves as the unit table.",
            ],
        },
    },
    {
        "visual": {"type": "points"},
        "zh_TW": {
            "title": "地層界線點的欄位",
            "header": ["fid", "上層 unit_code_u", "下層 unit_code_d", "接觸 contact", "傾角 dip", "傾向 dip_dir"],
            "legend": [["C", "整合：一般層面"], ["U", "覆蓋不整合：Y1 的底面"], ["I", "嵌入不整合：沖積層 Qa"]],
            "lines": [
                "每個界線點記錄上層與下層的地層代號，以及傾角與傾向。",
                "接觸類型欄位 contact 有三種：C 是整合，也就是一般的層面；U 是覆蓋不整合，例如 Y1 的底面；I 是嵌入不整合，例如切入河谷的沖積層。",
                "不整合點的傾角可以填 0，外掛會由鄰近點位的高程自動擬合位態。",
            ],
        },
        "en": {
            "title": "Fields of the boundary points",
            "header": ["fid", "upper unit_code_u", "lower unit_code_d", "contact", "dip", "dip_dir"],
            "legend": [["C", "conformable: ordinary bedding"], ["U", "unconformity: base of Y1"],
                       ["I", "inset unconformity: alluvium Qa"]],
            "lines": [
                "Every boundary point records the upper and the lower unit, and the dip and dip direction.",
                "The contact field has three types. C is conformable, an ordinary bedding contact. U is an unconformity, "
                "like the base of Y1. And I is an inset unconformity, like the alluvium cut into the valley.",
                "For unconformity points you can leave the dip at zero: the plugin fits the attitude from the "
                "elevations of the neighbouring points.",
            ],
        },
    },
    # ------------------------------------------------------------------ step 0: check
    {
        "visual": {"type": "planted"},
        "zh_TW": {
            "title": "步驟 0：示範用，故意改錯四個點",
            "header": ["fid", "修改內容"],
            "lines": [
                "範例的點位本身是正確的。為了示範檢核功能，我們故意把四個點改錯，模擬野外紀錄或輸入時常見的錯誤。",
                ("31 號點把上下層對調，37 號點把 M3 打成 M33，20 號點把整合誤標為不整合，33 號點的傾向寫反了 180 度。",
                 "31 號點把上下層對調，37 號點把 M 3 打成 M 33，20 號點把整合誤標為不整合，33 號點的傾向寫反了 180 度。"),
            ],
        },
        "en": {
            "title": "Step 0: four points made wrong on purpose",
            "header": ["fid", "Change"],
            "lines": [
                "The sample points are correct. To show the check, we deliberately make four points wrong, the kind of "
                "mistakes that happen in field notes and data entry.",
                "Point 31 has upper and lower swapped, point 37 has M3 typed as M33, point 20 marks a conformable contact "
                "as an unconformity, and point 33 has its dip direction reversed by 180 degrees.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "dlg_check.png", "wide": True, "crop": [0, 380, 2300, 1470]},
        "zh_TW": {
            "title": "步驟 0：檢核地層界線點",
            "lines": [
                "在選單或工具列執行「檢核地層界線點」。",
                ("對話框會自動帶入界線點、DEM、斷層與褶皺軸，並以 geology 作為地層表，用來判斷層序、層系與岩類。",
                 "對話框會自動帶入界線點、D E M、斷層與褶皺軸，並以 geology 作為地層表，用來判斷層序、層系與岩類。"),
                "下方還可以加入層理位態，比對附近的實測位態。這個工具不會修改任何資料，按下執行即可。",
            ],
        },
        "en": {
            "title": "Step 0: Check boundary points",
            "lines": [
                "Run Check boundary points from the menu or the toolbar.",
                "The dialog fills in the boundary points, the DEM, the faults and the fold axes, and uses geology as the "
                "unit table for order, series and kind.",
                "Further down you can add bedding attitudes to compare with nearby measurements. The tool changes no "
                "data. Click Run.",
            ],
        },
    },
    {
        "visual": {"type": "issues"},
        "zh_TW": {
            "title": "檢核成果：四個問題全部找出",
            "header": ["fid", "檢查", "等級", "說明", "建議"],
            "lines": [
                "四個問題全部被找出來，並標示在地圖上：紅色是錯誤，橘色是警告。",
                "每一筆都附上說明與建議：上下顛倒建議對調；不在地層表中的代號，列出相近代號；同一層系內的接觸，建議改為整合。",
                "傾向寫反的點，則和附近四筆層理位態比較，建議改為 105 度、傾角 27 度。",
            ],
        },
        "en": {
            "title": "Check result: all four problems found",
            "header": ["fid", "Check", "Level", "Message", "Suggestion"],
            "lines": [
                "All four problems are found and marked on the map: red for errors, orange for warnings.",
                "Each comes with an explanation and a suggestion. Swapped units are to be swapped back, an unknown code "
                "gets the closest codes from the table, and a contact within one series should be conformable.",
                "The reversed dip direction is compared with four nearby bedding attitudes, and the suggestion is "
                "105 degrees, dipping 27 degrees.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "dlg_apply.png", "wide": True, "crop": [0, 0, 2300, 1100]},
        "zh_TW": {
            "title": "確認後套用檢核建議",
            "lines": [
                ("打開檢核圖層的屬性表，逐筆確認：同意建議就把 apply 設為 1，要刪除這個點就設為 2，不處理就保留 0。",
                 "打開檢核圖層的屬性表，逐筆確認：同意建議就把 apply 設為 1，要刪除這個點就設為 2，不處理就保留 0。"),
                "接著執行「套用檢核建議」，會產生一個修正後的點位複本，原始圖層不會被修改。",
                "這次四筆都採用建議。用修正後的點位再檢核一次，已經沒有任何問題。",
            ],
        },
        "en": {
            "title": "Confirm, then apply the suggestions",
            "lines": [
                "Open the attribute table of the check layer and confirm each row: set apply to 1 to accept the "
                "suggestion, to 2 to delete the point, or leave it at 0.",
                "Then run Apply check suggestions. It writes a corrected copy of the points; the original layer is not "
                "changed.",
                "Here we accept all four. Checking the corrected points again finds no problems.",
            ],
        },
    },
    # ------------------------------------------------------------------ step 1: trace
    {
        "visual": {"type": "image", "src": "help:fig1_structure_contours.png"},
        "zh_TW": {
            "title": "預判原理：構造等高線法",
            "bullets": ["藍色虛線：層面的構造等高線", "棕色細線：地形等高線", "紅點：同高程交點", "紅線：預判的地層邊界"],
            "lines": [
                "在繪製預判線之前，先簡單說明原理。",
                "通過露頭點的層面，有一組平行於走向的構造等高線。它和同高程的地形等高線相交的地方，就是地層界面出露的位置，把交點連起來就是預判線。",
            ],
        },
        "en": {
            "title": "How it works: structure contours",
            "bullets": ["Blue dashed: structure contours of the bed", "Brown: topographic contours",
                        "Red dots: crossings at equal elevation", "Red line: the predicted boundary"],
            "lines": [
                "Before tracing, a quick look at the principle.",
                "The bedding plane through an outcrop point has structure contours parallel to its strike. Where one "
                "crosses a topographic contour of the same elevation, the boundary reaches the surface; joining the "
                "crossings gives the predicted line.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "dlg_trace.png", "wide": True, "crop": [0, 780, 2300, 1870]},
        "zh_TW": {
            "title": "步驟 1：繪製地層邊界預判線",
            "lines": [
                "第一步，執行「繪製地層邊界預判線」，點位圖層改選修正後的點位。",
                ("傾角、傾向、上下層代號與接觸類型欄位都已自動對應；並勾選「不整合點位無傾角時，由鄰近點位高程自動擬合」。",
                 "傾角、傾向、上下層代號、與接觸類型欄位都已自動對應；並勾選，不整合點位無傾角時，由鄰近點位高程自動擬合。"),
                ("再加入 DEM、斷層與褶皺軸跡：褶皺兩翼會各自建立構造等高線，在軸跡處相接。按下執行。",
                 "再加入 D E M、斷層、與褶皺軸跡：褶皺兩翼會各自建立構造等高線，在軸跡處相接。按下執行。"),
            ],
        },
        "en": {
            "title": "Step 1: Trace predicted boundary lines",
            "lines": [
                "Step one: run Trace predicted boundary lines, and pick the corrected points as the point layer.",
                "The dip, dip direction, upper and lower unit and contact fields are matched for you, and the option to "
                "fit the attitude of unconformity points without a dip is ticked.",
                "Add the DEM, the faults and the fold axes: each fold limb gets its own structure contours, joined at "
                "the axial trace. Click Run.",
            ],
        },
    },
    {
        "visual": {"type": "anim"},
        "zh_TW": {
            "title": "自動追蹤：由點往兩側延伸",
            "bullets": ["沖積層 I → 不整合 U → 整合 C 依序繪製", "預判線隨地形彎曲", "遇斷層、遇不整合即停止"],
            "lines": [
                "預判線由露頭點往兩側延伸，隨著地形彎曲。",
                "繪製的順序是先嵌入不整合，再覆蓋不整合，最後是整合界線；後畫的線碰到先前的不整合界線就會截斷，落在較新地層範圍內的部分也會刪除。",
            ],
        },
        "en": {
            "title": "Tracing in action",
            "bullets": ["Order: inset I → unconformity U → conformable C", "Lines follow the terrain",
                        "They stop at faults and unconformities"],
            "lines": [
                "The lines grow from the outcrop points to both sides and follow the terrain.",
                "Inset contacts are traced first, then unconformities, then conformable contacts. A later line stops "
                "where it meets an earlier unconformity, and any part inside the younger units is removed.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "map_trace.png"},
        "zh_TW": {
            "title": "步驟 1 成果：預判線",
            "bullets": ["共 26 條預判線", "標示「上層/下層 (接觸類型)」", "不整合點自動擬合：約 4° 傾向南南西",
                        "褶皺兩翼的 M 界線在軸跡處轉折"],
            "lines": [
                "完成後會新增預判線圖層，共 26 條，依上層代號著色，並標示上下層與接觸類型。",
                ("Y1 底面的不整合點都填 0，外掛由鄰近點位高程擬合出約 4 度、向南南西傾斜的不整合面。",
                 "Y 1 底面的不整合點都填 0，外掛由鄰近點位高程擬合出約 4 度、向南南西傾斜的不整合面。"),
                "較老的界線在褶皺兩翼各自延伸，碰到斷層和不整合就停止。",
            ],
        },
        "en": {
            "title": "Step 1 result: predicted lines",
            "bullets": ["26 predicted lines", "Labelled “upper/lower (contact)”", "Unconformity fitted: about 4° to SSW",
                        "M contacts turn at the fold axis"],
            "lines": [
                "The result is a layer of 26 predicted lines, coloured by upper unit and labelled with the units and "
                "the contact type.",
                "The unconformity points at the base of Y1 all have a dip of zero; the plugin fits a surface dipping "
                "about 4 degrees to the south-southwest from their elevations.",
                "The older contacts run along each fold limb and stop at the fault and at the unconformity.",
            ],
        },
    },
    # ------------------------------------------------------------------ step 2: compare and edit
    {
        "visual": {"type": "two", "left": "map_trace_on_orig.png", "right": "map_trace.png"},
        "zh_TW": {
            "title": "步驟 2：對照編修",
            "captions": ["預判線疊在原始地質圖上", "預判線與地形"],
            "lines": [
                "第二步是對照與編修。把預判線疊在原始地質圖上，可以看到不整合與沖積層的界線幾乎完全吻合。",
                "實際工作時請對照野外紀錄與航照，開啟對斷層的鎖點，刪除錯誤分支、接合應相連的線段，再存成永久圖層。",
                "這個範例的預判線不需要修改，可以直接進行下一步。",
            ],
        },
        "en": {
            "title": "Step 2: Compare and edit",
            "captions": ["Predicted lines on the original map", "Predicted lines and terrain"],
            "lines": [
                "Step two is comparing and editing. On top of the original map, the unconformity and alluvium contacts "
                "match almost exactly.",
                "In real work, compare the lines with your field notes and aerial photos, snap to the faults, delete "
                "wrong branches, connect lines that should meet, and save the layer.",
                "For this sample the lines need no editing, so we go straight on.",
            ],
        },
    },
    # ------------------------------------------------------------------ step 3: geology
    {
        "visual": {"type": "image", "src": "dlg_geology.png", "wide": True, "crop": [0, 380, 2300, 1470]},
        "zh_TW": {
            "title": "步驟 3：產生地質圖",
            "lines": [
                "第三步，執行「產生地質圖」。",
                ("邊界線選預判線，再加入斷層、圖框範圍，以及 bedding 點位作為地層判定的依據。",
                 "邊界線選預判線，再加入斷層、圖框範圍，以及 bedding 點位，作為地層判定的依據。"),
                "範本選原始的 geology 圖層，地層名稱、層序與圖例都會自動帶入；提供位態點與 DEM 時，也會計算地層厚度。",
            ],
        },
        "en": {
            "title": "Step 3: Build the geological map",
            "lines": [
                "Step three: run Build geological map.",
                "Use the predicted lines as boundaries, and add the faults, the map extent and the bedding points to "
                "decide the units.",
                "With the original geology layer as template, names, order and legend are copied over, and with the "
                "attitudes and the DEM, unit thicknesses are calculated.",
            ],
        },
    },
    {
        "visual": {"type": "two", "left": "map_geology.png", "right": "map_geology_orig.png"},
        "zh_TW": {
            "title": "步驟 3 成果：新地質圖與原始地質圖",
            "captions": ["由預判線產生的地質圖", "範例附的原始地質圖"],
            "lines": [
                "程式把邊界線、斷層與圖框組成多邊形，依邊界兩側的上下層關係判定地層，共 7 個地層，沒有未閉合的端點。",
                "左邊是由預判線產生的地質圖，右邊是原始地質圖，兩者的分布非常接近。",
            ],
        },
        "en": {
            "title": "Step 3 result: new map and original map",
            "captions": ["Map built from the predicted lines", "Original map of the sample"],
            "lines": [
                "Lines, faults and the frame become polygons, and each unit comes from the sides of its boundaries: "
                "seven units, and no open line ends.",
                "On the left is the map built from the predicted lines, on the right the original map. They are very "
                "close.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "map_geology_qa.png"},
        "zh_TW": {
            "title": "qa 欄位：每個地質區的判定依據",
            "bullets": ["ok：由兩側界線直接判定", "propagated：由相鄰地質區推得", "conflict：界線給出的判定不一致，請檢查",
                        "未閉合端點另存一個點圖層"],
            "lines": [
                "每個地質區的 qa 欄位記錄判定的依據：ok 表示由兩側界線直接判定，propagated 表示由相鄰地質區推得。",
                ("conflict 表示界線給出的判定不一致。這裡 M2 夾在斷層與 M3 之間，判定仍然正確；實際工作時，請優先檢查這些地質區。",
                 "conflict 表示界線給出的判定不一致。這裡 M 2 夾在斷層與 M 3 之間，判定仍然正確；實際工作時，請優先檢查這些地質區。"),
            ],
        },
        "en": {
            "title": "The qa field: how each polygon was decided",
            "bullets": ["ok: decided by its own boundaries", "propagated: from neighbouring polygons",
                        "conflict: boundaries disagree, please check", "Open line ends go to a point layer"],
            "lines": [
                "The qa field tells how each polygon was decided: ok means by its own boundaries, propagated means from "
                "its neighbours.",
                "Conflict means the boundaries disagree. Here M2, between the fault and M3, is still right; in real "
                "work, check such polygons first.",
            ],
        },
    },
    # ------------------------------------------------------------------ step 4: model
    {
        "visual": {"type": "image", "src": "dlg_model3d_b.png", "wide": True, "crop": [0, 0, 2300, 1090]},
        "zh_TW": {
            "title": "步驟 4：產生 3D 地質模型與地質剖面",
            "lines": [
                "第四步，執行「產生 3D 地質模型與地質剖面」。",
                ("地質圖選剛產生的新地質圖，再加入 DEM、斷層、褶皺軸、層理位態、修正後的界線點，以及剖面線 A–A′。",
                 "地質圖選剛產生的新地質圖，再加入 D E M、斷層、褶皺軸、層理位態、修正後的界線點，以及剖面線 A A prime。"),
                "地層邊界預判線也可以加入，用來確認哪些地層接觸有資料支持。最後指定輸出資料夾，按下執行。",
            ],
        },
        "en": {
            "title": "Step 4: Build the 3D model and sections",
            "lines": [
                "Step four: run Build 3D geological model and sections.",
                "Choose the new geological map, and add the DEM, the faults, the fold axes, the bedding attitudes, the "
                "corrected boundary points and the section line A–A prime.",
                "The predicted lines can be added too: they show which contacts are supported by data. Pick an output "
                "folder and click Run.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "viewer_iso.png", "wide": True},
        "zh_TW": {
            "title": "3D 地質模型",
            "lines": [
                "模型以隱式位勢場法建立，Y 層系與 M 層系分開計算，再依不整合關係組合；這個範例與地質圖的地表一致率是百分之 96.8。",
                "3D 檢視器會在瀏覽器開啟，地形面貼上 QGIS 地圖。可以看到水平的 Y1、Y2 覆蓋在褶皺之上，沖積層填在河谷中，紅色是斷層面。",
            ],
        },
        "en": {
            "title": "The 3D geological model",
            "lines": [
                "The model uses an implicit potential-field method. The Y series and the M series are modelled "
                "separately and combined along the unconformity. Here it agrees with the map for 96.8 percent of the "
                "surface.",
                "The 3D viewer opens in your browser with the QGIS map draped on the terrain. Flat Y1 and Y2 cover the "
                "folds, the alluvium fills the valley, and the red surface is the fault.",
            ],
        },
    },
    {
        "visual": {"type": "two", "left": "viewer_cut.png", "right": "viewer_cut_r.png", "crop": [320, 120, 1600, 800]},
        "zh_TW": {
            "title": "沿剖面線切開模型",
            "captions": ["A–A′，保留左側", "A–A′，保留右側"],
            "lines": [
                "在剖面切割選單選擇 A–A′ 與要保留的一側，模型會沿剖面線切開，切面就是地質剖面。",
                "可以看到背斜的兩翼、斷層兩側的錯移，以及上方的不整合與沖積層。",
            ],
        },
        "en": {
            "title": "Cut the model along the section",
            "captions": ["A–A′, left side kept", "A–A′, right side kept"],
            "lines": [
                "In the section cut list, choose A–A prime and the side to keep: the model is cut along the section line, "
                "and the cut face is the geological section.",
                "You can see both limbs of the anticline, the offset across the fault, and the unconformity and the "
                "alluvium above.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "layout_0.png", "wide": True, "trim": True},
        "zh_TW": {
            "title": "地質剖面 A–A′（列印版面）",
            "lines": [
                "每一條剖面線都有自己的 QGIS 專案與列印版面，可以直接輸出 PDF。X 是由剖面起點起算的距離，Y 是高程。",
                ("剖面中可以看到 M2 到 M5 的背斜，斷層 F1 的位置，以及覆蓋在上方的 Y1、Y2 和河谷中的 Qa。",
                 "剖面中可以看到 M 2 到 M 5 的背斜，斷層 F 1 的位置，以及覆蓋在上方的 Y 1、Y 2、和河谷中的 Q a。"),
                ("最老的 M2 以下沒有資料，所以不繪製；沒有資料支持的地層接觸，也不會畫在剖面上。",
                 "最老的 M 2 以下沒有資料，所以不繪製；沒有資料支持的地層接觸，也不會畫在剖面上。"),
            ],
        },
        "en": {
            "title": "Section A–A′ (print layout)",
            "lines": [
                "Every section line gets its own QGIS project and print layout, ready to export to PDF. X is the "
                "distance from the start of the section, and Y is the elevation.",
                "The section shows the anticline in M2 to M5, the fault F1, and Y1, Y2 on top, with Qa in the valley.",
                "Below the oldest unit, M2, there is no data, so nothing is drawn; contacts not supported by any data "
                "are not drawn either.",
            ],
        },
    },
    {
        "visual": {"type": "image", "src": "viewer_iso.png", "files": True},
        "zh_TW": {
            "title": "輸出成果：同一資料夾",
            "lines": [
                ("所有成果都輸出到同一個資料夾：GeoPackage、3D 檢視器、DXF 與 OBJ 等 3D CAD 檔案，以及剖面專案。",
                 "所有成果都輸出到同一個資料夾：Geo Package、3D 檢視器、D X F 與 O B J 等 3D CAD 檔案，以及剖面專案。"),
                "原本的專案不會被更動。",
            ],
        },
        "en": {
            "title": "Outputs: one folder",
            "lines": [
                "Everything goes to one folder: the GeoPackage, the 3D viewer, 3D CAD files such as DXF and OBJ, and the "
                "section projects.",
                "Your current project is not changed.",
            ],
        },
    },
    {
        "visual": {"type": "recap"},
        "zh_TW": {
            "title": "重點回顧",
            "steps": ["先檢核點位：確認後才套用建議", "填好接觸類型 C／U／I，不整合點可自動擬合位態",
                      "預判線疊在地質圖或航照上對照編修", "地質圖看 qa 欄位與未閉合端點", "3D 模型與剖面：一個資料夾全部輸出"],
            "lines": [
                "最後回顧重點。追蹤之前先檢核點位，逐筆確認後再套用建議。",
                "界線點要填好接觸類型，不整合點可以由外掛自動擬合位態。",
                "預判線要對照編修；地質圖要看 qa 欄位與未閉合端點；最後就能一次輸出 3D 模型與地質剖面。",
            ],
        },
        "en": {
            "title": "Recap",
            "steps": ["Check the points; confirm before applying", "Fill in contact types C / U / I; fit unconformities",
                      "Compare and edit the predicted lines", "Read qa and open ends in the map",
                      "3D model and sections in one folder"],
            "lines": [
                "To recap: check the points before tracing, and confirm each suggestion before applying it.",
                "Fill in the contact types; the plugin fits the attitude of unconformity points.",
                "Compare and edit the predicted lines, read the qa field and the open ends of the map, and get the 3D "
                "model and the sections in one run.",
            ],
        },
    },
    {
        "visual": {"type": "two", "left": "help.png", "right": "menu_lang.png", "right_scale": 2.6, "ratio": 0.68},
        "zh_TW": {
            "title": "說明文件與語言",
            "captions": ["繪製原理與操作說明", "語言選單"],
            "lines": [
                "選單中的「繪製原理與操作說明」有完整的圖文說明，包含每一項檢核的意義；也可以在語言選單切換介面語言。",
            ],
        },
        "en": {
            "title": "Guide and language",
            "captions": ["Principle and user guide", "Language menu"],
            "lines": [
                "Principle and user guide opens the complete illustrated guide, including what every check means, and "
                "the Language menu switches the interface language.",
            ],
        },
    },
    {
        "visual": {"type": "end"},
        "zh_TW": {
            "title": "謝謝收看",
            "lines": [
                "地層邊界自動追蹤已上架 QGIS 官方外掛庫，原始碼公開在 GitHub。",
                "歡迎用自己的資料試試看，也歡迎回報問題與建議。謝謝收看！",
            ],
        },
        "en": {
            "title": "Thanks for watching",
            "lines": [
                "AutoTrace Stratigraphic Boundary is in the official QGIS plugin repository, and the source code is on "
                "GitHub.",
                "Try it with your own data, and feel free to report issues and ideas. Thanks for watching!",
            ],
        },
    },
]
