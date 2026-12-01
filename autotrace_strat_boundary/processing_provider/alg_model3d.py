# -*- coding: utf-8 -*-
"""Processing algorithm: 3D geological model and geological sections."""
import math
import os
import time

import numpy as np
from qgis.core import (
    QgsCategorizedSymbolRenderer,
    QgsCoordinateTransform,
    QgsGeometry,
    QgsPointXY,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingOutputString,
    QgsProcessingParameterBand,
    QgsProcessingParameterBoolean,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
    QgsProcessingParameterFolderDestination,
    QgsProcessingParameterString,
    QgsProcessingOutputFile,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterLayer,
    QgsProcessingParameterVectorLayer,
    QgsProcessingParameterMultipleLayers,
    QgsProcessingUtils,
    QgsLineString,
    QgsPoint,
    QgsRectangle,
)
from qgis.PyQt.QtGui import QIcon

from .. import compat
from ..compat import is_null
from ..core import export3d, model_inputs as mi, model_outputs as mo, model_writer as mw
from ..core.geom_utils import line_parts, polygon_parts
from ..core.model3d import Fault, GeoModel, Unit
from ..core.tracer import CONTACT_C, extend_covered_faults, parse_contact
from ..i18n import current_language, tr
from .alg_trace import ICON_DIR, _advanced, existing_field

PALETTE = ["#f4a582", "#fddbc7", "#d1e5f0", "#92c5de", "#b8e186", "#fee08b", "#c2a5cf", "#e6f598",
           "#fdae61", "#abdda4", "#d6604d", "#4393c3"]


def _num(v, default=None):
    if is_null(v):
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def unit_colors(layer, field):
    """unit code -> '#rrggbb' from a categorized renderer on *field*."""
    out = {}
    r = layer.renderer() if layer is not None else None
    if isinstance(r, QgsCategorizedSymbolRenderer) and r.classAttribute() == field:
        for c in r.categories():
            if c.symbol() is not None and not is_null(c.value()):
                out[str(c.value())] = c.symbol().color().name()
    return out


