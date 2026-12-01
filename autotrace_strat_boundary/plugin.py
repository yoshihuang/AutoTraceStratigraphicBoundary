# -*- coding: utf-8 -*-
"""QGIS GUI integration: menu, toolbar, language switch, sample data, help."""
import os

from qgis.core import QgsApplication, QgsProject, QgsRasterLayer, QgsVectorLayer
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QActionGroup, QMenu

from . import i18n
from .compat import GEOM_LINE, GEOM_POINT, GEOM_POLYGON
from .i18n import tr
from .processing_provider.provider import PROVIDER_ID, AutoTraceStratProvider

PLUGIN_DIR = os.path.dirname(__file__)
ICON_DIR = os.path.join(PLUGIN_DIR, "icons")


def _icon(name):
    return QIcon(os.path.join(ICON_DIR, name))


def _find_layer(kind, names, required_fields=()):
    """First project layer matching *kind* whose name is in *names* (else any with the fields)."""
    layers = list(QgsProject.instance().mapLayers().values())
    lowered = [n.lower() for n in names]

    def ok(layer):
        if kind == "raster":
            return isinstance(layer, QgsRasterLayer)
        if not isinstance(layer, QgsVectorLayer) or layer.geometryType() != kind:
            return False
        fields = [f.lower() for f in layer.fields().names()]
        return all(r in fields for r in required_fields)

    cands = [lyr for lyr in layers if ok(lyr)]
    for lyr in cands:
        if lyr.name().lower() in lowered:
            return lyr
    for lyr in cands:
        if any(n in lyr.name().lower() for n in lowered):
            return lyr
    return cands[0] if cands and required_fields else None


