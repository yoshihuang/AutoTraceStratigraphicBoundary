# -*- coding: utf-8 -*-
"""Lightweight multi-language support.

Language resolution:
  1. plugin setting  ``AutoTraceStratBoundary/language``  (en / zh_TW / zh_CN / ja)
  2. "auto" (default) -> the QGIS user-interface locale
  3. fallback English

To add a language: add its code to LANGUAGES, add a column to every entry
of STRINGS and add ``help/<code>/index.html``.
"""
from qgis.core import QgsApplication, QgsSettings
from qgis.PyQt.QtCore import QLocale

SETTINGS_KEY = "AutoTraceStratBoundary/language"

LANGUAGES = [
    ("en", "English"),
    ("zh_TW", "繁體中文"),
    ("zh_CN", "简体中文"),
    ("ja", "日本語"),
]
_CODES = [c for c, _ in LANGUAGES]


def _from_locale(loc):
    loc = (loc or "").replace("-", "_")
    low = loc.lower()
    if low.startswith("zh"):
        if any(t in low for t in ("tw", "hk", "mo", "hant")):
            return "zh_TW"
        return "zh_CN"
    if low.startswith("ja"):
        return "ja"
    return "en"


def qgis_language():
    """Language of the QGIS user interface.

    QgsApplication.locale() only returns the language part ("zh"), which
    cannot tell Traditional from Simplified Chinese, so the full locale is
    taken from the QGIS override setting or the system locale first.
    """
    s = QgsSettings()
    override = str(s.value("locale/overrideFlag", False)).lower() in ("true", "1")
    candidates = []
    if override:
        candidates.append(s.value("locale/userLocale", "") or "")
    candidates.append(QLocale.system().name())
    candidates.append(QgsApplication.locale() or "")
    app_lang = candidates[-1].split("_")[0].lower()
    for loc in candidates:
        if not loc:
            continue
        # the system locale only counts if it has the same language as the UI
        if app_lang and loc.split("_")[0].lower() != app_lang:
            continue
        return _from_locale(loc)
    return _from_locale(candidates[-1])


def preferred_setting():
    v = QgsSettings().value(SETTINGS_KEY, "auto")
    return v if v in _CODES else "auto"


def set_preferred(code):
    QgsSettings().setValue(SETTINGS_KEY, code if code in _CODES else "auto")


def current_language():
    pref = preferred_setting()
    return qgis_language() if pref == "auto" else pref


def tr(key, **kw):
    entry = STRINGS.get(key)
    if entry is None:
        return key
    text = entry.get(current_language()) or entry.get("en") or key
    return text.format(**kw) if kw else text