class BuildModel3DAlgorithm(QgsProcessingAlgorithm):
    GEOLOGY = "GEOLOGY"
    UNIT = "UNIT_FIELD"
    NAME = "NAME_FIELD"
    ORDER = "ORDER_FIELD"
    SERIES = "SERIES_FIELD"
    THICK = "THICK_FIELD"
    KIND = "KIND_FIELD"
    DEM = "DEM"
    BAND = "DEM_BAND"
    FAULTS = "FAULTS"
    F_DIP = "FAULT_DIP_FIELD"
    F_DIPDIR = "FAULT_DIPDIR_FIELD"
    F_DEFAULT_DIP = "FAULT_DEFAULT_DIP"
    F_DEFAULT_DIP_REV = "FAULT_DEFAULT_DIP_REVERSE"
    ATT = "ATTITUDES"
    A_DIP = "ATT_DIP_FIELD"
    A_AZ = "ATT_AZIMUTH_FIELD"
    A_UNIT = "ATT_UNIT_FIELD"
    A_OVER = "ATT_OVERTURNED_FIELD"
    ATT2 = "ATTITUDES2"
    B_DIP = "ATT2_DIP_FIELD"
    B_AZ = "ATT2_AZIMUTH_FIELD"
    B_UNIT = "ATT2_UNIT_FIELD"
    B_OVER = "ATT2_OVERTURNED_FIELD"
    AZ_TYPE = "AZIMUTH_TYPE"
    SECTIONS = "SECTIONS"
    CONTACT_LINES = "CONTACT_LINES"
    BOREHOLES = "BOREHOLES"
    BH_DEPTH = "BH_DEPTH_FIELD"
    BH_ELEV = "BH_ELEV_FIELD"
    BH_UPPER = "BH_UPPER_FIELD"
    BH_LOWER = "BH_LOWER_FIELD"
    S_NAME = "SECTION_NAME_FIELD"
    CELL = "CELL_SIZE"
    DEPTH = "MODEL_DEPTH"
    VE = "VERTICAL_EXAGGERATION"
    USE_THICK = "USE_THICKNESS"
    FOLDS = "FOLDS"
    FO_TREND = "FOLD_TREND_FIELD"
    FO_PLUNGE = "FOLD_PLUNGE_FIELD"
    FO_TYPE = "FOLD_TYPE_FIELD"
    FO_NAME = "FOLD_NAME_FIELD"
    OPEN = "OPEN_VIEWER"
    OPEN_SEC = "OPEN_SECTIONS"
    FOLDER = "OUTPUT_FOLDER"
    PREFIX = "FILE_PREFIX"
    CAD = "CAD_FORMATS"
    OUTPUT = "OUTPUT_GPKG"
    VIEWER = "VIEWER_HTML"
    SEC_PROJECT = "SECTIONS_PROJECT"
    CAD_OPTIONS = ["DXF (polyface mesh)", "OBJ + MTL", "STL"]
    FILES = "CAD_FILES"
    DRAPE = "DRAPE_LAYERS"
    DRAPE_PX = "DRAPE_RESOLUTION"

    def name(self):
        return "buildmodel3d"

    def displayName(self):  # noqa: N802
        return tr("alg_model3d")

    def group(self):
        return tr("group_name")

    def groupId(self):  # noqa: N802
        return "geomapping"

    def shortHelpString(self):  # noqa: N802
        return tr("help_model3d")

    def icon(self):
        return QIcon(os.path.join(ICON_DIR, "model3d.svg"))

    def createInstance(self):  # noqa: N802
        return BuildModel3DAlgorithm()

    # ------------------------------------------------------------------ parameters
    def initAlgorithm(self, config=None):  # noqa: N802
        P = self.addParameter
        P(QgsProcessingParameterVectorLayer(self.GEOLOGY, tr("m_geology"), [compat.TYPE_VECTOR_POLYGON]))
        P(QgsProcessingParameterField(self.UNIT, tr("m_unit"), "unit_code", self.GEOLOGY, compat.FIELD_ANY))
        P(QgsProcessingParameterField(self.ORDER, tr("m_order"), "strat_order", self.GEOLOGY, compat.FIELD_NUMERIC,
                                      optional=True))
        P(QgsProcessingParameterField(self.NAME, tr("m_name"), "unit_name", self.GEOLOGY, compat.FIELD_ANY,
                                      optional=True))
        P(QgsProcessingParameterField(self.SERIES, tr("m_series"), "series", self.GEOLOGY, compat.FIELD_NUMERIC,
                                      optional=True))
        P(QgsProcessingParameterField(self.THICK, tr("m_thick"), "thick_m", self.GEOLOGY, compat.FIELD_NUMERIC,
                                      optional=True))
        P(QgsProcessingParameterField(self.KIND, tr("m_kind"), "kind", self.GEOLOGY, compat.FIELD_ANY, optional=True))
        P(QgsProcessingParameterRasterLayer(self.DEM, tr("p_dem")))
        P(QgsProcessingParameterBand(self.BAND, tr("p_band"), 1, self.DEM))
        P(QgsProcessingParameterFeatureSource(self.FAULTS, tr("p_faults"), [compat.TYPE_VECTOR_LINE], optional=True))
        P(QgsProcessingParameterField(self.F_DIP, tr("m_fdip"), "dip", self.FAULTS, compat.FIELD_NUMERIC, optional=True))
        P(QgsProcessingParameterField(self.F_DIPDIR, tr("m_fdipdir"), "dip_dir", self.FAULTS, compat.FIELD_NUMERIC,
                                      optional=True))
        P(_advanced(QgsProcessingParameterNumber(self.F_DEFAULT_DIP, tr("m_fdefault"), compat.NUM_DOUBLE, 80.0,
                                                 minValue=1.0, maxValue=90.0)))
        P(_advanced(QgsProcessingParameterNumber(self.F_DEFAULT_DIP_REV, tr("m_fdefault_rev"), compat.NUM_DOUBLE,
                                                 45.0, minValue=1.0, maxValue=90.0)))
        P(QgsProcessingParameterFeatureSource(self.FOLDS, tr("m_folds"), [compat.TYPE_VECTOR_LINE], optional=True))
        P(QgsProcessingParameterField(self.FO_TREND, tr("m_ftrend"), "trend", self.FOLDS, compat.FIELD_NUMERIC,
                                      optional=True))
        P(QgsProcessingParameterField(self.FO_PLUNGE, tr("m_fplunge"), "plunge", self.FOLDS, compat.FIELD_NUMERIC,
                                      optional=True))
        P(QgsProcessingParameterField(self.FO_TYPE, tr("m_ftype"), "type", self.FOLDS, compat.FIELD_ANY, optional=True))
        P(QgsProcessingParameterField(self.FO_NAME, tr("m_fname"), "label", self.FOLDS, compat.FIELD_ANY,
                                      optional=True))
        P(QgsProcessingParameterFeatureSource(self.ATT, tr("m_att"), [compat.TYPE_VECTOR_POINT], optional=True))
        P(QgsProcessingParameterField(self.A_DIP, tr("p_dip"), "dip", self.ATT, compat.FIELD_NUMERIC, optional=True))
        P(QgsProcessingParameterField(self.A_AZ, tr("p_azimuth"), "dip_dir", self.ATT, compat.FIELD_NUMERIC,
                                      optional=True))
        P(QgsProcessingParameterField(self.A_UNIT, tr("m_aunit"), "unit_code", self.ATT, compat.FIELD_ANY, optional=True))
        P(QgsProcessingParameterField(self.A_OVER, tr("p_overturned"), "overturned", self.ATT, compat.FIELD_ANY,
                                      optional=True))
        P(QgsProcessingParameterFeatureSource(self.ATT2, tr("m_att2"), [compat.TYPE_VECTOR_POINT], optional=True))
        P(QgsProcessingParameterField(self.B_DIP, tr("p_dip"), "dip", self.ATT2, compat.FIELD_NUMERIC, optional=True))
        P(QgsProcessingParameterField(self.B_AZ, tr("p_azimuth"), "dip_dir", self.ATT2, compat.FIELD_NUMERIC,
                                      optional=True))
        P(QgsProcessingParameterField(self.B_UNIT, tr("m_aunit"), "unit_code_u", self.ATT2, compat.FIELD_ANY,
                                      optional=True))
        P(QgsProcessingParameterField(self.B_OVER, tr("p_overturned"), "overturned", self.ATT2, compat.FIELD_ANY,
                                      optional=True))
        P(QgsProcessingParameterEnum(self.AZ_TYPE, tr("p_azimuth_type"), [tr("opt_dipdir"), tr("opt_strike")],
                                     False, 0))
        P(QgsProcessingParameterFeatureSource(self.BOREHOLES, tr("m_boreholes"), [compat.TYPE_VECTOR_POINT],
                                              optional=True))
        P(QgsProcessingParameterField(self.BH_DEPTH, tr("m_bh_depth"), "depth", self.BOREHOLES, compat.FIELD_NUMERIC,
                                      optional=True))
        P(_advanced(QgsProcessingParameterField(self.BH_ELEV, tr("m_bh_elev"), "elev", self.BOREHOLES,
                                                compat.FIELD_NUMERIC, optional=True)))
        P(QgsProcessingParameterField(self.BH_UPPER, tr("m_bh_upper"), "unit_u", self.BOREHOLES, compat.FIELD_ANY,
                                      optional=True))
        P(QgsProcessingParameterField(self.BH_LOWER, tr("m_bh_lower"), "unit_d", self.BOREHOLES, compat.FIELD_ANY,
                                      optional=True))
        P(QgsProcessingParameterFeatureSource(self.SECTIONS, tr("m_sections"), [compat.TYPE_VECTOR_LINE],
                                              optional=True))
        P(QgsProcessingParameterFeatureSource(self.CONTACT_LINES, tr("m_contact_lines"), [compat.TYPE_VECTOR_LINE],
                                              optional=True))
        P(QgsProcessingParameterField(self.S_NAME, tr("m_sname"), "name", self.SECTIONS, compat.FIELD_ANY,
                                      optional=True))
        P(QgsProcessingParameterNumber(self.VE, tr("m_ve"), compat.NUM_DOUBLE, 1.0, minValue=0.1, maxValue=20.0))
        P(QgsProcessingParameterNumber(self.CELL, tr("m_cell"), compat.NUM_DOUBLE, 0.0, minValue=0.0))
        P(QgsProcessingParameterNumber(self.DEPTH, tr("m_depth"), compat.NUM_DOUBLE, 0.0, minValue=0.0))
        P(_advanced(QgsProcessingParameterBoolean(self.USE_THICK, tr("m_usethick"), True)))
        P(QgsProcessingParameterMultipleLayers(self.DRAPE, tr("m_drape"), compat.TYPE_MAP_LAYER, optional=True))
        P(_advanced(QgsProcessingParameterNumber(self.DRAPE_PX, tr("m_drape_px"), compat.NUM_INT, 2048,
                                                 minValue=256, maxValue=8192)))
        P(QgsProcessingParameterFolderDestination(self.FOLDER, tr("m_folder")))
        P(QgsProcessingParameterString(self.PREFIX, tr("m_prefix"), "model3d"))
        P(QgsProcessingParameterEnum(self.CAD, tr("m_cad"), self.CAD_OPTIONS, True, [0, 1], optional=True))
        P(QgsProcessingParameterBoolean(self.OPEN_SEC, tr("m_open_sec"), True))
        P(QgsProcessingParameterBoolean(self.OPEN, tr("m_open"), True))
        self.addOutput(QgsProcessingOutputFile(self.OUTPUT, tr("m_out")))
        self.addOutput(QgsProcessingOutputFile(self.VIEWER, tr("m_out_html")))
        self.addOutput(QgsProcessingOutputFile(self.SEC_PROJECT, tr("m_sec_project")))
        self.addOutput(QgsProcessingOutputString("SECTION_PROJECTS", tr("m_sec_project")))
        self.addOutput(QgsProcessingOutputString(self.FILES, tr("m_files")))

    # ------------------------------------------------------------------ helpers
    def _attitudes(self, parameters, context, src_key, f_dip, f_az, f_unit, f_over, crs, topo, code_idx,
                   polys, pidx, strike, feedback):
        src = self.parameterAsSource(parameters, src_key, context)
        if src is None:
            return []
        dip_f = existing_field(src, self.parameterAsString(parameters, f_dip, context))
        az_f = existing_field(src, self.parameterAsString(parameters, f_az, context))
        if not dip_f or not az_f:
            feedback.pushWarning(tr("m_msg_nofields", layer=src.sourceName()))
            return []
        unit_f = existing_field(src, self.parameterAsString(parameters, f_unit, context))
        over_f = existing_field(src, self.parameterAsString(parameters, f_over, context))
        contact_f = existing_field(src, "contact")
        xf = QgsCoordinateTransform(src.sourceCrs(), crs, context.transformContext())
        out = []
        n_unconf = 0
        for feat in src.getFeatures():
            g = feat.geometry()
            dip, az = _num(feat[dip_f]), _num(feat[az_f])
            if g is None or g.isEmpty() or dip is None or az is None:
                continue
            if contact_f and parse_contact(None if is_null(feat[contact_f]) else feat[contact_f]) != CONTACT_C:
                n_unconf += 1  # unconformity points are not bedding attitudes
                continue
            g.transform(xf)
            p = g.asPoint() if not g.isMultipart() else g.asMultiPoint()[0]
            ov = False
            if over_f and not is_null(feat[over_f]):
                try:
                    ov = int(feat[over_f]) != 0
                except (TypeError, ValueError):
                    ov = str(feat[over_f]).strip().lower() in ("y", "yes", "true", "t")
            n = mi.attitude_normal(dip, az + (90.0 if strike else 0.0), ov)
            ui = code_idx.get(str(feat[unit_f])) if unit_f and not is_null(feat[unit_f]) else None
            if ui is None:
                ui = mi.unit_at(polys, pidx, p.x(), p.y())
            out.append((p.x(), p.y(), float(topo(p.x(), p.y())), n[0], n[1], n[2], ui))
        if n_unconf:
            feedback.pushInfo(tr("m_msg_skip_unconf", n=n_unconf, layer=src.sourceName()))
        return out

    @staticmethod
    def _unit_samples(geoms, code_idx, units, topo, extent, size, max_pts=400):
        """{unit index: (n, 3) ground points on a grid inside the unit's map polygons} (bedded units only)."""
        cell = size / 150.0
        gt = (extent[0], cell, 0.0, extent[3], 0.0, -cell)
        shape = (int(math.ceil((extent[3] - extent[1]) / cell)), int(math.ceil((extent[2] - extent[0]) / cell)))
        out = {}
        for code, ui in code_idx.items():
            if units[ui].kind != "sed":
                continue
            m = mi.rasterize_mask([g for g, c in geoms if c == code], gt, shape)
            r, c = np.nonzero(m)
            if len(r) < 5:
                continue
            if len(r) > max_pts:
                k = np.linspace(0, len(r) - 1, max_pts).astype(int)
                r, c = r[k], c[k]
            x = gt[0] + (c + 0.5) * cell
            y = gt[3] - (r + 0.5) * cell
            out[ui] = np.column_stack([x, y, topo(x, y)])
        return out

    def prepareAlgorithm(self, parameters, context, feedback):  # noqa: N802
        """Main thread: clone the map layers to drape, so they can be rendered in the worker thread."""
        self._drape = []
        for lyr in self.parameterAsLayerList(parameters, self.DRAPE, context) or []:
            c = lyr.clone()
            if c is not None:
                self._drape.append(c)
        return True

    # ------------------------------------------------------------------ main
    def processAlgorithm(self, parameters, context, feedback):  # noqa: N802
        t_start = time.time()
        log = feedback.pushInfo
        geo = self.parameterAsVectorLayer(parameters, self.GEOLOGY, context)
        if geo is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, self.GEOLOGY))
        crs = geo.crs()
        if crs.isGeographic():
            raise QgsProcessingException(tr("msg_geographic"))
        f_unit = self.parameterAsString(parameters, self.UNIT, context)
        fget = {k: existing_field(geo, self.parameterAsString(parameters, p, context))
                for k, p in (("name", self.NAME), ("order", self.ORDER), ("series", self.SERIES),
                             ("thick", self.THICK), ("kind", self.KIND))}
        colors = unit_colors(geo, f_unit)

        # units and polygons
        info, geoms = {}, []
        for feat in geo.getFeatures():
            code = feat[f_unit]
            g = feat.geometry()
            if is_null(code) or g is None or g.isEmpty():
                continue
            code = str(code)
            d = info.setdefault(code, {})
            for k, f in fget.items():
                if f and k not in d and not is_null(feat[f]):
                    d[k] = feat[f]
            for part in polygon_parts(g):
                geoms.append((part, code))
        if not info:
            raise QgsProcessingException(tr("m_msg_nounits"))
        if not fget["order"]:
            feedback.pushWarning(tr("m_msg_noorder"))
        codes = sorted(info, key=lambda c: (_num(info[c].get("order"), 1e9), c))
        units = []
        for i, c in enumerate(codes):
            d = info[c]
            units.append(Unit(c, str(d.get("name", c)), _num(d.get("order"), i + 1),
                              int(_num(d.get("series"), 1)), _num(d.get("thick")), d.get("kind", "sed"),
                              colors.get(c, PALETTE[i % len(PALETTE)])))
        code_idx = {u.code: i for i, u in enumerate(units)}
        polys = [(g, code_idx[c]) for g, c in geoms]
        pidx = mi.polygon_index(polys)

        # extent and DEM
        dem = self.parameterAsRasterLayer(parameters, self.DEM, context)
        if dem is None or dem.providerType() != "gdal":
            raise QgsProcessingException(tr("msg_dem_file"))
        ext = QgsRectangle(geo.extent())
        dem_ext = QgsCoordinateTransform(dem.crs(), crs, context.transformContext()).transformBoundingBox(dem.extent())
        ext = ext.intersect(dem_ext)
        if ext.isEmpty():
            raise QgsProcessingException(tr("m_msg_noextent"))
        extent = (ext.xMinimum(), ext.yMinimum(), ext.xMaximum(), ext.yMaximum())
        size = max(ext.width(), ext.height())
        cell = self.parameterAsDouble(parameters, self.CELL, context) or size / 40.0
        log(tr("m_msg_cell", cell="%.1f" % cell))
        topo = mi.read_topography(dem.source(), self.parameterAsInt(parameters, self.BAND, context), extent,
                                  None if dem.crs() == crs else crs.toWkt(), max_cells=400)
        # default depth: 4 x the relief (at least 1000 m), at most 0.35 x the map size
        depth = self.parameterAsDouble(parameters, self.DEPTH, context) or min(
            0.35 * size, max(1000.0, 4.0 * (topo.max - topo.min)))
        zbase = topo.min - depth

        # faults
        faults, fault_geoms = [], []
        fsrc = self.parameterAsSource(parameters, self.FAULTS, context)
        if fsrc is not None:
            xf = QgsCoordinateTransform(fsrc.sourceCrs(), crs, context.transformContext())
            fd = existing_field(fsrc, self.parameterAsString(parameters, self.F_DIP, context))
            fa = existing_field(fsrc, self.parameterAsString(parameters, self.F_DIPDIR, context))
            dflt = self.parameterAsDouble(parameters, self.F_DEFAULT_DIP, context)
            dflt_rev = self.parameterAsDouble(parameters, self.F_DEFAULT_DIP_REV, context)
            fname = next((f.name() for f in fsrc.fields() if f.name().lower() in ("name", "名稱", "fault_name")), "")
            ftext = [f.name() for f in fsrc.fields()]  # type / note / code may tell normal or reverse
            # pieces of the same fault (same name and attitude) that join end to end are merged into one fault,
            # so a fault digitized in many short pieces is not modelled as many faults
            pieces = []
            for k, feat in enumerate(fsrc.getFeatures()):
                g = feat.geometry()
                if g is None or g.isEmpty():
                    continue
                g.transform(xf)
                fault_geoms.append(g)
                nm = str(feat[fname]).strip() if fname and not is_null(feat[fname]) else "F%d" % (k + 1)
                dip = _num(feat[fd]) if fd else None
                dd = _num(feat[fa]) if fa else None
                kind = mi.fault_kind(*[feat[t] for t in ftext if not is_null(feat[t])])
                pieces.extend(((nm, dip, dd, kind), part) for part in line_parts(g))
            # the type of a fault is that of its name: one piece marked reverse (e.g. with a sawtooth symbol note)
            # makes the whole fault reverse
            kinds = {}
            for (nm, _d, _a, kind), _p in pieces:
                if kind:
                    kinds[nm] = mi.FAULT_REVERSE if mi.FAULT_REVERSE in (kind, kinds.get(nm)) else kind
            pieces = [((nm, d_, a_, kinds.get(nm)), g) for (nm, d_, a_, _k), g in pieces]
            # a fault ending at a younger cover (overlap unconformity) continues beneath it: its end is extended
            # to the next fault or the map edge, so it still offsets the older units there
            sed_series = [u.series for u in units if u.kind == "sed"]
            base_sid = min(sed_series) if sed_series else 1
            # (younger series above an overlap unconformity; thin valley fills / terraces are not covers here)
            cover_polys = [g for g, ui in polys if units[ui].kind == "sed" and units[ui].series > base_sid]
            covers = []
            if cover_polys:  # outline of the whole cover (no inner contacts between cover units)
                outline = QgsGeometry.unaryUnion(cover_polys).convertToType(compat.GEOM_LINE, True)
                if outline is not None and not outline.isEmpty():
                    covers = [outline]
            fcell0 = max(size / 2000.0, 2.0)
            ext_parts, n_ext = extend_covered_faults([p for _, p in pieces], covers, ext, fcell0,
                                                     max(5.0 * fcell0, 30.0))
            if n_ext and len(ext_parts) == len(pieces):
                log(tr("m_msg_fault_covered", n=n_ext))
                pieces = [(key, g) for (key, _), g in zip(pieces, ext_parts)]
            groups = {}
            for key, g in pieces:
                groups.setdefault(key, []).append(g)
            n_pieces = sum(len(v) for v in groups.values())
            # Bennison ch. 5 / Simpson: the younger beds lie on the downthrow side; a normal fault dips towards the
            # downthrow side (conventionally 80-85 degrees when its dip is not known), a reverse fault towards the
            # upthrow side at a lower angle. The map gives the downthrow side, the type comes from the fault
            # record (normal when not stated, as in the books); missing dips and dip directions follow from them.
            side_dist = max(2.0 * fcell0, 0.02 * size, 30.0)
            series_polys = {}
            for g, ui in polys:
                if units[ui].kind == "sed" and units[ui].series > base_sid:
                    series_polys.setdefault(units[ui].series, []).append(g)
            series_union = {sid: QgsGeometry.unaryUnion(gl) for sid, gl in series_polys.items()}
            unit_polys = {}
            for g, ui in polys:
                unit_polys.setdefault(ui, []).append(g)
            unit_union = {ui: QgsGeometry.unaryUnion(gl) for ui, gl in unit_polys.items()}
            n_derived = 0
            for (nm, dip, dd, kind), gs in groups.items():
                merged = QgsGeometry.unaryUnion(gs).mergeLines() if len(gs) > 1 else gs[0]
                traces = [t for t in mi.trace_xy(merged) if len(t) >= 2]
                for j, tr_pts in enumerate(traces):
                    ys = mi.younger_side(tr_pts, polys, pidx, units, side_dist)
                    rx, ry = mi.trace_right_normal(tr_pts)
                    k_ = kind or mi.FAULT_NORMAL
                    dip_j = dip if dip is not None else (dflt_rev if k_ == mi.FAULT_REVERSE else dflt)
                    dd_j = dd
                    if dd_j is None and ys:
                        # normal: dips towards the younger (downthrow) side; reverse: towards the older side
                        toward = ys if k_ == mi.FAULT_NORMAL else -ys
                        dd_j = math.degrees(math.atan2(toward * rx, toward * ry)) % 360.0
                        n_derived += 1
                    flt = Fault(nm if j == 0 else "%s_%d" % (nm, j + 1), tr_pts, dip_j, dd_j, topo)
                    flt.label = nm  # the name shown; the internal name stays unique per piece
                    flt.kind = k_
                    if ys:
                        hx, hy = flt.dip_vec  # horizontal direction of the hanging wall
                        flt.sense = 1 if (hx * ys * rx + hy * ys * ry) > 0 else -1
                    tl = QgsGeometry.fromPolylineXY([QgsPointXY(x, y) for x, y in tr_pts])
                    flt.series_cut = {base_sid} | {sid for sid, u in series_union.items()
                                                   if tl.intersection(u).length() > 2.0 * fcell0}
                    # units the fault trace cuts on the map (valley fills / terraces are cut only if the map
                    # shows the fault crossing them)
                    flt.units_cut = {ui for ui, ug in unit_union.items() if tl.intersection(ug).length() > 2.0 * fcell0}
                    faults.append(flt)
            if n_pieces != len(faults):
                log(tr("m_msg_fault_merge", n=n_pieces, m=len(faults)))
            if faults:
                log(tr("m_msg_fault_rules", n=len(faults), d=n_derived,
                       s=sum(1 for f in faults if f.sense), dn="%g" % dflt, dr="%g" % dflt_rev))

        # valley fills are often narrow: their outline is rasterized on a grid finer than the topography
        fcell = max(size / 2000.0, 2.0)
        fgt = (extent[0], fcell, 0.0, extent[3], 0.0, -fcell)
        fshape = (int(math.ceil((extent[3] - extent[1]) / fcell)), int(math.ceil((extent[2] - extent[0]) / fcell)))
        fills = {code_idx[c]: (mi.rasterize_mask([g for g, cc in geoms if cc == c], fgt, fshape), fgt)
                 for c in codes if units[code_idx[c]].kind == "fill"}
        if fills:
            log(tr("m_msg_fills", units=", ".join(units[i].code for i in fills)))
        # map conditioning of unconformities: a younger series is absent in every column where the map shows a
        # unit of an older series at the ground (it was eroded there), so the model and sections honour the map
        sed_sids = sorted({u.series for u in units if u.kind == "sed"})
        covers = {}
        for sid in sed_sids[1:]:
            older = [g for g, cc in geoms if units[code_idx[cc]].kind == "sed" and units[code_idx[cc]].series < sid]
            if older:
                covers[sid] = (~mi.rasterize_mask(older, fgt, fshape), fgt)
        if covers:
            log(tr("m_msg_eroded", n=len(covers)))
        model = GeoModel(units, topo, extent, zbase, faults,
                         {code_idx[c]: [r for g, cc in geoms if cc == c for r in mi.rings_of(g)]
                          for c in codes if units[code_idx[c]].kind == "ign"}, log=log, fills=fills, covers=covers)
        strike = self.parameterAsEnum(parameters, self.AZ_TYPE, context) == 1
        grads = self._attitudes(parameters, context, self.ATT, self.A_DIP, self.A_AZ, self.A_UNIT, self.A_OVER,
                                crs, topo, code_idx, polys, pidx, strike, feedback)
        grads += self._attitudes(parameters, context, self.ATT2, self.B_DIP, self.B_AZ, self.B_UNIT, self.B_OVER,
                                 crs, topo, code_idx, polys, pidx, strike, feedback)
        folds = []
        osrc = self.parameterAsSource(parameters, self.FOLDS, context)
        if osrc is not None:
            xf = QgsCoordinateTransform(osrc.sourceCrs(), crs, context.transformContext())
            ft = existing_field(osrc, self.parameterAsString(parameters, self.FO_TREND, context))
            fp = existing_field(osrc, self.parameterAsString(parameters, self.FO_PLUNGE, context))
            fy = existing_field(osrc, self.parameterAsString(parameters, self.FO_TYPE, context))
            fn = existing_field(osrc, self.parameterAsString(parameters, self.FO_NAME, context))
            if not fn:
                fn = next((f.name() for f in osrc.fields() if f.name().lower() in ("name", "名稱", "fold_name")), "")
            text_fields = [f.name() for f in osrc.fields()]  # type / name / note / code may tell the fold sense
            # folds constrain the oldest series (the folded strata below the unconformities): a constraint that falls
            # on a valley fill or a cover unit of a younger series is given to the youngest unit of that series
            sed = [u for u in units if u.kind == "sed"]
            base_sid = min(u.series for u in sed) if sed else 1
            base_top = max((i for i, u in enumerate(units) if u.kind == "sed" and u.series == base_sid),
                           key=lambda i: units[i].order, default=None)
            real = list(grads)
            n_fold_pts = 0
            n_sense = 0
            for k, feat in enumerate(osrc.getFeatures()):
                g = feat.geometry()
                if g is None or g.isEmpty():
                    continue
                g.transform(xf)
                trend = _num(feat[ft]) if ft else None
                plunge = _num(feat[fp], 0.0) if fp else 0.0
                kind = str(feat[fy]) if fy and not is_null(feat[fy]) else ""
                nm = str(feat[fn]).strip() if fn and not is_null(feat[fn]) else ""
                sense = mi.fold_sense(kind, *[feat[t] for t in text_fields if not is_null(feat[t])])
                if not kind and sense:
                    kind = tr("m_fold_anticline") if sense > 0 else tr("m_fold_syncline")
                name = nm or kind or "fold %d" % (k + 1)
                n_sense += bool(sense)
                traces = mi.trace_xy(g)
                pts = mi.fold_constraints(traces, trend, plunge, topo, cell * 2.0, polys, pidx, sense=sense, real=real)
                pts = [p[:6] + ((p[6] if p[6] is not None and units[p[6]].kind == "sed" and
                                 units[p[6]].series == base_sid else base_top),) for p in pts]
                n_fold_pts += len(pts)
                grads += pts
                folds.append(dict(name=name, kind=kind, trend=trend, plunge=plunge, traces=traces, geom=g))
            log(tr("m_msg_folds", n=len(folds), p=n_fold_pts))
            if n_sense:
                log(tr("m_msg_fold_limbs", n=n_sense))
        contacts = mi.contacts_from_geology(polys, fault_geoms, topo, cell * 0.75, cell * 0.5)
        n_map_contacts = len(contacts)
        # boreholes (three-point problems, depth to a contact): each record is a contact between two units at a
        # depth below the collar (ground from the DEM) or at a given elevation
        bsrc = self.parameterAsSource(parameters, self.BOREHOLES, context)
        if bsrc is not None:
            fdep = existing_field(bsrc, self.parameterAsString(parameters, self.BH_DEPTH, context))
            fel = existing_field(bsrc, self.parameterAsString(parameters, self.BH_ELEV, context))
            fup = existing_field(bsrc, self.parameterAsString(parameters, self.BH_UPPER, context))
            flo = existing_field(bsrc, self.parameterAsString(parameters, self.BH_LOWER, context))
            n_bh = 0
            if (fdep or fel) and fup and flo:
                xf = QgsCoordinateTransform(bsrc.sourceCrs(), crs, context.transformContext())
                for feat in bsrc.getFeatures():
                    g = feat.geometry()
                    if g is None or g.isEmpty() or is_null(feat[fup]) or is_null(feat[flo]):
                        continue
                    ua, ub = code_idx.get(str(feat[fup]).strip()), code_idx.get(str(feat[flo]).strip())
                    if ua is None or ub is None:
                        continue
                    g.transform(xf)
                    p = g.asPoint() if not g.isMultipart() else g.asMultiPoint()[0]
                    z = _num(feat[fel]) if fel else None
                    if z is None and fdep:
                        d = _num(feat[fdep])
                        if d is None:
                            continue
                        z = float(topo(p.x(), p.y())) - d
                    if z is None:
                        continue
                    contacts.append((p.x(), p.y(), z, ua, ub))
                    n_bh += 1
            log(tr("m_msg_boreholes", n=n_bh))
        log(tr("m_msg_inputs", u=len(units), c=len(contacts), a=len(grads), f=len(faults)))
        # contacts shown by the data (map contacts off the faults, boreholes, boundary points): in the sections, a
        # contact between adjacent units that no data shows is not drawn (nor the units below it)
        known = mi.known_contact_pairs(polys, fault_geoms, max(size / 2000.0, 2.0) * 2.0)
        lsrc = self.parameterAsSource(parameters, self.CONTACT_LINES, context)
        if lsrc is not None:  # predicted / edited boundary lines (unit_u above unit_d)
            fu3 = next((n for n in ("unit_u", "unit_code_u", "U_Stratum") if lsrc.fields().indexOf(n) >= 0), "")
            fl3 = next((n for n in ("unit_d", "unit_code_d", "D_Stratum") if lsrc.fields().indexOf(n) >= 0), "")
            if fu3 and fl3:
                for feat in lsrc.getFeatures():
                    a_, b_ = code_idx.get(str(feat[fu3]).strip()), code_idx.get(str(feat[fl3]).strip())
                    if a_ is not None and b_ is not None and a_ != b_:
                        known.add(frozenset((a_, b_)))
        known |= {frozenset((c[3], c[4])) for c in contacts[n_map_contacts:]}
        asrc2 = self.parameterAsSource(parameters, self.ATT2, context)
        if asrc2 is not None:
            fu2 = existing_field(asrc2, self.parameterAsString(parameters, self.B_UNIT, context))
            fl2 = next((n for n in ("unit_code_d", "unit_d", "D_Stratum", "lower") if asrc2.fields().indexOf(n) >= 0), "")
            if fu2 and fl2:
                for feat in asrc2.getFeatures():
                    a_, b_ = code_idx.get(str(feat[fu2]).strip()), code_idx.get(str(feat[fl2]).strip())
                    if a_ is not None and b_ is not None and a_ != b_:
                        known.add(frozenset((a_, b_)))
        model.known_pairs = known
        model.map_unit = lambda x, y: mi.unit_at(polys, pidx, x, y)  # unit on the map (sections: outcrops)
        unk = mo.unknown_interfaces(model)
        if unk:
            log(tr("m_msg_unknown_contacts", p=", ".join("%s/%s" % (units[b].code, units[a].code) for _s, a, b in unk)))
        feedback.setProgress(5)
        if feedback.isCanceled():
            return {}
        try:
            model.build(contacts, grads, self.parameterAsBool(parameters, self.USE_THICK, context),
                        unit_samples=self._unit_samples(geoms, code_idx, units, topo, extent, size))
        except ValueError as e:
            raise QgsProcessingException(str(e))
        for w in model.warnings:
            feedback.pushWarning(w)
        feedback.setProgress(20)

        # surface agreement with the map (quality figure)
        xs = np.linspace(extent[0], extent[2], 80)[1:-1]
        ys = np.linspace(extent[1], extent[3], 80)[1:-1]
        X, Y = np.meshgrid(xs, ys)
        X, Y = X.ravel(), Y.ravel()
        U = model.unit_index(X, Y, topo(X, Y) - 0.5, clip_topo=False)
        truth = np.array([mi.unit_at(polys, pidx, x, y) for x, y in zip(X, Y)], dtype=object)
        truth = np.array([-9 if t is None else t for t in truth], dtype=int)
        agree = float(((U == truth) & (truth >= 0)).sum()) / max(1, int((truth >= 0).sum())) * 100.0
        log(tr("m_msg_agree", p="%.1f" % agree))

        # geometry
        solids = mo.unit_solids(model, cell, progress=lambda f: feedback.setProgress(20 + 30 * f))
        if feedback.isCanceled():
            return {}
        view_cell = max(cell, size / 40.0)
        view_solids = solids if view_cell == cell else mo.unit_solids(model, view_cell)
        hz = mo.horizons(model, cell)
        fplanes = mo.fault_planes(model, cell)
        tv, tf, tu = mo.terrain(model, n=150)
        feedback.setProgress(60)

        # sections
        sections = []
        ssrc = self.parameterAsSource(parameters, self.SECTIONS, context)
        if ssrc is not None:
            xf = QgsCoordinateTransform(ssrc.sourceCrs(), crs, context.transformContext())
            sn = existing_field(ssrc, self.parameterAsString(parameters, self.S_NAME, context))
            for k, feat in enumerate(ssrc.getFeatures()):
                g = feat.geometry()
                if g is None or g.isEmpty():
                    continue
                g.transform(xf)
                base = str(feat[sn]) if sn and not is_null(feat[sn]) else chr(ord("A") + k % 26)
                for j, part in enumerate(line_parts(g)):
                    pts = [(p.x(), p.y()) for p in part.asPolyline()]
                    if len(pts) >= 2:
                        sections.append(mo.Section(base if j == 0 else "%s%d" % (base, j + 1), pts))
        if not sections:
            mean = None
            if grads:
                hx = sum(g[3] for g in grads)
                hy = sum(g[4] for g in grads)
                if abs(hx) + abs(hy) > 1e-9:
                    mean = math.degrees(math.atan2(hx, hy)) % 360
            sections.append(mo.auto_section(model, mean))
            log(tr("m_msg_autosec"))
        ve = self.parameterAsDouble(parameters, self.VE, context)
        sec_res = [mo.section_raster(model, s) for s in sections]
        feedback.setProgress(70)

        # ------------------------------------------------------------ GeoPackage
        folder = self.parameterAsString(parameters, self.FOLDER, context)
        folder = self.parameterAsFileOutput(parameters, self.FOLDER, context) or folder
        prefix = export3d.safe_name(self.parameterAsString(parameters, self.PREFIX, context) or "model3d")
        if not os.path.isdir(folder):
            os.makedirs(folder)
        root = os.path.join(folder, prefix)
        out_path = root + ".gpkg"
        try:
            W = mw.GpkgWriter(out_path, crs)
        except OSError:
            raise QgsProcessingException(tr("m_msg_locked", path=out_path))
        ucol = [u.color for u in units]
        rows = []
        for ui, (v, f) in solids.items():
            u = units[ui]
            T = v[f]
            vol = float(abs(np.einsum("ij,ij->i", T[:, 0], np.cross(T[:, 1], T[:, 2])).sum()) / 6.0)
            rows.append((mw.geom_from_wkb(mw.triangles_wkb(v, f)),
                         [u.code, u.name, u.order, u.series, u.kind, u.color, len(f), vol]))
        W.add("units_3d", mw.wkb_type("mpz"), [("unit_code", "s"), ("unit_name", "s"), ("strat_order", "d"),
                                              ("series", "i"), ("kind", "s"), ("color", "s"), ("n_tri", "i"),
                                              ("volume_m3", "d")], rows)
        def ucode(i):  # unit below a horizon; none below the base of a younger series (unconformity)
            return units[i].code if i is not None else "unconformity"

        W.add("horizons_3d", mw.wkb_type("mpz"), [("series", "i"), ("unit_below", "s"), ("unit_above", "s"),
                                                 ("level", "d"), ("color", "s")],
              [(mw.geom_from_wkb(mw.triangles_wkb(v, f)),
                [sid, ucode(b), units[a].code, lv, units[a].color]) for sid, b, a, lv, v, f in hz])
        W.add("faults_3d", mw.wkb_type("mpz"), [("name", "s"), ("dip", "d")],
              [(mw.geom_from_wkb(mw.triangles_wkb(v, f)), [fl.label, fl.dip]) for fl, v, f in fplanes])
        trows = []
        for ui in sorted(set(tu.tolist())):
            if ui < 0:
                continue
            m = tu == ui
            trows.append((mw.geom_from_wkb(mw.triangles_wkb(tv, tf[m])), [units[ui].code, units[ui].color]))
        W.add("terrain_3d", mw.wkb_type("mpz"), [("unit_code", "s"), ("color", "s")], trows)

        # section sheets: each in its own local system (x = distance from 0, y = elevation x V.E.)
        sec_crs = crs  # values are local (x = distance, y = elevation); the CRS stays transformable
        sl_rows, fence_rows, viewer_secs, sheet_layers = [], [], [], []
        used_keys = set()
        for sec, res in zip(sections, sec_res):
            su_rows, sp_rows, sf_rows, fr_rows, lb_rows = [], [], [], [], []
            sx0 = 0.0                      # left edge of the section = distance 0
            sy0 = res["zbase"] * ve        # so that y = elevation x V.E. everywhere on the sheet
            sl_rows.append((QgsGeometry.fromPolylineXY([QgsPointXY(*p) for p in sec.pts]),
                            [sec.name, sec.title, sec.start, sec.end, sec.length]))
            per_unit = {}
            for ui, g in mw.section_polygons(res, sx0, sy0, ve):
                if ui < 0:
                    continue
                su_rows.append((g, [sec.name, units[ui].code, units[ui].name, units[ui].color]))
                per_unit.setdefault(ui, []).extend(mw.sheet_to_world(g, sec, sx0, sy0, res["zbase"], ve, res["ds"] * 4))
            for ui, gl in per_unit.items():
                fence_rows.append((QgsGeometry.collectGeometry(gl), [sec.name, units[ui].code, units[ui].color]))
            prof = res["profile"]
            sp_rows.append((QgsGeometry.fromPolylineXY(
                [QgsPointXY(sx0 + s, sy0 + (z - res["zbase"]) * ve) for s, z in prof]), [sec.name]))
            labelled = set()
            tick_f = max(sec.length, (res["ztop"] - res["zbase"]) * ve) * 0.03
            for flt, run in res["faults"]:
                sf_rows.append((QgsGeometry.fromPolylineXY(
                    [QgsPointXY(sx0 + s, sy0 + (z - res["zbase"]) * ve) for s, z in run]), [sec.name, flt.label]))
                # name above the upper end of the trace (once per fault): above the ground like the fold names
                # where the fault reaches the ground, next to the trace where it stays at depth
                if flt.label not in labelled:
                    labelled.add(flt.label)
                    s_t, z_t = max(run, key=lambda p: p[1])
                    zg = float(np.interp(s_t, res["profile"][:, 0], res["profile"][:, 1]))
                    up = tick_f * 1.4 if z_t >= zg - 2.0 * res["dz"] else tick_f * 0.6
                    lb_rows.append((QgsGeometry.fromPointXY(QgsPointXY(sx0 + s_t, sy0 + (z_t - res["zbase"]) * ve + up)),
                                    [sec.name, flt.label, "fault"]))
            sec_geom = QgsGeometry.fromPolylineXY([QgsPointXY(*p) for p in sec.pts])
            for fo in folds:
                cross = sec_geom.intersection(fo["geom"])
                if cross.isEmpty():
                    continue
                for part in (cross.asGeometryCollection() if cross.isMultipart() else [cross]):
                    if part.isEmpty() or part.type() != compat.GEOM_POINT:
                        continue
                    s_ch = sec_geom.lineLocatePoint(part)
                    zg = float(np.interp(s_ch, res["profile"][:, 0], res["profile"][:, 1]))
                    xg, yg = sx0 + s_ch, sy0 + (zg - res["zbase"]) * ve
                    tick = max(sec.length, (res["ztop"] - res["zbase"]) * ve) * 0.03
                    fr_rows.append((QgsGeometry.fromPolylineXY([QgsPointXY(xg, yg), QgsPointXY(xg, yg + tick)]),
                                    [sec.name, "fold"]))
                    lb_rows.append((QgsGeometry.fromPointXY(QgsPointXY(xg, yg + tick * 1.4)), [sec.name, fo["name"], "fold"]))
            title = tr("m_sec_title", a=sec.title, ve="%g" % ve)
            lines, labels = mw.section_annotations(sec, res, sx0, sy0, ve, title)
            fr_rows += [(g, [sec.name, k]) for g, k in lines]
            lb_rows += [(QgsGeometry.fromPointXY(p), [sec.name, t, k]) for p, t, k in labels]
            cx0, cy0 = (extent[0] + extent[2]) / 2.0, (extent[1] + extent[3]) / 2.0
            u_of = [float(c) / sec.length for c in sec.cum]
            viewer_secs.append(dict(name=sec.name, title=sec.title, start=sec.start, end=sec.end,
                                    ztop=res["ztop"], zbase=res["zbase"],
                                    pts=[[float(p[0] - cx0), float(p[1] - cy0), u] for p, u in zip(sec.pts, u_of)],
                                    img=mw.section_image(res, ucol)))
            key = export3d.safe_name(sec.title).strip("_") or "section"
            base_key, n = key, 2
            while key.lower() in used_keys:
                key, n = "%s_%d" % (base_key, n), n + 1
            used_keys.add(key.lower())
            names = {k: "section_%s_%s" % (key, k) for k in ("units", "profile", "faults", "frame", "labels")}
            W.add(names["units"], mw.wkb_type("mp"), [("section", "s"), ("unit_code", "s"), ("unit_name", "s"),
                                                      ("color", "s")],
                  [(QgsGeometry(g).makeValid() if not g.isGeosValid() else g, a_) for g, a_ in su_rows], crs=sec_crs)
            W.add(names["profile"], mw.wkb_type("ls"), [("section", "s")], sp_rows, crs=sec_crs)
            W.add(names["faults"], mw.wkb_type("ls"), [("section", "s"), ("fault", "s")], sf_rows, crs=sec_crs)
            W.add(names["frame"], mw.wkb_type("ls"), [("section", "s"), ("kind", "s")], fr_rows, crs=sec_crs)
            W.add(names["labels"], mw.wkb_type("pt"), [("section", "s"), ("text", "s"), ("kind", "s")], lb_rows,
                  crs=sec_crs)
            sheet_layers.append(dict(name=sec.name, title=sec.title, key=key, layers=names))
        frows = []
        for fo in folds:
            for tr_pts in fo["traces"]:
                arr = np.array(tr_pts)
                z = topo(arr[:, 0], arr[:, 1])
                frows.append((QgsGeometry(QgsLineString([QgsPoint(float(x), float(y), float(zz) + 1.0)
                                                         for (x, y), zz in zip(arr, z)])),
                              [fo["name"], fo["kind"], fo["trend"], fo["plunge"]]))
        if frows:
            W.add("fold_axes_3d", mw.wkb_type("lsz"), [("name", "s"), ("type", "s"), ("trend", "d"), ("plunge", "d")],
                  frows)
        W.add("section_lines", mw.wkb_type("ls"), [("name", "s"), ("title", "s"), ("start", "s"), ("end", "s"),
                                                  ("length_m", "d")], sl_rows)
        W.add("section_fences_3d", mw.wkb_type("mpz"), [("section", "s"), ("unit_code", "s"), ("color", "s")],
              fence_rows)
        info_rows = [("crs", crs.authid()), ("extent", "%.3f,%.3f,%.3f,%.3f" % extent), ("zbase", "%.2f" % zbase),
                     ("cell_size", "%.2f" % cell), ("vertical_exaggeration", "%g" % ve),
                     ("section_sheet_coordinates", "x = distance from the section start (m), y = elevation x V.E. (m)"),
                     ("surface_agreement_pct", "%.1f" % agree), ("contacts", str(len(contacts))),
                     ("attitudes", str(len(grads))), ("faults", str(len(faults))), ("folds", str(len(folds)))]
        for S in model.series:
            info_rows.append(("series_%s_levels" % S.sid, ", ".join("%.2f" % v for v in S.levels if v > -1e11)))
        if getattr(model, "est_thick", None):
            info_rows.append(("thickness_estimated_m", ", ".join("%s %.0f" % (units[i].code, t)
                                                                for i, t in sorted(model.est_thick.items()))))
        for k, w in enumerate(model.warnings):
            info_rows.append(("warning_%d" % (k + 1), w))
        W.add("model_info", mw.wkb_type("none"), [("key", "s"), ("value", "s")], [(None, r) for r in info_rows])
        feedback.setProgress(85)

        # ------------------------------------------------------------ CAD
        files = [out_path]
        meshes = [dict(name="unit_%s" % units[ui].code, color=units[ui].color, verts=v, faces=f)
                  for ui, (v, f) in solids.items()]
        meshes += [dict(name="fault_%s" % fl.name, color="#d62728", verts=v, faces=f) for fl, v, f in fplanes]
        meshes += [dict(name="horizon_%s_%s" % (ucode(b), units[a].code), color=units[a].color, verts=v, faces=f)
                   for sid, b, a, lv, v, f in hz]
        meshes.append(dict(name="terrain", color="#c8b48c", verts=tv, faces=tf))
        polylines = []
        for sec in sections:
            z = topo(sec.pts[:, 0], sec.pts[:, 1])
            polylines.append(("section_%s" % sec.title, "#000000",
                              [(float(x), float(y), float(zz)) for (x, y), zz in zip(sec.pts, z)]))
        for fo in folds:
            for tr_pts in fo["traces"]:
                arr = np.array(tr_pts)
                z = topo(arr[:, 0], arr[:, 1])
                polylines.append(("fold_%s" % fo["name"], "#7b3294",
                                  [(float(x), float(y), float(zz)) for (x, y), zz in zip(arr, z)]))
        results = {}
        # QGIS map draped on the terrain (viewer texture, OBJ texture, georeferenced PNG)
        map_uri, map_png = None, ""
        if getattr(self, "_drape", None):
            img = mw.render_map(self._drape, crs, extent, self.parameterAsInt(parameters, self.DRAPE_PX, context),
                                context.transformContext())
            map_png = root + "_map.png"
            img.save(map_png, "PNG")
            mw.write_world_file(map_png, extent, img)
            files += [map_png, os.path.splitext(map_png)[0] + ".pgw"]
            map_uri = mw.image_data_uri(img, "JPG", 88)
            log(tr("m_msg_drape", n=len(self._drape), w=img.width(), h=img.height()))
        terrain_mesh = meshes[-1]
        if map_png:
            terrain_mesh["uv"] = np.column_stack([(tv[:, 0] - extent[0]) / (extent[2] - extent[0]),
                                                  (tv[:, 1] - extent[1]) / (extent[3] - extent[1])])
            terrain_mesh["color"] = "#ffffff"
        cad = self.parameterAsEnums(parameters, self.CAD, context)
        if 0 in cad:
            files += export3d.write_dxf(root + ".dxf", meshes, polylines)
        if 1 in cad:
            if map_png:
                terrain_mesh["texture"] = map_png
            files += export3d.write_obj(root + ".obj", meshes)
        if 2 in cad:
            files += export3d.write_stl(root + ".stl", [m for m in meshes if m["name"].startswith("unit_")])
        feedback.setProgress(92)

        # ------------------------------------------------------------ viewer
        center = ((extent[0] + extent[2]) / 2.0, (extent[1] + extent[3]) / 2.0)
        vmesh = [mw.viewer_mesh("solid", units[ui].name, units[ui].color, v, f, center, unit=units[ui].code)
                 for ui, (v, f) in view_solids.items()]
        vmesh += [mw.viewer_mesh("horizon", "%s/%s" % (units[a].code, ucode(b)), units[a].color, v, f, center)
                  for sid, b, a, lv, v, f in hz]
        vmesh += [mw.viewer_mesh("fault", fl.label, "#d62728", v, f, center) for fl, v, f in fplanes]
        tcols = np.array([mw.hex_rgb(units[u].color) if u >= 0 else (200, 200, 200) for u in tu], dtype=np.uint8)
        vmesh.append(mw.viewer_mesh("terrain", "terrain", "#ffffff", tv, tf, center, face_colors=tcols))
        lang = current_language()
        vlines = []
        for fo in folds:
            col = "#7b3294" if "syn" in fo["kind"].lower() or "向" in fo["kind"] else "#c51b7d"
            for tr_pts in fo["traces"]:
                arr = np.array(tr_pts)
                z = topo(arr[:, 0], arr[:, 1]) + 3.0
                vlines.append(dict(kind="fold", name=fo["name"], color=col,
                                   pts=[[float(x - center[0]), float(y - center[1]), float(zz)]
                                        for (x, y), zz in zip(arr, z)]))
        data = dict(
            title=tr("m_viewer_title"), subtitle="%s · %s · %s %.1f%%" % (geo.name(), crs.authid(),
                                                                         tr("m_agree_short"), agree),
            units=[dict(code=u.code, name=u.name, color=u.color) for u in reversed(units)],
            meshes=vmesh, lines=vlines, sections=viewer_secs, warnings=model.warnings[:3], lang=lang,
            map_img=map_uri,
            extent=[extent[0] - center[0], extent[1] - center[1], extent[2] - center[0], extent[3] - center[1],
                    zbase, topo.max],
            text={k: tr("v_" + k) for k in ("h_units", "h_layers", "h_ve", "h_cut", "h_view", "top", "iso", "shot",
                                             "hint", "terrain", "sections", "faults", "horizons", "folds", "map",
                                             "cut_sec", "cut_none", "cut_left", "cut_right")},
        )
        viewer = root + "_viewer.html"
        mw.write_viewer(viewer, data)
        files.append(viewer)
        feedback.setProgress(100)
        log(tr("m_msg_done", s="%.0f" % (time.time() - t_start), n=len(files)))
        for f in files:
            log("  " + f)
        for sl in sheet_layers:
            sl["project"] = "%s_section_%s.qgz" % (root, sl["key"])
            files.append(sl["project"])
        sec_project = sheet_layers[0]["project"] if sheet_layers else ""
        self._post = dict(gpkg=out_path, viewer=viewer, folder=folder, sheets=sheet_layers, crs=sec_crs, ve=ve,
                          title=tr("m_sec_project_title", name=prefix), layers=list(W.layers), files=files,
                          open=self.parameterAsBool(parameters, self.OPEN, context),
                          open_sec=self.parameterAsBool(parameters, self.OPEN_SEC, context))
        results.update({self.OUTPUT: out_path, self.VIEWER: viewer, self.SEC_PROJECT: sec_project,
                        "SECTION_PROJECTS": ";".join(sl["project"] for sl in sheet_layers),
                        self.FILES: ";".join(files), self.FOLDER: folder})
        return results

    def postProcessAlgorithm(self, context, feedback):  # noqa: N802
        """Main thread. The current project is left untouched: the sections are written to a new
        project file and opened in a separate QGIS window; the 3D model opens in the HTML viewer."""
        post = getattr(self, "_post", None)
        if not post:
            return {}
        from qgis.PyQt.QtCore import QUrl
        from qgis.PyQt.QtGui import QDesktopServices

        from .section_project import open_in_new_qgis, write_section_project

        for k, sl in enumerate(post["sheets"]):
            try:
                write_section_project(post["gpkg"], sl["project"], post["crs"],
                                      tr("m_sec_project_title", name=sl["title"]), sl["layers"], post["ve"])
                feedback.pushInfo(tr("m_msg_secproj", path=sl["project"]))
                if k == 0 and post["open_sec"] and not open_in_new_qgis(sl["project"]):
                    feedback.pushWarning(tr("m_msg_secproj_manual", path=sl["project"]))
            except Exception as e:  # the model files are written already; report and continue
                feedback.reportError(str(e))
        if post["open"]:
            QDesktopServices.openUrl(QUrl.fromLocalFile(post["viewer"]))
        try:
            from qgis.utils import iface
        except ImportError:
            iface = None
        if iface is not None and iface.messageBar() is not None:
            from qgis.PyQt.QtWidgets import QPushButton

            folder = post["folder"]
            bar = iface.messageBar()
            widget = bar.createMessage(tr("alg_model3d"), tr("m_done_bar", n=len(post["files"]), folder=folder))
            btn = QPushButton(tr("m_open_folder"), widget)
            btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(folder)))
            widget.layout().addWidget(btn)
            bar.pushWidget(widget, compat._enum("Qgis.MessageLevel.Success", "Qgis.Success"), 20)
        return {}
