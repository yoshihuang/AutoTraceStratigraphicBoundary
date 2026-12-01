"""Capture real plugin visuals for the videos (run with QGIS Python).

  python-qgis.bat dev/video/capture.py <lang>     (lang = zh_TW | en)

Writes video/build/assets/<lang>/*.png and video/build/assets/geom.json
"""
import json
import os
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_SCALE_FACTOR"] = "2"
os.environ["QT_QPA_FONTDIR"] = r"C:\Windows\Fonts"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
LANG = sys.argv[1] if len(sys.argv) > 1 else "zh_TW"
OUT = os.path.join(ROOT, "video", "build", "assets", LANG)
os.makedirs(OUT, exist_ok=True)

from qgis.core import (  # noqa: E402
    QgsApplication, QgsFeature, QgsField, QgsFields, QgsGeometry, QgsMapRendererParallelJob,
    QgsMapSettings, QgsProject, QgsRectangle, QgsVectorLayer, QgsTextFormat,
    QgsPalLayerSettings, QgsVectorLayerSimpleLabeling, QgsLineSymbol, QgsSingleSymbolRenderer,
    QgsMarkerSymbol, QgsCoordinateReferenceSystem,
)
from qgis.PyQt.QtCore import QSize, QTranslator, QMetaType  # noqa: E402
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
from qgis.PyQt.QtWidgets import QMainWindow, QMenu  # noqa: E402

from autotrace_strat_boundary import i18n  # noqa: E402

i18n.set_preferred(LANG)
import autotrace_strat_boundary as pkg  # noqa: E402
from autotrace_strat_boundary.core.geom_utils import line_parts  # noqa: E402
from autotrace_strat_boundary.sample_data import extract_sample  # noqa: E402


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

tmp = tempfile.mkdtemp()
project_path = extract_sample(tmp)
QgsProject.instance().read(project_path)
P = {lyr.name(): lyr for lyr in QgsProject.instance().mapLayers().values()}
CRS = P["DEM"].crs()
EXTENT = QgsRectangle(250000, 2650000, 252000, 2652000)


def bigger_labels(layer, size=13, expr=None):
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


def render(layers, name, size=1080):
    ms = QgsMapSettings()
    ms.setLayers(layers)
    ms.setDestinationCrs(CRS)
    ms.setExtent(EXTENT)
    ms.setOutputSize(QSize(size, size))
    ms.setOutputDpi(110)
    ms.setBackgroundColor(QColor("white"))
    job = QgsMapRendererParallelJob(ms)
    job.start()
    job.waitForFinished()
    job.renderedImage().save(os.path.join(OUT, name))


def thick_faults():
    sym = QgsLineSymbol.createSimple({"line_color": "#111111", "line_width": "1.2"})
    P["faults"].setRenderer(QgsSingleSymbolRenderer(sym))


def big_points():
    sym = QgsMarkerSymbol.createSimple(
        {"name": "circle", "color": "#ffd400", "outline_color": "#000000", "size": "4.2"}
    )
    P["Stratigraphic_Boundary"].setRenderer(QgsSingleSymbolRenderer(sym))
    P["Stratigraphic_Boundary"].setLabelsEnabled(False)


def terrain_dem():
    from qgis.core import QgsColorRampShader, QgsRasterShader, QgsSingleBandPseudoColorRenderer, QgsHillshadeRenderer
    dem = P["DEM"]
    shader = QgsRasterShader()
    ramp = QgsColorRampShader(160, 320)
    ramp.setColorRampType(QgsColorRampShader.Type.Interpolated)
    stops = [(160, "#5a8f4e"), (200, "#a7c47a"), (240, "#e8dfa0"), (280, "#d2a86a"), (320, "#a9784f")]
    ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(c)) for v, c in stops])
    shader.setRasterShaderFunction(ramp)
    dem.setRenderer(QgsSingleBandPseudoColorRenderer(dem.dataProvider(), 1, shader))
    sym = QgsLineSymbol.createSimple({"line_color": "#7a5a3a", "line_width": "0.25"})
    P["contours"].setRenderer(QgsSingleSymbolRenderer(sym))


terrain_dem()
thick_faults()
big_points()
base = [P["Stratigraphic_Boundary"], P["faults"], P["contours"], P["DEM"]]

