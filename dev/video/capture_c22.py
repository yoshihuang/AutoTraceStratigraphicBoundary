"""Capture the real plugin visuals for the c22 step-by-step tutorial (run with QGIS Python).

  python-qgis.bat dev/video/capture_c22.py <lang>     (lang = zh_TW | en)

Sample c22 (folds and a fault below an unconformity, alluvium in the valley), downloaded with the plugin's own
"Download sample" (data/case_sample.zip). For the point-check demonstration four typical data-entry errors are
put into the boundary points of the extracted copy (the narration says so); the check finds them, the fixes are
applied and the corrected points are traced.

Writes video/build/c22/assets/<lang>/*.png, *.json and video/build/c22/assets/geom.json
"""
import json
import os
import subprocess
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_SCALE_FACTOR"] = "2"
os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
LANG = sys.argv[1] if len(sys.argv) > 1 else "zh_TW"
BUILD = os.path.join(ROOT, "video", "build", "c22")
ASSETS = os.path.join(BUILD, "assets")
OUT = os.path.join(ASSETS, LANG)
os.makedirs(OUT, exist_ok=True)

from qgis.core import (  # noqa: E402
    QgsApplication, QgsCategorizedSymbolRenderer, QgsLayoutExporter, QgsMapRendererParallelJob, QgsMapSettings,
    QgsMarkerSymbol, QgsLineSymbol, QgsPalLayerSettings, QgsProject, QgsRectangle, QgsRendererCategory,
    QgsSingleSymbolRenderer, QgsTextFormat, QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import QSize, QTranslator  # noqa: E402
from qgis.PyQt.QtGui import QColor, QFont  # noqa: E402

app = QgsApplication([], True)
app.initQgis()
if LANG == "zh_TW":
    tr_ = QTranslator()
    tr_.load(os.path.join(QgsApplication.i18nPath(), "qgis_zh-Hant.qm"))
    app.installTranslator(tr_)
    from qgis.PyQt.QtCore import QLibraryInfo
    qt_tr = QTranslator()
    qt_tr.load("qtbase_zh_TW", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
    app.installTranslator(qt_tr)
    app.setFont(QFont("Microsoft JhengHei", 9))
else:
    app.setFont(QFont("Segoe UI", 9))
sys.path.append(os.path.join(QgsApplication.pkgDataPath(), "python", "plugins"))
from processing.core.Processing import Processing  # noqa: E402

Processing.initialize()
import processing  # noqa: E402
import processing.tools.general as pg  # noqa: E402
from qgis.gui import QgsMapCanvas, QgsMessageBar  # noqa: E402
from qgis.PyQt.QtWidgets import QInputDialog, QMainWindow, QMenu  # noqa: E402

from autotrace_strat_boundary import i18n  # noqa: E402

i18n.set_preferred(LANG)
import autotrace_strat_boundary as pkg  # noqa: E402
from autotrace_strat_boundary.i18n import tr  # noqa: E402
from autotrace_strat_boundary.sample_data import extract_sample_projects, sample_root_name  # noqa: E402


class Iface:
    def __init__(self):
        self.win = QMainWindow()
        self.pm = QMenu("Plugins", self.win)
        self.bar = QgsMessageBar()
        self.canvas = QgsMapCanvas()

    def mainWindow(self):  # noqa: N802
        return self.win

    def addToolBar(self, name):  # noqa: N802
        return self.win.addToolBar(name)

    def pluginMenu(self):  # noqa: N802
        return self.pm

    def messageBar(self):  # noqa: N802
        return self.bar

    def mapCanvas(self):  # noqa: N802
        return self.canvas


iface = Iface()
pg.iface = iface
plugin = pkg.classFactory(iface)
plugin.initGui()


def grab(widget, name, w=None, h=None):
    widget.show()
    if w and h:
        widget.setMinimumSize(w, h)
        widget.resize(w, h)
    for _ in range(3):
        app.processEvents()
    widget.grab().save(os.path.join(OUT, name))


def grab_scrolled(widget, name, frac=1.0):
    """Grab the dialog with its parameter panel scrolled down (*frac* of the way)."""
    from qgis.PyQt.QtWidgets import QScrollArea
    for sa in widget.findChildren(QScrollArea):
        bar = sa.verticalScrollBar()
        if bar.maximum() > 0:
            bar.setValue(int(bar.maximum() * frac))
    for _ in range(3):
        app.processEvents()
    widget.grab().save(os.path.join(OUT, name))


def dump(name, data):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)


# ----------------------------------------------------------------------------- 0. sample download
tmp = tempfile.mkdtemp()
projects = extract_sample_projects(tmp)
root = os.path.join(tmp, sample_root_name())
names = [os.path.relpath(p, root) for p in projects]
dlg = QInputDialog(iface.win)
dlg.setWindowTitle(tr("plugin_name"))
dlg.setLabelText(tr("sample_pick", path=os.path.join("D:\\GIS", sample_root_name())))
dlg.setComboBoxItems(names)
dlg.setTextValue([n for n in names if n.endswith("c22.qgz")][0])
grab(dlg, "dlg_sample_pick.png")
dlg.close()

menu = plugin.menu
menu.adjustSize()
grab(menu, "menu.png")
lang_menu = [a.menu() for a in menu.actions() if a.menu() is not None][0]
lang_menu.adjustSize()
grab(lang_menu, "menu_lang.png")

c22 = [p for p in projects if p.endswith("c22.qgz")][0]
prj = QgsProject.instance()
prj.read(c22)
P = {lyr.name(): lyr for lyr in prj.mapLayers().values()}
CRS = P["DEM"].crs()
e = P["DEM"].extent()
EXTENT = QgsRectangle(e)
ASPECT = e.width() / e.height()
print("extent", e.toString(), ASPECT)


def bigger_labels(layer, size=12, expr=None):
    lab = layer.labeling()
    s = QgsPalLayerSettings(lab.settings()) if lab is not None else QgsPalLayerSettings()
    if expr:
        s.fieldName = expr
        s.isExpression = True
    fmt = QgsTextFormat()
    fmt.setFont(QFont("Arial", size, QFont.Weight.Bold))
    fmt.setSize(size)
    buf = fmt.buffer()
    buf.setEnabled(True)
    buf.setSize(1.2)
    fmt.setBuffer(buf)
    s.setFormat(fmt)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(s))
    layer.setLabelsEnabled(True)