# fmt: off
STRINGS = {
    # ---------------------------------------------------------------- plugin / menu
    "plugin_name": {
        "en": "AutoTrace Stratigraphic Boundary", "zh_TW": "地層邊界自動追蹤",
        "zh_CN": "地层边界自动追踪", "ja": "地層境界自動トレース"},
    "provider_name": {
        "en": "AutoTrace Strat Boundary", "zh_TW": "地層邊界自動追蹤",
        "zh_CN": "地层边界自动追踪", "ja": "地層境界自動トレース"},
    "group_name": {
        "en": "Geological mapping", "zh_TW": "地質圖繪製",
        "zh_CN": "地质图绘制", "ja": "地質図作成"},
    "act_trace": {
        "en": "Trace predicted boundary lines…", "zh_TW": "繪製地層邊界預判線…",
        "zh_CN": "绘制地层边界预判线…", "ja": "地層境界予測線を作成…"},
    "act_geology": {
        "en": "Build geological map…", "zh_TW": "產生地質圖…",
        "zh_CN": "生成地质图…", "ja": "地質図を作成…"},
    "act_sample": {
        "en": "Download sample project and data…", "zh_TW": "下載範例專案與資料…",
        "zh_CN": "下载示例工程与数据…", "ja": "サンプルプロジェクトとデータをダウンロード…"},
    "act_help": {
        "en": "Principle and user guide", "zh_TW": "繪製原理與操作說明",
        "zh_CN": "绘制原理与操作说明", "ja": "作図原理と操作説明"},
    "act_language": {
        "en": "Language", "zh_TW": "語言 Language", "zh_CN": "语言 Language", "ja": "言語 Language"},
    "lang_auto": {
        "en": "Follow QGIS", "zh_TW": "跟隨 QGIS", "zh_CN": "跟随 QGIS", "ja": "QGIS に従う"},

    # ---------------------------------------------------------------- sample data
    "sample_choose_dir": {
        "en": "Choose a folder for the sample project", "zh_TW": "選擇範例專案的存放資料夾",
        "zh_CN": "选择示例工程的存放文件夹", "ja": "サンプルプロジェクトの保存先フォルダを選択"},
    "sample_exists": {
        "en": "The folder already exists:\n{path}\n\nOverwrite its files?",
        "zh_TW": "資料夾已存在：\n{path}\n\n要覆蓋其中的檔案嗎？",
        "zh_CN": "文件夹已存在：\n{path}\n\n要覆盖其中的文件吗？",
        "ja": "フォルダは既に存在します：\n{path}\n\nファイルを上書きしますか？"},
    "sample_pick": {
        "en": "Sample data saved to:\n{path}\n\ncase.qgz: fault and fold; c21/c21.qgz: angular unconformity "
              "and outliers; c22/c22.qgz: folds and a fault below an unconformity.\nOpen which project?",
        "zh_TW": "範例資料已儲存至：\n{path}\n\ncase.qgz：斷層與褶皺；c21/c21.qgz：角度不整合與外露層；c22/c22.qgz：不整合下的褶皺與斷層。\n要開啟哪一個專案？",
        "zh_CN": "示例数据已保存至：\n{path}\n\ncase.qgz：断层与褶皱；c21/c21.qgz：角度不整合与外露层；c22/c22.qgz：不整合下的褶皱与断层。\n要打开哪一个工程？",
        "ja": "サンプルデータを保存しました：\n{path}\n\ncase.qgz：断層と褶曲、c21/c21.qgz：傾斜不整合と外れ層、c22/c22.qgz：不整合下の褶曲と断層。\nどのプロジェクトを開きますか？"},
    "sample_done": {
        "en": "Sample data saved to:\n{path}\n\nOpen the sample project now?",
        "zh_TW": "範例資料已儲存至：\n{path}\n\n現在開啟範例專案嗎？",
        "zh_CN": "示例数据已保存至：\n{path}\n\n现在打开示例工程吗？",
        "ja": "サンプルデータを保存しました：\n{path}\n\n今すぐサンプルプロジェクトを開きますか？"},
    "sample_error": {
        "en": "Could not save the sample data:\n{err}", "zh_TW": "無法儲存範例資料：\n{err}",
        "zh_CN": "无法保存示例数据：\n{err}", "ja": "サンプルデータを保存できませんでした：\n{err}"},

    # ---------------------------------------------------------------- help dialog
    "help_title": {
        "en": "Principle and user guide", "zh_TW": "繪製原理與操作說明",
        "zh_CN": "绘制原理与操作说明", "ja": "作図原理と操作説明"},
    "help_browser": {
        "en": "Open in web browser", "zh_TW": "以瀏覽器開啟", "zh_CN": "用浏览器打开", "ja": "ブラウザで開く"},
    "close": {"en": "Close", "zh_TW": "關閉", "zh_CN": "关闭", "ja": "閉じる"},

    # ---------------------------------------------------------------- trace algorithm
    "alg_trace": {
        "en": "Trace predicted stratigraphic boundaries", "zh_TW": "繪製地層邊界預判線",
        "zh_CN": "绘制地层边界预判线", "ja": "地層境界予測線の作成"},
    "p_points": {
        "en": "Boundary outcrop points (e.g. Stratigraphic_Boundary)",
        "zh_TW": "地層邊界露頭點位圖層（如 Stratigraphic_Boundary）",
        "zh_CN": "地层边界露头点位图层（如 Stratigraphic_Boundary）",
        "ja": "地層境界露頭点レイヤ（例：Stratigraphic_Boundary）"},
    "p_dip": {"en": "Dip field", "zh_TW": "傾角欄位", "zh_CN": "倾角字段", "ja": "傾斜フィールド"},
    "p_azimuth": {
        "en": "Dip direction (or strike) field", "zh_TW": "傾向（或走向）欄位",
        "zh_CN": "倾向（或走向）字段", "ja": "傾斜方位（または走向）フィールド"},
    "p_azimuth_type": {
        "en": "Azimuth field contains", "zh_TW": "方位欄位內容", "zh_CN": "方位字段内容", "ja": "方位フィールドの内容"},
    "opt_dipdir": {"en": "Dip direction", "zh_TW": "傾向", "zh_CN": "倾向", "ja": "傾斜方位"},
    "opt_strike": {
        "en": "Strike (right-hand rule)", "zh_TW": "走向（右手定則）",
        "zh_CN": "走向（右手定则）", "ja": "走向（右手則）"},
    "p_upper": {
        "en": "Upper unit code field", "zh_TW": "上層地層代號欄位",
        "zh_CN": "上层地层代号字段", "ja": "上位層コードフィールド"},
    "p_lower": {
        "en": "Lower unit code field", "zh_TW": "下層地層代號欄位",
        "zh_CN": "下层地层代号字段", "ja": "下位層コードフィールド"},
    "p_overturned": {
        "en": "Overturned flag field (optional, 1 = overturned)", "zh_TW": "倒轉層欄位（選填，1 = 倒轉）",
        "zh_CN": "倒转层字段（可选，1 = 倒转）", "ja": "逆転フラグフィールド（任意、1 = 逆転）"},
    "p_contact": {
        "en": "Contact type field (optional: C conformable / U overlap unconformity / I inset unconformity)",
        "zh_TW": "接觸類型欄位（選填：C 整合／U 覆蓋不整合／I 嵌入不整合）",
        "zh_CN": "接触类型字段（可选：C 整合／U 覆盖不整合／I 嵌入不整合）",
        "ja": "接触タイプフィールド（任意：C 整合／U 被覆不整合／I 嵌入不整合）"},
    "p_fit": {
        "en": "Fit the attitude of unconformity points with no dip (empty or 0) from neighbouring points",
        "zh_TW": "不整合點位無傾角（空白或 0）時，由鄰近點位高程自動擬合傾角與傾向",
        "zh_CN": "不整合点位无倾角（空白或 0）时，由邻近点位高程自动拟合倾角与倾向",
        "ja": "傾斜のない（空欄または 0）不整合点は、近傍点の標高から姿勢を自動フィット"},
    "msg_point_same_unit": {
        "en": "Point {fid} skipped: upper and lower unit are the same ({unit}).",
        "zh_TW": "點位 {fid} 略過：上層與下層代號相同（{unit}）。",
        "zh_CN": "点位 {fid} 略过：上层与下层代号相同（{unit}）。",
        "ja": "点 {fid} をスキップ：上位層と下位層が同じです（{unit}）。"},
    "msg_contacts": {
        "en": "Points: {c} conformable, {u} overlap unconformity, {i} inset unconformity.",
        "zh_TW": "點位：整合 {c} 個、覆蓋不整合 {u} 個、嵌入不整合 {i} 個。",
        "zh_CN": "点位：整合 {c} 个、覆盖不整合 {u} 个、嵌入不整合 {i} 个。",
        "ja": "点：整合 {c}、被覆不整合 {u}、嵌入不整合 {i}。"},
    "p_dem": {"en": "Topography DEM", "zh_TW": "地形 DEM", "zh_CN": "地形 DEM", "ja": "地形 DEM"},
    "p_band": {"en": "DEM band", "zh_TW": "DEM 波段", "zh_CN": "DEM 波段", "ja": "DEM バンド"},
    "p_faults": {
        "en": "Faults / structural lines (optional)", "zh_TW": "斷層／構造線（選填）",
        "zh_CN": "断层／构造线（可选）", "ja": "断層・構造線（任意）"},
    "p_method": {"en": "Method", "zh_TW": "方法", "zh_CN": "方法", "ja": "手法"},
    "opt_blend": {
        "en": "Join points of the same boundary (blended planes)",
        "zh_TW": "同一邊界的點位相接（混合層面）",
        "zh_CN": "同一边界的点位相接（混合层面）",
        "ja": "同じ境界の点をつなぐ（平面の混合）"},
    "opt_individual": {
        "en": "Each point on its own plane", "zh_TW": "各點位獨立（單一層面）",
        "zh_CN": "各点位独立（单一层面）", "ja": "各点を個別の平面で"},
    "p_power": {
        "en": "Blending power (inverse-distance exponent)", "zh_TW": "混合權重次方（反距離指數）",
        "zh_CN": "混合权重次方（反距离指数）", "ja": "混合の重み指数（逆距離のべき）"},
    "p_maxdist": {
        "en": "Maximum extension from the points (0 = unlimited)", "zh_TW": "由點位最大延伸距離（0 = 不限）",
        "zh_CN": "由点位最大延伸距离（0 = 不限）", "ja": "点からの最大延長距離（0 = 無制限）"},
    "p_gap": {
        "en": "Join loose ends of the same boundary closer than (0 = off)",
        "zh_TW": "同一邊界線段端點相接的最大間距（0 = 不相接）",
        "zh_CN": "同一边界线段端点相接的最大间距（0 = 不相接）",
        "ja": "同じ境界の端点を接続する最大間隔（0 = 接続しない）"},
    "p_keepall": {
        "en": "Keep branches that pass no outcrop point", "zh_TW": "保留未通過露頭點的分支",
        "zh_CN": "保留未通过露头点的分支", "ja": "露頭点を通らない分岐も残す"},
    "p_minlen": {"en": "Minimum line length", "zh_TW": "最短線長", "zh_CN": "最短线长", "ja": "最小線長"},
    "p_out_lines": {
        "en": "Predicted boundary lines", "zh_TW": "地層邊界預判線",
        "zh_CN": "地层边界预判线", "ja": "地層境界予測線"},
    "msg_geographic": {
        "en": "The DEM uses a geographic CRS. Use a projected CRS in metres.",
        "zh_TW": "DEM 為地理座標系統，請改用以公尺為單位的投影座標系統。",
        "zh_CN": "DEM 为地理坐标系，请改用以米为单位的投影坐标系。",
        "ja": "DEM が地理座標系です。メートル単位の投影座標系を使用してください。"},
    "msg_dem_file": {
        "en": "The DEM must be a GDAL raster file.", "zh_TW": "DEM 必須是 GDAL 可讀取的網格檔。",
        "zh_CN": "DEM 必须是 GDAL 可读取的栅格文件。", "ja": "DEM は GDAL で読めるラスタファイルである必要があります。"},
    "msg_point_skipped": {
        "en": "Point {fid} skipped: missing dip / azimuth / unit codes.",
        "zh_TW": "點位 {fid} 略過：缺少傾角、方位或地層代號。",
        "zh_CN": "点位 {fid} 跳过：缺少倾角、方位或地层代号。",
        "ja": "点 {fid} をスキップ：傾斜・方位・地層コードが不足しています。"},
    "msg_traced": {
        "en": "{n} predicted boundary lines created.", "zh_TW": "已產生 {n} 條地層邊界預判線。",
        "zh_CN": "已生成 {n} 条地层边界预判线。", "ja": "{n} 本の地層境界予測線を作成しました。"},

    # ---------------------------------------------------------------- geology algorithm
    "alg_geology": {
        "en": "Build geological map from boundaries and faults", "zh_TW": "由地層邊界線與斷層產生地質圖",
        "zh_CN": "由地层边界线与断层生成地质图", "ja": "地層境界線と断層から地質図を作成"},
    "g_bnd": {
        "en": "Boundary lines (edited predictions)", "zh_TW": "地層邊界線（編修後的預判線）",
        "zh_CN": "地层边界线（编辑后的预判线）", "ja": "地層境界線（編集後の予測線）"},
    "g_side": {
        "en": "Upper-unit side field (L / R, optional)", "zh_TW": "上層所在側欄位（L／R，選填）",
        "zh_CN": "上层所在侧字段（L／R，可选）", "ja": "上位層の側フィールド（L／R、任意）"},
    "g_extent": {
        "en": "Map extent (empty = extent of the lines)", "zh_TW": "圖幅範圍（空白 = 線段範圍）",
        "zh_CN": "图幅范围（空白 = 线段范围）", "ja": "図郭範囲（空欄 = 線の範囲）"},
    "g_unitpts": {
        "en": "Unit sample points (optional, e.g. bedding)", "zh_TW": "地層代號點位（選填，如 bedding）",
        "zh_CN": "地层代号点位（可选，如 bedding）", "ja": "地層コード点（任意、例：bedding）"},
    "g_unitfield": {
        "en": "Unit code field of the sample points", "zh_TW": "點位的地層代號欄位",
        "zh_CN": "点位的地层代号字段", "ja": "点の地層コードフィールド"},
    "g_template": {
        "en": "Unit attribute / style template (optional, e.g. an old geology layer)",
        "zh_TW": "地層屬性與樣式範本（選填，如原有 geology 圖層）",
        "zh_CN": "地层属性与样式模板（可选，如原有 geology 图层）",
        "ja": "地層属性・スタイルのテンプレート（任意、例：既存の geology）"},
    "g_template_field": {
        "en": "Unit code field of the template", "zh_TW": "範本的地層代號欄位",
        "zh_CN": "模板的地层代号字段", "ja": "テンプレートの地層コードフィールド"},
    "g_msg_template_own": {
        "en": "Template is a map made by this tool (field qa): only unit names, thicknesses (thick_m) and the style are "
              "taken from it; strat_order, series and kind are derived from the lines",
        "zh_TW": "範本為本工具產生的地質圖（含 qa 欄位）：只沿用地層名稱、厚度（thick_m）與樣式；層序、系列、類別由界線重新推求",
        "zh_CN": "模板为本工具生成的地质图（含 qa 字段）：只沿用地层名称、厚度（thick_m）与样式；层序、系列、类别由界线重新推求",
        "ja": "テンプレートは本ツールで作成した地質図（qa フィールドあり）：地層名・層厚（thick_m）・スタイルのみ引き継ぎ、"
              "層序・系列・種類は境界線から求め直します"},
    "p_folds": {
        "en": "Fold axial traces (optional): each limb gets its own structure contours, meeting at the axial trace",
        "zh_TW": "褶皺軸跡（選填）：兩翼各自建立構造等高線，於軸跡相接",
        "zh_CN": "褶皱轴迹（可选）：两翼各自建立构造等高线，于轴迹相接",
        "ja": "褶曲軸跡（任意）：翼ごとに構造等高線を作り、軸跡で接続"},
    "p_derive": {
        "en": "Derive missing boundaries from the unit thickness and the fault throw (structure contours)",
        "zh_TW": "以地層厚度與斷層落差推求缺少的界線（構造等高線法）",
        "zh_CN": "以地层厚度与断层落差推求缺少的界线（构造等高线法）",
        "ja": "層厚と断層の落差から不足する境界を求める（構造等高線法）"},
    "p_thick_layer": {
        "en": "Unit thicknesses (optional, polygon layer with thick_m, e.g. an earlier geology map)",
        "zh_TW": "地層厚度（選填，含 thick_m 的面圖層，如先前的地質圖）",
        "zh_CN": "地层厚度（可选，含 thick_m 的面图层，如先前的地质图）",
        "ja": "層厚（任意、thick_m を持つポリゴン、例：以前の地質図）"},
    "p_thick_unit": {"en": "Unit code field (thicknesses)", "zh_TW": "地層代號欄位（厚度）",
                     "zh_CN": "地层代号字段（厚度）", "ja": "地層コードフィールド（層厚）"},
    "p_thick_field": {"en": "Thickness field (m)", "zh_TW": "厚度欄位（m）", "zh_CN": "厚度字段（m）",
                      "ja": "層厚フィールド（m）"},
    "p_out_subcrop": {
        "en": "Subcrop lines (boundaries on the surface of overlap unconformities)",
        "zh_TW": "潛露線（覆蓋不整合面下的地層界線）", "zh_CN": "潜露线（覆盖不整合面下的地层界线）",
        "ja": "サブクロップ線（被覆不整合面上の地層境界）"},
    "g_attitudes": {
        "en": "Attitude points for the thicknesses (optional; e.g. the boundary points used for tracing)",
        "zh_TW": "計算厚度用的位態點（選填，如追蹤用的界線點）",
        "zh_CN": "计算厚度用的产状点（可选，如追踪用的界线点）",
        "ja": "層厚計算用の姿勢点（任意、例：追跡に使った境界点）"},
    "g_att_dip": {"en": "Dip field", "zh_TW": "傾角欄位", "zh_CN": "倾角字段", "ja": "傾斜フィールド"},
    "g_att_dir": {"en": "Dip direction field", "zh_TW": "傾向欄位", "zh_CN": "倾向字段", "ja": "傾斜方位フィールド"},
    "g_dem": {"en": "DEM (for the thicknesses)", "zh_TW": "DEM（計算厚度用）", "zh_CN": "DEM（计算厚度用）",
              "ja": "DEM（層厚計算用）"},
    "g_thick_overwrite": {
        "en": "Overwrite thick_m with the computed thicknesses (else only empty values are filled)",
        "zh_TW": "以計算的厚度覆寫 thick_m（否則只填入空值）", "zh_CN": "以计算的厚度覆写 thick_m（否则只填入空值）",
        "ja": "計算した層厚で thick_m を上書き（オフなら空欄のみ）"},
    "g_msg_thick": {
        "en": "Unit thicknesses from the top and base boundaries and the attitudes (TT = VT cos dip): {t}",
        "zh_TW": "由上下界線與位態計算的地層真厚度（TT = VT cos 傾角）：{t}",
        "zh_CN": "由上下界线与产状计算的地层真厚度（TT = VT cos 倾角）：{t}",
        "ja": "上下境界と姿勢から求めた層厚（TT = VT cos 傾斜）：{t}"},
    "g_snap": {
        "en": "Snapping tolerance for line ends", "zh_TW": "線段端點接合容許距離",
        "zh_CN": "线段端点接合容许距离", "ja": "線端のスナップ許容距離"},
    "g_minarea": {
        "en": "Merge unassigned slivers smaller than (area)", "zh_TW": "併入鄰區的未判定碎片面積上限",
        "zh_CN": "并入邻区的未判定碎片面积上限", "ja": "隣接区域に統合する未判定の小片の面積上限"},
    "g_dissolve": {
        "en": "Dissolve polygons by unit", "zh_TW": "依地層合併多邊形",
        "zh_CN": "按地层合并多边形", "ja": "地層ごとにポリゴンを統合"},
    "g_out": {"en": "Geology", "zh_TW": "地質圖 geology", "zh_CN": "地质图 geology", "ja": "地質図 geology"},
    "g_out_dangles": {
        "en": "Unclosed boundary ends (check)", "zh_TW": "未閉合端點（檢核用）",
        "zh_CN": "未闭合端点（检核用）", "ja": "閉じていない境界端点（チェック用）"},
    "msg_no_extent": {
        "en": "Cannot determine the map extent.", "zh_TW": "無法決定圖幅範圍。",
        "zh_CN": "无法确定图幅范围。", "ja": "図郭範囲を決定できません。"},
    "msg_built": {
        "en": "{n} geology polygons created ({u} unassigned, {d} unclosed ends).",
        "zh_TW": "已產生 {n} 個地質區（未判定 {u} 個，未閉合端點 {d} 個）。",
        "zh_CN": "已生成 {n} 个地质区（未判定 {u} 个，未闭合端点 {d} 个）。",
        "ja": "{n} 個の地質区を作成しました（未判定 {u}、未閉合端点 {d}）。"},

    # ---------------------------------------------------------------- algorithm help
    "help_trace": {
        "en": (
            "<p>Predicts where each stratigraphic boundary crops out, by the <b>structure-contour method</b>: "
            "the boundary plane through each outcrop point (dip, dip direction, DEM elevation) is intersected "
            "with the topography and the line is followed to both sides of the point.</p>"
            "<ul><li>Points with the same upper and lower unit codes in the same fault block are joined into one "
            "line (blended planes).</li>"
            "<li>Lines stop on faults and end on the fault line.</li>"
            "<li>The output is a temporary layer: edit it, then save it.</li></ul>"
            "<p>Field <i>upper_side</i> (L/R) records on which side of the line, looking along it, the upper unit "
            "crops out. It is used by <i>Build geological map</i>.</p>"
            "<p><b>Contact type</b> (field <i>contact</i>): <b>C</b> conformable bedding; <b>U</b> overlap "
            "unconformity (younger unit above the surface, e.g. a terrace cover); <b>I</b> inset (cut-and-fill) "
            "unconformity (younger unit fills a valley and lies on the lower ground, e.g. alluvium, lower "
            "terraces). Always enter the true upper (younger) and lower (older) units. Lines are drawn in the order "
            "I, U, C; a later line is cut where it meets an earlier unconformity, and the part inside the younger "
            "unit is removed. Unconformity points of the same upper unit form one surface; with no dip "
            "(empty or 0) the dip is fitted to the elevations of neighbouring points.</p>"),
        "zh_TW": (
            "<p>依<b>構造等高線原理</b>預測地層邊界的露頭位置：以露頭點的傾角、傾向及 DEM 高程建立地層面，"
            "求地層面與地形面的交線，並由點位往兩側延伸。</p>"
            "<ul><li>同一斷塊內、上層與下層代號相同的點位，以混合層面連成同一條線（端點相接）。</li>"
            "<li>預判線遇到斷層即停止，並終止於斷層線上。</li>"
            "<li>輸出為暫存圖層，請編修後另存。</li></ul>"
            "<p>欄位 <i>upper_side</i>（L／R）記錄沿線前進方向時上層位於左側或右側，供「產生地質圖」使用。</p>"
            "<p><b>接觸類型</b>（欄位 <i>contact</i>）：<b>C</b> 整合（一般層面）；<b>U</b> 覆蓋不整合"
            "（新地層在不整合面之上，如台地堆積覆蓋）；<b>I</b> 嵌入不整合（切填，新地層填在谷中、位於較低處，"
            "如沖積層、低位階地）。上、下層一律填真實的新、舊地層。繪製順序為 I → U → C；"
            "後繪製的界線遇到先前的不整合界線即截斷，並刪除落在新地層範圍內的部分。"
            "同一上層的不整合點位視為同一個面；傾角空白或 0 時，由鄰近點位的高程自動擬合傾角與傾向。</p>"),
        "zh_CN": (
            "<p>依<b>构造等高线原理</b>预测地层边界的露头位置：以露头点的倾角、倾向及 DEM 高程建立地层面，"
            "求地层面与地形面的交线，并由点位往两侧延伸。</p>"
            "<ul><li>同一断块内、上层与下层代号相同的点位，以混合层面连成同一条线（端点相接）。</li>"
            "<li>预判线遇到断层即停止，并终止于断层线上。</li>"
            "<li>输出为临时图层，请编辑后另存。</li></ul>"
            "<p>字段 <i>upper_side</i>（L／R）记录沿线前进方向时上层位于左侧或右侧，供“生成地质图”使用。</p>"
            "<p><b>接触类型</b>（字段 <i>contact</i>）：<b>C</b> 整合（一般层面）；<b>U</b> 覆盖不整合"
            "（新地层在不整合面之上，如台地堆积覆盖）；<b>I</b> 嵌入不整合（切填，新地层填在谷中、位于较低处，"
            "如冲积层、低位阶地）。上、下层一律填真实的新、老地层。绘制顺序为 I → U → C；"
            "后绘制的界线遇到先前的不整合界线即截断，并删除落在新地层范围内的部分。"
            "同一上层的不整合点位视为同一个面；倾角空白或 0 时，由邻近点位的高程自动拟合倾角与倾向。</p>"),
        "ja": (
            "<p><b>構造等高線法</b>で地層境界の露頭位置を予測します。露頭点の傾斜・傾斜方位と DEM 標高から"
            "境界面を作り、地形面との交線を点の両側へ追跡します。</p>"
            "<ul><li>同じ断層ブロック内で上位・下位コードが同じ点は、平面の混合により 1 本の線でつながります。</li>"
            "<li>予測線は断層で止まり、断層線上で終わります。</li>"
            "<li>出力は一時レイヤです。編集後に保存してください。</li></ul>"
            "<p><i>upper_side</i>（L／R）は線の進行方向に対して上位層が左右どちらにあるかを示し、"
            "「地質図を作成」で使われます。</p>"
            "<p><b>接触タイプ</b>（<i>contact</i>）：<b>C</b> 整合（通常の層理面）、<b>U</b> 被覆不整合"
            "（新しい地層が不整合面の上、例：段丘堆積物の被覆）、<b>I</b> 嵌入不整合（切り込み・埋積。"
            "新しい地層が谷を埋め低い所にある、例：沖積層、低位段丘）。上位・下位には実際の新旧を入力します。"
            "作図順は I → U → C で、後の線は先の不整合線で切られ、新しい地層側の部分は削除されます。"
            "同じ上位層の不整合点は 1 つの面とし、傾斜が空欄または 0 のときは近傍点の標高から姿勢をフィットします。</p>"),
    },
    "help_geology": {
        "en": (
            "<p>Builds a geological map (unit polygons) from your edited boundary lines and the faults.</p>"
            "<ol><li>Boundary lines, faults and the map frame are noded and turned into polygons. Line ends "
            "within the snapping tolerance of another line are joined.</li>"
            "<li>Each polygon gets the upper or lower unit code of the boundaries around it, using "
            "<i>upper_side</i> (L/R). Lines without it pass a known unit across to the other side.</li>"
            "<li>Optional unit sample points (e.g. bedding with unit_code) take priority.</li>"
            "<li>Field <i>qa</i>: ok / conflict / propagated / unassigned. Check the "
            "<i>unclosed ends</i> output for gaps.</li>"
            "<li>With the <i>contact</i> field, <i>strat_order</i> follows the true ages, units above an overlap "
            "unconformity (U) start a new <i>series</i>, and the younger unit of an inset unconformity (I) gets "
            "<i>kind</i> = fill (valley fill in the 3D model).</li></ol>"),
        "zh_TW": (
            "<p>由編修後的地層邊界線與斷層產生地質圖（地層多邊形）。</p>"
            "<ol><li>地層邊界線、斷層與圖框經節點化後組成多邊形；端點距其他線段在容許距離內者自動接合。</li>"
            "<li>依 <i>upper_side</i>（L／R）判定每個多邊形為邊界的上層或下層；沒有此欄位的線，"
            "則由已知鄰區跨越邊界推定另一側。</li>"
            "<li>可選用地層代號點位（如含 unit_code 的 bedding），其判定優先。</li>"
            "<li>欄位 <i>qa</i>：ok／conflict（判定衝突）／propagated（推定）／unassigned（未判定）。"
            "請以「未閉合端點」輸出檢查缺口。</li>"
            "<li>有 <i>contact</i> 欄位時，<i>strat_order</i> 依真實新舊排序；覆蓋不整合（U）之上的地層"
            "自成新的 <i>series</i>；嵌入不整合（I）的新地層 <i>kind</i> = fill（3D 模型中為河谷填充體）。</li></ol>"),
        "zh_CN": (
            "<p>由编辑后的地层边界线与断层生成地质图（地层多边形）。</p>"
            "<ol><li>地层边界线、断层与图框经节点化后组成多边形；端点距其他线段在容许距离内者自动接合。</li>"
            "<li>依 <i>upper_side</i>（L／R）判定每个多边形为边界的上层或下层；没有此字段的线，"
            "则由已知邻区跨越边界推定另一侧。</li>"
            "<li>可选用地层代号点位（如含 unit_code 的 bedding），其判定优先。</li>"
            "<li>字段 <i>qa</i>：ok／conflict（判定冲突）／propagated（推定）／unassigned（未判定）。"
            "请以“未闭合端点”输出检查缺口。</li>"
            "<li>有 <i>contact</i> 字段时，<i>strat_order</i> 依真实新老排序；覆盖不整合（U）之上的地层"
            "自成新的 <i>series</i>；嵌入不整合（I）的新地层 <i>kind</i> = fill（3D 模型中为河谷充填体）。</li></ol>"),
        "ja": (
            "<p>編集済みの地層境界線と断層から地質図（地層ポリゴン）を作成します。</p>"
            "<ol><li>境界線・断層・図郭をノード化してポリゴン化します。許容距離内の線端は自動で接続します。</li>"
            "<li><i>upper_side</i>（L／R）により各ポリゴンを上位層／下位層に割り当てます。"
            "この値がない線では、既知の隣接区域から反対側を推定します。</li>"
            "<li>地層コード点（unit_code を持つ bedding など）を指定すると優先されます。</li>"
            "<li><i>qa</i>：ok／conflict（矛盾）／propagated（推定）／unassigned（未判定）。"
            "「閉じていない境界端点」で隙間を確認してください。</li>"
            "<li><i>contact</i> がある場合、<i>strat_order</i> は実際の新旧順、被覆不整合（U）より上の地層は新しい "
            "<i>series</i>、嵌入不整合（I）の新しい地層は <i>kind</i> = fill（3D モデルでは谷埋め堆積体）になります。</li></ol>"),
    },
}
# fmt: on


from .i18n_model3d import STRINGS as _MODEL3D_STRINGS  # noqa: E402

STRINGS.update(_MODEL3D_STRINGS)
from .i18n_check import STRINGS as _CHECK_STRINGS  # noqa: E402

STRINGS.update(_CHECK_STRINGS)