# 1. base map of the sample
render(base, "map_base.png")

# 2. trace (real algorithm, real post-processor style)
r = processing.runAndLoadResults(
    "autotracestrat:tracestratboundary",
    {"POINTS": P["Stratigraphic_Boundary"], "DEM": P["DEM"], "FAULTS": P["faults"], "OUTPUT": "TEMPORARY_OUTPUT"},
)
trace = QgsProject.instance().mapLayer(r["OUTPUT"])
for cat_i, cat in enumerate(trace.renderer().categories()):
    sym = cat.symbol().clone()
    sym.setWidth(1.1)
    trace.renderer().updateCategorySymbol(cat_i, sym)
bigger_labels(trace, 12)
render([P["Stratigraphic_Boundary"], trace, P["faults"], P["contours"], P["DEM"]], "map_trace.png")

# 3. edited lines: the edited boundary layer that ships with the sample
from autotrace_strat_boundary.processing_provider.styles import style_trace_layer  # noqa: E402

edited = [l for n, l in P.items() if "修正" in n][0]
style_trace_layer(edited)
for cat_i, cat in enumerate(edited.renderer().categories()):
    sym = cat.symbol().clone()
    sym.setWidth(1.1)
    edited.renderer().updateCategorySymbol(cat_i, sym)
bigger_labels(edited, 12)
render([P["Stratigraphic_Boundary"], edited, P["faults"], P["contours"], P["DEM"]], "map_edited.png")

# 4. geology (real algorithm, template style)
r2 = processing.runAndLoadResults(
    "autotracestrat:buildgeology",
    {"BOUNDARIES": edited, "FAULTS": P["faults"], "EXTENT": EXTENT, "UNIT_POINTS": P["bedding"],
     "TEMPLATE": P["geology"], "SNAP_TOLERANCE": 5, "OUTPUT": "TEMPORARY_OUTPUT", "DANGLES": "TEMPORARY_OUTPUT"},
)
geology = QgsProject.instance().mapLayer(r2["OUTPUT"])
bigger_labels(geology, 14, '"unit_code"')
render([P["faults"], geology], "map_geology.png")
print("geology", [(f["unit_code"], f["qa"]) for f in geology.getFeatures()])

# 4b. QA view from the raw (unedited) predictions
r3 = processing.runAndLoadResults(
    "autotracestrat:buildgeology",
    {"BOUNDARIES": trace, "FAULTS": P["faults"], "EXTENT": EXTENT, "TEMPLATE": P["geology"],
     "OUTPUT": "TEMPORARY_OUTPUT", "DANGLES": "TEMPORARY_OUTPUT"},
)
raw_geo = QgsProject.instance().mapLayer(r3["OUTPUT"])
dang = QgsProject.instance().mapLayer(r3["DANGLES"])
dang.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple(
    {"name": "cross2", "color": "#ff0000", "outline_color": "#ff0000", "outline_width": "1.2", "size": "7"})))
bigger_labels(raw_geo, 13, "\"unit_code\" || ' (' || \"qa\" || ')'")
render([dang, trace, P["faults"], raw_geo], "map_qa.png")

# 5. dialogs, menus, help
def grab(widget, name, w=None, h=None):
    widget.show()
    if w and h:
        widget.setMinimumSize(w, h)
        widget.resize(w, h)
    for _ in range(3):
        app.processEvents()
    widget.grab().save(os.path.join(OUT, name))


plugin.run_trace()
grab(plugin._dialog, "dlg_trace.png", 1150, 780)
plugin._dialog.close()
QgsProject.instance().addMapLayer(trace)  # make it detectable as "boundary" layer
plugin.run_geology()
d = plugin._dialog
d.mainWidget().setParameters({"BOUNDARIES": trace.id()})
grab(d, "dlg_geology.png", 1150, 780)
d.close()

menu = plugin.menu
menu.adjustSize()
grab(menu, "menu.png")
lang_menu = [a.menu() for a in menu.actions() if a.menu() is not None][0]
lang_menu.adjustSize()
grab(lang_menu, "menu_lang.png")

from autotrace_strat_boundary.help_dialog import HelpDialog  # noqa: E402

hd = HelpDialog(iface.win)
grab(hd, "help.png", 1000, 760)