def render(layers, name, height=1000):
    ms = QgsMapSettings()
    ms.setLayers(layers)
    ms.setDestinationCrs(CRS)
    ms.setExtent(EXTENT)
    ms.setOutputSize(QSize(int(height * ASPECT), height))
    ms.setOutputDpi(110)
    ms.setBackgroundColor(QColor("white"))
    job = QgsMapRendererParallelJob(ms)
    job.start()
    job.waitForFinished()
    job.renderedImage().save(os.path.join(OUT, name))


def lines_symbol(layer, color, width):
    layer.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"line_color": color, "line_width": width})))


lines_symbol(P["faults"], "#111111", "1.2")
bigger_labels(P["geology"], 14, '"unit_code"')
bigger_labels(P["section_line"], 13, '"name"')
lines_symbol(P["section_line"], "#7b2cbf", "0.9")
P["contours"].setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple(
    {"line_color": "#7a5a3a", "line_width": "0.25"})))

# points by contact type: C conformable, U unconformity, I inset (alluvium)
CONTACT_COL = {"C": "#ffd400", "U": "#e4572e", "I": "#2e86de"}


def style_points(layer, labels=False):
    cats = []
    for code, col in CONTACT_COL.items():
        sym = QgsMarkerSymbol.createSimple({"name": "circle", "color": col, "outline_color": "#000000", "size": "3.6"})
        cats.append(QgsRendererCategory(code, sym, code))
    layer.setRenderer(QgsCategorizedSymbolRenderer("contact", cats))
    if labels:
        bigger_labels(layer, 9, "\"unit_code_u\" || '/' || \"unit_code_d\"")
    else:
        layer.setLabelsEnabled(False)


