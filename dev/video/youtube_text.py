# -*- coding: utf-8 -*-
"""YouTube title / description texts (chapters are added by build.py)."""

DESC = {
    "zh_TW": {
        "title": "地層邊界自動追蹤 QGIS 外掛｜由露頭位態與 DEM 自動預判地層界線、產生地質圖與 3D 地質模型（功能介紹與操作）",
        "body": (
            "「地層邊界自動追蹤（AutoTrace Stratigraphic Boundary）」是一個 QGIS 外掛，最大的特色是地層邊界的自動追蹤預判：\n"
            "依據地層邊界露頭點的傾角、傾向與數值地形（DEM），以構造等高線原理自動繪製地層邊界預判線；"
            "預判線由點往兩側延伸、遇斷層即停止並接於斷層，上下層代號相同的點位自動相接。\n\n"
            "影片內容：功能特色 → 安裝 → 下載範例 → 四個步驟的逐步操作\n"
            "① 繪製地層邊界預判線　② 編修預判線　③ 產生地質圖　④ 產生 3D 地質模型與地質剖面"
            "（GeoPackage、3D 檢視器、DXF／OBJ／STL、各剖面獨立的 QGIS 專案與列印版面、剖面切割）\n\n"
            "✔ 支援 QGIS 3.22 以上與 QGIS 4\n✔ 內附範例 case（斜移斷層錯開傾沒褶皺）\n"
            "✔ 介面與說明：繁體中文、简体中文、English、日本語\n\n"
            "安裝：QGIS ▸ 外掛 ▸ 管理並安裝外掛 ▸ 搜尋「AutoTrace Stratigraphic Boundary」\n"
            "QGIS 外掛庫：https://plugins.qgis.org/\n"
            "原始碼：https://github.com/yoshihuang/AutoTraceStratigraphicBoundary\n"
            "問題回報：https://github.com/yoshihuang/AutoTraceStratigraphicBoundary/issues\n"
        ),
        "chapters": "章節",
        "tags": "#QGIS #地質圖 #構造地質 #3D地質模型 #地質剖面 #GIS #DEM #構造等高線",
    },
    "en": {
        "title": "AutoTrace Stratigraphic Boundary – QGIS plugin: auto-trace geological boundaries, build the map and a 3D model",
        "body": (
            "AutoTrace Stratigraphic Boundary is a QGIS plugin whose key feature is automatic tracing of stratigraphic "
            "boundaries: from outcrop dip / dip direction and a DEM it predicts where boundaries crop out "
            "(structure-contour method). Lines grow from the points to both sides, stop on faults, and points of the "
            "same boundary are joined end to end.\n\n"
            "In this video: features → installation → sample download → step-by-step operation\n"
            "1 Trace predicted boundary lines  2 Edit the lines  3 Build the geological map  "
            "4 Build the 3D geological model and sections (GeoPackage, 3D viewer, DXF / OBJ / STL, one QGIS project "
            "with print layout per section, section cut)\n\n"
            "✔ QGIS 3.22+ and QGIS 4\n✔ Sample project “case” included (oblique-slip fault displacing a plunging fold)\n"
            "✔ Interface and guide in English, 繁體中文, 简体中文, 日本語\n\n"
            "Install: QGIS ▸ Plugins ▸ Manage and Install Plugins ▸ search “AutoTrace Stratigraphic Boundary”\n"
            "QGIS plugin repository: https://plugins.qgis.org/\n"
            "Source code: https://github.com/yoshihuang/AutoTraceStratigraphicBoundary\n"
            "Issues: https://github.com/yoshihuang/AutoTraceStratigraphicBoundary/issues\n"
        ),
        "chapters": "Chapters",
        "tags": "#QGIS #geology #structuralgeology #3Dgeologicalmodel #geologicalmapping #crosssection #DEM",
    },
}