# 5b. 3D model and sections (real algorithm), viewer screenshots, section layouts
import subprocess  # noqa: E402
from qgis.core import QgsLayoutExporter  # noqa: E402

plugin.run_model3d()
grab(plugin._dialog, "dlg_model3d.png", 1150, 780)
plugin._dialog.close()
mdir = os.path.join(ROOT, "video", "build", "model3d_" + LANG)
r4 = processing.run("autotracestrat:buildmodel3d", {
    "GEOLOGY": P["geology_Interpolation"], "DEM": P["DEM"], "FAULTS": P["faults"], "FOLDS": P["fold_axes"],
    "ATTITUDES": P["bedding"], "ATTITUDES2": P["Stratigraphic_Boundary"], "SECTIONS": P["section_line"],
    "DRAPE_LAYERS": [P[n] for n in ("Stratigraphic_Boundary", "faults", "fold_axes", "contours", "geology_Interpolation")],
    "OUTPUT_FOLDER": mdir, "FILE_PREFIX": "model3d", "CAD_FORMATS": [0, 1], "OPEN_VIEWER": False,
    "OPEN_SECTIONS": False})
files = sorted(f for f in os.listdir(mdir) if not f.endswith((".gpkg-shm", ".gpkg-wal")))
with open(os.path.join(OUT, "model_files.json"), "w", encoding="utf-8") as fh:
    json.dump(files, fh, ensure_ascii=False)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
viewer = r4["VIEWER_HTML"].replace("/", "\\")
for name, frag, size in (("viewer_iso.png", "", "1600,1000"), ("viewer_cut.png", "#cut=0:L", "1600,1000"),
                         ("viewer_cut_b.png", "#cut=1:R", "1600,1000")):
    subprocess.run([CHROME, "--headless=new", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                    "--window-size=" + size, "--virtual-time-budget=9000",
                    "--user-data-dir=" + os.path.join(ROOT, "video", "build", "chrome_prof"),
                    "--screenshot=" + os.path.join(OUT, name), "file:///" + viewer + frag],
                   capture_output=True)
for k, proj in enumerate(r4["SECTION_PROJECTS"].split(";")):
    sp = QgsProject()
    sp.read(proj)
    lay = sp.layoutManager().layouts()[0]
    st = QgsLayoutExporter.ImageExportSettings()
    st.dpi = 110
    QgsLayoutExporter(lay).exportToImage(os.path.join(OUT, "layout_%d.png" % k), st)
print("model3d files", files)

# 6. geometry for the growth animation (map units)
data = {"extent": [250000, 2650000, 252000, 2652000], "lines": [], "points": [], "faults": []}
for f in trace.getFeatures():
    pts = [(p.x(), p.y()) for p in f.geometry().asPolyline()]
    ids = [int(x) for x in str(f["pt_ids"]).split(",") if x.strip().isdigit()]
    data["lines"].append({"unit_u": f["unit_u"], "pts": pts, "pt_ids": ids})
for f in P["Stratigraphic_Boundary"].getFeatures():
    p = f.geometry().asPoint()
    data["points"].append({"id": f.id(), "x": p.x(), "y": p.y(), "u": f["unit_code_u"]})
for f in P["faults"].getFeatures():
    data["faults"].append([(p.x(), p.y()) for p in f.geometry().asPolyline()])
with open(os.path.join(ROOT, "video", "build", "assets", "geom.json"), "w", encoding="utf-8") as fh:
    json.dump(data, fh)
render([P["contours"], P["DEM"]], "map_dem_only.png")

i18n.set_preferred("auto")
plugin.unload()
print("captured", sorted(os.listdir(OUT)))

# 7. large icon for title slide / thumbnails
from qgis.PyQt.QtSvg import QSvgRenderer  # noqa: E402
from qgis.PyQt.QtGui import QImage, QPainter  # noqa: E402
from qgis.PyQt.QtCore import Qt  # noqa: E402

img = QImage(512, 512, QImage.Format.Format_ARGB32)
img.fill(Qt.GlobalColor.transparent)
painter = QPainter(img)
QSvgRenderer(os.path.join(ROOT, "autotrace_strat_boundary", "icons", "icon.svg")).render(painter)
painter.end()
img.save(os.path.join(ROOT, "video", "build", "assets", "icon512.png"))