def terrain_dem():
    """Colour the DEM (green lowlands to brown hills); the hillshade layer is not used (it shows a grid pattern when
    rendered off screen)."""
    from qgis.core import (QgsColorRampShader, QgsRasterBandStats, QgsRasterShader,
                           QgsSingleBandPseudoColorRenderer)
    dem = P["DEM"]
    st = dem.dataProvider().bandStatistics(1, QgsRasterBandStats.Stats.Min | QgsRasterBandStats.Stats.Max)
    lo, hi = max(st.minimumValue, 140.0), st.maximumValue  # 0 = cells outside the contours
    shader = QgsRasterShader()
    ramp = QgsColorRampShader(lo, hi)
    ramp.setColorRampType(QgsColorRampShader.Type.Interpolated)
    stops = ["#5a8f4e", "#a7c47a", "#e8dfa0", "#d2a86a", "#a9784f"]
    ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(lo + (hi - lo) * i / 4, QColor(c))
                               for i, c in enumerate(stops)])
    shader.setRasterShaderFunction(ramp)
    dem.setRenderer(QgsSingleBandPseudoColorRenderer(dem.dataProvider(), 1, shader))
    print("DEM", lo, hi)


terrain_dem()
pts = P["Stratigraphic_Boundary"]
style_points(pts)
base_layers = [P["faults"], P["fold_axes"], P["contours"], P["DEM"]]

# ----------------------------------------------------------------------------- 1. the sample
render([P["section_line"], pts, P["faults"], P["fold_axes"], P["geology"]], "map_geology_orig.png")
render([pts] + base_layers, "map_points.png")
render([P["faults"], P["subcrop"]], "map_subcrop.png")
rows = []
for fid in (1, 14, 30, 33, 39):
    f = pts.getFeature(fid)
    rows.append([fid, f["unit_code_u"], f["unit_code_d"], f["contact"], "%g" % f["dip"], "%g" % f["dip_dir"]])
dump("points_rows.json", rows)
units = [[f["unit_code"], f["unit_name"], f["strat_order"], f["series"], f["kind"]]
         for f in sorted(P["geology"].getFeatures(), key=lambda f: f["strat_order"])]
dump("units_rows.json", units)
print("units", units)

# ----------------------------------------------------------------------------- 2. point check (planted errors)
pts.startEditing()
idx = {n: pts.fields().indexOf(n) for n in ("dip_dir", "unit_code_u", "unit_code_d", "contact")}
PLANT = {33: {"dip_dir": 287.0}, 37: {"unit_code_u": "M33"}, 31: {"unit_code_u": "M4", "unit_code_d": "M5"},
         20: {"contact": "U"}}
planted = []
for fid, ch in PLANT.items():
    f = pts.getFeature(fid)
    before = {k: f[k] for k in ch}
    for k, v in ch.items():
        pts.changeAttributeValue(fid, idx[k], v)
    planted.append([fid, ", ".join("%s %s → %s" % (k, before[k], v) for k, v in ch.items())])
pts.commitChanges()
dump("planted.json", planted)

plugin.run_check()
grab(plugin._dialog, "dlg_check.png", 1150, 820)
plugin._dialog.close()
r = processing.runAndLoadResults("autotracestrat:checkboundarypoints", {
    "POINTS": pts, "DEM": P["DEM"], "FAULTS": P["faults"], "FOLDS": P["fold_axes"], "STRAT_TABLE": P["geology"],
    "BEDDING": P["bedding"], "CONTACT_FIELD": "contact", "OUTPUT": "TEMPORARY_OUTPUT"})
issues = prj.mapLayer(r["OUTPUT"])
style_points(pts, labels=False)
bigger_labels(issues, 13, "\"check\" || ' #' || \"src_fid\"")
render([issues, pts] + base_layers, "map_check.png")
iss_rows = []
for f in issues.getFeatures():
    sug = " ".join(str(x) for x in (f["sug_u"], f["sug_d"], f["sug_dip"], f["sug_dir"], f["sug_contact"])
                   if x not in (None, "") and str(x) != "NULL")
    iss_rows.append([f["src_fid"], f["check"], f["severity"], f["message"], sug])
dump("issues_rows.json", iss_rows)
print("issues", iss_rows)
# the user confirms every suggestion: apply = 1
issues.startEditing()
ai = issues.fields().indexOf("apply")
for f in issues.getFeatures():
    issues.changeAttributeValue(f.id(), ai, 1)
issues.commitChanges()
plugin.run_apply()
grab(plugin._dialog, "dlg_apply.png", 1150, 700)
plugin._dialog.close()
r = processing.runAndLoadResults("autotracestrat:applypointfixes", {
    "POINTS": pts, "ISSUES": issues, "CONTACT_FIELD": "contact", "OUTPUT": "TEMPORARY_OUTPUT"})