class AutoTraceStratBoundaryPlugin(object):
    def __init__(self, iface):
        self.iface = iface
        self.provider = None
        self.menu = None
        self.toolbar = None
        self.actions = []
        self._dialog = None

    # ------------------------------------------------------------------ lifecycle
    def initProcessing(self):  # noqa: N802
        self.provider = AutoTraceStratProvider()
        QgsApplication.processingRegistry().addProvider(self.provider)

    def initGui(self):  # noqa: N802
        self.initProcessing()
        self._build_gui()

    def unload(self):
        self._remove_gui()
        if self.provider is not None:
            QgsApplication.processingRegistry().removeProvider(self.provider)
            self.provider = None

    def _build_gui(self):
        win = self.iface.mainWindow()
        self.menu = QMenu(tr("plugin_name"), win)
        self.menu.setIcon(_icon("icon.svg"))
        self.toolbar = self.iface.addToolBar(tr("plugin_name"))
        self.toolbar.setObjectName("AutoTraceStratBoundaryToolbar")

        def add(icon, key, slot, toolbar=True):
            a = QAction(_icon(icon), tr(key), win)
            a.triggered.connect(slot)
            self.menu.addAction(a)
            if toolbar:
                self.toolbar.addAction(a)
            self.actions.append(a)
            return a

        add("check.svg", "act_check", self.run_check)
        add("trace.svg", "act_trace", self.run_trace)
        add("geology.svg", "act_geology", self.run_geology)
        add("model3d.svg", "act_model3d", self.run_model3d)
        self.menu.insertAction(self.actions[1], self._apply_action(win))
        self.menu.addSeparator()
        add("sample.svg", "act_sample", self.download_sample)
        add("help.svg", "act_help", self.show_help)
        self.menu.addSeparator()

        lang_menu = self.menu.addMenu(tr("act_language"))
        group = QActionGroup(lang_menu)
        group.setExclusive(True)
        current = i18n.preferred_setting()
        for code, label in [("auto", tr("lang_auto"))] + i18n.LANGUAGES:
            a = QAction(label, lang_menu)
            a.setCheckable(True)
            a.setChecked(code == current)
            a.triggered.connect(lambda checked=False, c=code: self.set_language(c))
            group.addAction(a)
            lang_menu.addAction(a)
            self.actions.append(a)
        self._lang_group = group

        self.iface.pluginMenu().addMenu(self.menu)

    def _remove_gui(self):
        if self.menu is not None:
            self.iface.pluginMenu().removeAction(self.menu.menuAction())
            self.menu.deleteLater()
            self.menu = None
        if self.toolbar is not None:
            self.toolbar.deleteLater()
            self.toolbar = None
        self.actions = []

    def set_language(self, code):
        i18n.set_preferred(code)
        self._remove_gui()
        self._build_gui()
        if self.provider is not None:
            self.provider.refreshAlgorithms()

    # ------------------------------------------------------------------ actions
    def _apply_action(self, win):
        a = QAction(_icon("check.svg"), tr("act_apply"), win)
        a.triggered.connect(self.run_apply)
        self.actions.append(a)
        return a

    def _boundary_points(self):
        pts = _find_layer(GEOM_POINT, ["Stratigraphic_Boundary"], ("dip", "unit_code_u"))
        return pts or _find_layer(GEOM_POINT, ["Stratigraphic_Boundary", "boundary", "Attitude2", "地層界線"])

    def run_check(self):
        params = {}
        pts = self._boundary_points()
        dem = _find_layer("raster", ["DEM", "dtm", "topo"])
        if dem is None:
            rasters = [lyr for lyr in QgsProject.instance().mapLayers().values() if isinstance(lyr, QgsRasterLayer)]
            dem = rasters[0] if rasters else None
        faults = _find_layer(GEOM_LINE, ["faults", "fault", "斷層", "断层"])
        folds = next((lyr for lyr in QgsProject.instance().mapLayers().values()
                      if isinstance(lyr, QgsVectorLayer) and lyr.geometryType() == GEOM_LINE
                      and any(k in lyr.name().lower() for k in ("fold", "褶皺", "褶皱"))), None)
        # stratigraphic table: a geology map (or any layer) with unit_code and strat_order
        # (temporary layers of an earlier run are empty after the project is reopened: skipped)
        def _has_order(lyr):
            names = lyr.fields().names()
            if "unit_code" not in names or "strat_order" not in names or lyr.featureCount() == 0:
                return False
            return any(f["strat_order"] not in (None, "") and str(f["strat_order"]) != "NULL"
                       for f in lyr.getFeatures())

        table = next((lyr for lyr in QgsProject.instance().mapLayers().values()
                      if isinstance(lyr, QgsVectorLayer) and _has_order(lyr)), None)
        bedding = _find_layer(GEOM_POINT, ["bedding", "Attitude", "位態", "层理", "層理"])
        if bedding is not None and pts is not None and bedding.id() == pts.id():
            bedding = None
        for key, lyr in (("POINTS", pts), ("DEM", dem), ("FAULTS", faults), ("FOLDS", folds), ("STRAT_TABLE", table),
                         ("BEDDING", bedding)):
            if lyr is not None:
                params[key] = lyr.id()
        self._open_algorithm_dialog("%s:checkboundarypoints" % PROVIDER_ID, params)

    def run_apply(self):
        params = {}
        pts = self._boundary_points()
        issues = next((lyr for lyr in QgsProject.instance().mapLayers().values()
                       if isinstance(lyr, QgsVectorLayer) and {"src_fid", "apply", "check"} <= set(lyr.fields().names())),
                      None)
        if pts is not None:
            params["POINTS"] = pts.id()
        if issues is not None:
            params["ISSUES"] = issues.id()
        self._open_algorithm_dialog("%s:applypointfixes" % PROVIDER_ID, params)

    def run_trace(self):
        params = {}
        pts = _find_layer(GEOM_POINT, ["Stratigraphic_Boundary"], ("dip", "unit_code_u"))
        if pts is None:
            pts = _find_layer(GEOM_POINT, ["Stratigraphic_Boundary", "boundary"])
        dem = _find_layer("raster", ["DEM", "dtm", "topo"])
        if dem is None:
            rasters = [lyr for lyr in QgsProject.instance().mapLayers().values() if isinstance(lyr, QgsRasterLayer)]
            dem = rasters[0] if rasters else None
        faults = _find_layer(GEOM_LINE, ["faults", "fault", "斷層", "断层"])
        if pts is not None:
            params["POINTS"] = pts.id()
        if dem is not None:
            params["DEM"] = dem.id()
        if faults is not None:
            params["FAULTS"] = faults.id()
        folds = next((lyr for lyr in QgsProject.instance().mapLayers().values()
                      if isinstance(lyr, QgsVectorLayer) and lyr.geometryType() == GEOM_LINE
                      and any(k in lyr.name().lower() for k in ("fold", "褶皺", "褶皱"))), None)
        if folds is not None:
            params["FOLDS"] = folds.id()
        self._open_algorithm_dialog("%s:tracestratboundary" % PROVIDER_ID, params)

    def _open_algorithm_dialog(self, alg_id, params):
        """Open a Processing dialog non-modally, like the Processing Toolbox does.

        processing.execAlgorithmDialog() is not used: in QGIS 4 the dialog deletes
        itself on close and execAlgorithmDialog() then calls results() on the
        deleted widget ("wrapped C/C++ object ... has been deleted").
        """
        import processing

        dlg = processing.createAlgorithmDialog(alg_id, params)
        if dlg is None:
            return
        self._dialog = dlg  # keep a Python reference while it is open
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def run_geology(self):
        params = {}
        # prefer the edited lines (修正 / edited) over the raw predictions
        bnd = _find_layer(GEOM_LINE, ["修正", "修編", "edited", "编辑"], ("unit_u", "unit_d"))
        if bnd is None:
            bnd = _find_layer(GEOM_LINE, ["predicted", "boundary", "預判", "预判", "予測"], ("unit_u", "unit_d"))
        faults = _find_layer(GEOM_LINE, ["faults", "fault", "斷層", "断层"])
        bedding = _find_layer(GEOM_POINT, ["bedding"], ("unit_code",))
        # the template is a curated map (names, order, colours); failing that, a map made by this tool (field qa)
        # that has thicknesses (thick_m) entered, so they carry over to the new map (only names, thicknesses and
        # style are taken from such a map)
        geology, own = None, None
        for lyr in QgsProject.instance().mapLayers().values():
            if (isinstance(lyr, QgsVectorLayer) and lyr.geometryType() == GEOM_POLYGON
                    and ("geology" in lyr.name().lower() or "地質" in lyr.name())):
                names = [f.lower() for f in lyr.fields().names()]
                if "unit_code" not in names:
                    continue
                if "qa" not in names:
                    if "geology" in lyr.name().lower() and (geology is None or lyr.name().lower() == "geology"):
                        geology = lyr
                elif own is None and "thick_m" in names and any(
                        f["thick_m"] not in (None, "") and str(f["thick_m"]) != "NULL" for f in lyr.getFeatures()):
                    own = lyr
        geology = geology or own
        dem = _find_layer("raster", ["DEM", "dtm", "topo"])
        # attitudes for the unit thicknesses (thick_m): the boundary points used for tracing, else bedding
        atts = (_find_layer(GEOM_POINT, ["Stratigraphic_Boundary", "Attitude2", "地層界線", "boundary"])
                or _find_layer(GEOM_POINT, ["bedding", "Attitude", "位態"]))
        if atts is not None:
            params["ATTITUDES"] = atts.id()
        if dem is not None:
            params["DEM"] = dem.id()
        if bnd is not None:
            params["BOUNDARIES"] = bnd.id()
        if faults is not None:
            params["FAULTS"] = faults.id()
        if bedding is not None:
            params["UNIT_POINTS"] = bedding.id()
        if geology is not None:
            params["TEMPLATE"] = geology.id()
        if dem is not None:
            e = dem.extent()
            params["EXTENT"] = "%f,%f,%f,%f [%s]" % (
                e.xMinimum(), e.xMaximum(), e.yMinimum(), e.yMaximum(), dem.crs().authid()
            )
        self._open_algorithm_dialog("%s:buildgeology" % PROVIDER_ID, params)

    def run_model3d(self):
        params = {}
        geology = None
        # prefer a geology produced by the plugin (has a qa field), then a layer named geology
        for lyr in QgsProject.instance().mapLayers().values():
            if isinstance(lyr, QgsVectorLayer) and lyr.geometryType() == GEOM_POLYGON and lyr.featureCount() > 0:
                names = [f.lower() for f in lyr.fields().names()]
                if "unit_code" in names and "qa" in names:
                    geology = lyr
        if geology is None:
            geology = _find_layer(GEOM_POLYGON, ["geology", "地質"], ("unit_code",))
        dem = _find_layer("raster", ["DEM", "dtm", "topo"])
        faults = _find_layer(GEOM_LINE, ["faults", "fault", "斷層", "断层"])
        bedding = _find_layer(GEOM_POINT, ["bedding"], ("dip", "dip_dir"))
        bnd = _find_layer(GEOM_POINT, ["Stratigraphic_Boundary"], ("dip", "unit_code_u"))
        sections = _find_layer(GEOM_LINE, ["section_line", "section", "剖面"])
        folds = _find_layer(GEOM_LINE, ["fold_axes", "fold", "褶皺", "褶皱"])
        lines = (_find_layer(GEOM_LINE, ["修正", "修編", "edited", "编辑"], ("unit_u", "unit_d"))
                 or _find_layer(GEOM_LINE, ["predicted", "boundary", "預判", "预判", "予測"], ("unit_u", "unit_d")))
        for key, lyr in (("GEOLOGY", geology), ("DEM", dem), ("FAULTS", faults), ("FOLDS", folds),
                         ("ATTITUDES", bedding), ("ATTITUDES2", bnd), ("SECTIONS", sections), ("CONTACT_LINES", lines)):
            if lyr is not None:
                params[key] = lyr.id()
        # drape the map as currently shown: the visible layers, in drawing order (top first)
        visible = [lyr.id() for lyr in QgsProject.instance().layerTreeRoot().checkedLayers()]
        if visible:
            params["DRAPE_LAYERS"] = visible
        self._open_algorithm_dialog("%s:buildmodel3d" % PROVIDER_ID, params)

    def download_sample(self):
        from .sample_data import download_sample_dialog

        download_sample_dialog(self.iface)

    def show_help(self):
        from .help_dialog import HelpDialog

        dlg = HelpDialog(self.iface.mainWindow())
        dlg.exec()