fixed = prj.mapLayer(r["OUTPUT"])
r = processing.run("autotracestrat:checkboundarypoints", {
    "POINTS": fixed, "DEM": P["DEM"], "FAULTS": P["faults"], "FOLDS": P["fold_axes"], "STRAT_TABLE": P["geology"],
    "BEDDING": P["bedding"], "CONTACT_FIELD": "contact", "OUTPUT": "TEMPORARY_OUTPUT"})
n_after = r["OUTPUT"].featureCount()
print("issues after fixes", n_after)
assert n_after == 0, "the fixes did not clear the issues"
style_points(fixed)

# ----------------------------------------------------------------------------- 3. trace
plugin.run_trace()
plugin._dialog.mainWidget().setParameters({"POINTS": fixed.id(), "CONTACT_FIELD": "contact"})
grab(plugin._dialog, "dlg_trace.png", 1150, 1000)
plugin._dialog.close()
r = processing.runAndLoadResults("autotracestrat:tracestratboundary", {
    "POINTS": fixed, "DEM": P["DEM"], "FAULTS": P["faults"], "FOLDS": P["fold_axes"], "CONTACT_FIELD": "contact",
    "FIT_UNCONFORMITY": True, "OUTPUT": "TEMPORARY_OUTPUT"})
trace = prj.mapLayer(r["OUTPUT"])
colors = {}
for cat_i, cat in enumerate(trace.renderer().categories()):
    sym = cat.symbol().clone()
    sym.setWidth(1.1)
    trace.renderer().updateCategorySymbol(cat_i, sym)
    colors[str(cat.value())] = sym.color().name()
bigger_labels(trace, 11)
render([fixed, trace] + base_layers, "map_trace.png")
render([trace, P["faults"], P["geology"]], "map_trace_on_orig.png")
n_lines = trace.featureCount()

# ----------------------------------------------------------------------------- 4. geology
prj.addMapLayer(trace)
plugin.run_geology()
plugin._dialog.mainWidget().setParameters({"BOUNDARIES": trace.id(), "ATTITUDES": fixed.id()})
grab(plugin._dialog, "dlg_geology.png", 1150, 900)
plugin._dialog.close()
r = processing.runAndLoadResults("autotracestrat:buildgeology", {
    "BOUNDARIES": trace, "FAULTS": P["faults"], "EXTENT": EXTENT, "UNIT_POINTS": P["bedding"],
    "TEMPLATE": P["geology"], "ATTITUDES": fixed, "DEM": P["DEM"], "OUTPUT": "TEMPORARY_OUTPUT",
    "DANGLES": "TEMPORARY_OUTPUT"})
geology = prj.mapLayer(r["OUTPUT"])
dangles = prj.mapLayer(r["DANGLES"])
bigger_labels(geology, 14, '"unit_code"')
render([P["faults"], geology], "map_geology.png")
bigger_labels(geology, 12, "\"unit_code\" || ' (' || \"qa\" || ')'")
render([P["faults"], geology], "map_geology_qa.png")
bigger_labels(geology, 14, '"unit_code"')
geo_rows = [[f["unit_code"], f["qa"], f["thick_m"]] for f in geology.getFeatures()]
dump("geology_rows.json", geo_rows)
n_dangles = dangles.featureCount()
print("geology", geo_rows, "dangles", n_dangles)

# ----------------------------------------------------------------------------- 5. 3D model and sections
for lyr in (issues, dangles):
    prj.removeMapLayer(lyr.id())
plugin.run_model3d()
plugin._dialog.mainWidget().setParameters({"GEOLOGY": geology.id(), "ATTITUDES2": fixed.id(),
                                           "CONTACT_LINES": trace.id()})
grab(plugin._dialog, "dlg_model3d.png", 1150, 1000)
grab_scrolled(plugin._dialog, "dlg_model3d_b.png", 0.55)
plugin._dialog.close()
mdir = os.path.join(BUILD, "model3d_" + LANG)
log = []
from qgis.core import QgsProcessingFeedback  # noqa: E402


class Feedback(QgsProcessingFeedback):
    def pushInfo(self, m):
        log.append(m)


r4 = processing.run("autotracestrat:buildmodel3d", {
    "GEOLOGY": geology, "DEM": P["DEM"], "FAULTS": P["faults"], "FOLDS": P["fold_axes"],
    "ATTITUDES": P["bedding"], "ATTITUDES2": fixed, "SECTIONS": P["section_line"], "SECTION_NAME_FIELD": "name",
    "CONTACT_LINES": trace,
    "DRAPE_LAYERS": [geology, P["faults"], P["fold_axes"], P["section_line"], fixed],
    "OUTPUT_FOLDER": mdir, "FILE_PREFIX": "model3d", "CAD_FORMATS": [0, 1], "OPEN_VIEWER": False,
    "OPEN_SECTIONS": False}, feedback=Feedback())
agree = [m for m in log if "%" in m]
print("model log", agree)
files = sorted(f for f in os.listdir(mdir) if not f.endswith((".gpkg-shm", ".gpkg-wal")))
dump("model_files.json", files)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
viewer = r4["VIEWER_HTML"].replace("/", "\\")
for name, frag in (("viewer_iso.png", ""), ("viewer_cut.png", "#cut=0:L"), ("viewer_cut_r.png", "#cut=0:R")):
    subprocess.run([CHROME, "--headless=new", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                    "--window-size=1600,1000", "--virtual-time-budget=9000",
                    "--user-data-dir=" + os.path.join(BUILD, "chrome_prof"),
                    "--screenshot=" + os.path.join(OUT, name), "file:///" + viewer + frag], capture_output=True)
for k, proj in enumerate(r4["SECTION_PROJECTS"].split(";")):
    sp = QgsProject()
    sp.read(proj)
    lay = sp.layoutManager().layouts()[0]
    st = QgsLayoutExporter.ImageExportSettings()
    st.dpi = 110
    QgsLayoutExporter(lay).exportToImage(os.path.join(OUT, "layout_%d.png" % k), st)

# ----------------------------------------------------------------------------- 6. help, facts, animation geometry
from autotrace_strat_boundary.help_dialog import HelpDialog  # noqa: E402

hd = HelpDialog(iface.win)
grab(hd, "help.png", 1000, 760)

dump("facts.json", {"n_lines": n_lines, "n_issues": len(iss_rows), "n_after": n_after, "model_log": agree,
                    "geology": geo_rows, "n_dangles": n_dangles})
data = {"extent": [e.xMinimum(), e.yMinimum(), e.xMaximum(), e.yMaximum()], "lines": [], "points": [],
        "faults": [], "colors": colors}
for f in trace.getFeatures():
    ids = [int(x) for x in str(f["pt_ids"]).split(",") if x.strip().isdigit()]
    for part in f.geometry().asMultiPolyline() if f.geometry().isMultipart() else [f.geometry().asPolyline()]:
        data["lines"].append({"unit_u": f["unit_u"], "pts": [(p.x(), p.y()) for p in part], "pt_ids": ids})
for f in fixed.getFeatures():
    p = f.geometry().asPoint()
    data["points"].append({"id": f.id(), "x": p.x(), "y": p.y(), "u": f["unit_code_u"], "c": f["contact"]})
for f in P["faults"].getFeatures():
    g = f.geometry()
    for part in g.asMultiPolyline() if g.isMultipart() else [g.asPolyline()]:
        data["faults"].append([(p.x(), p.y()) for p in part])
with open(os.path.join(ASSETS, "geom.json"), "w", encoding="utf-8") as fh:
    json.dump(data, fh)
render([P["contours"], P["DEM"]], "map_dem_only.png")

i18n.set_preferred("auto")
plugin.unload()

from qgis.PyQt.QtSvg import QSvgRenderer  # noqa: E402
from qgis.PyQt.QtGui import QImage, QPainter  # noqa: E402
from qgis.PyQt.QtCore import Qt  # noqa: E402

img = QImage(512, 512, QImage.Format.Format_ARGB32)
img.fill(Qt.GlobalColor.transparent)
painter = QPainter(img)
QSvgRenderer(os.path.join(ROOT, "autotrace_strat_boundary", "icons", "icon.svg")).render(painter)
painter.end()
img.save(os.path.join(ASSETS, "icon512.png"))
print("captured", sorted(os.listdir(OUT)))
