# -*- coding: utf-8 -*-
"""Processing algorithms: check the stratigraphic boundary points before tracing, and apply the accepted
suggestions to a corrected copy of the points."""
import os

from qgis.core import (
    QgsCoordinateTransform,
    QgsFeature,
    QgsFields,
    QgsGeometry,
    QgsPointXY,
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingParameterBand,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterLayer,
    QgsProcessingParameterVectorLayer,
)
from qgis.PyQt.QtGui import QIcon

from .. import compat
from ..compat import is_null
from ..core import model_inputs as mi
from ..core import point_check as pc
from ..core.geom_utils import line_parts, polyline_xy
from ..core.tracer import CONTACT_I, CONTACT_U, DemGrid, parse_contact
from ..i18n import tr
from .alg_trace import ICON_DIR, _advanced, existing_field
from .styles import StylePostProcessor

APPLY_NO, APPLY_YES, APPLY_DELETE = 0, 1, 2


def contact_of(value):
    """(C / U / I or None, raw text): None when empty (taken as C) or not understood (reported)."""
    if value is None or is_null(value):
        return None, None
    raw = str(value).strip()
    if not raw or raw.lower() in ("null", "none"):
        return None, None
    c = parse_contact(raw)
    if c in (CONTACT_U, CONTACT_I):
        return c, raw
    t = raw.lower()
    if t[0] in ("c", "0") or "conform" in t or raw in ("整合", "整合接觸", "整合接触"):
        return "C", raw
    return None, raw


def _num(v):
    if v is None or is_null(v):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _lines(src, crs, context):
    out = []
    if src is None:
        return out
    xf = QgsCoordinateTransform(src.sourceCrs(), crs, context.transformContext())
    for feat in src.getFeatures():
        g = feat.geometry()
        if g is None or g.isEmpty():
            continue
        g.transform(xf)
        for part in line_parts(g):
            out.append([(p.x(), p.y()) for p in polyline_xy(part)])
    return out


def issue_fields():
    fields = QgsFields()
    fields.append(compat.field_int("src_fid"))
    fields.append(compat.field_string("check", 4))
    fields.append(compat.field_string("severity", 10))
    fields.append(compat.field_string("message", 254))
    fields.append(compat.field_string("unit_u", 20))
    fields.append(compat.field_string("unit_d", 20))
    fields.append(compat.field_double("dip"))
    fields.append(compat.field_double("dip_dir"))
    fields.append(compat.field_string("contact", 10))
    fields.append(compat.field_string("sug_u", 20))
    fields.append(compat.field_string("sug_d", 20))
    fields.append(compat.field_double("sug_dip"))
    fields.append(compat.field_double("sug_dir"))
    fields.append(compat.field_string("sug_contact", 1))
    fields.append(compat.field_int("apply"))
    return fields


class _PointFields(object):
    """Field parameters shared by the check and the apply algorithms."""
    POINTS = "POINTS"
    DIP = "DIP_FIELD"
    AZIMUTH = "AZIMUTH_FIELD"
    AZIMUTH_TYPE = "AZIMUTH_TYPE"
    UPPER = "UPPER_FIELD"
    LOWER = "LOWER_FIELD"
    OVERTURNED = "OVERTURNED_FIELD"
    CONTACT = "CONTACT_FIELD"

    def _add_point_params(self, overturned=True):
        self.addParameter(QgsProcessingParameterFeatureSource(self.POINTS, tr("p_points"), [compat.TYPE_VECTOR_POINT]))
        self.addParameter(QgsProcessingParameterField(self.DIP, tr("p_dip"), "dip", self.POINTS, compat.FIELD_NUMERIC))
        self.addParameter(QgsProcessingParameterField(self.AZIMUTH, tr("p_azimuth"), "dip_dir", self.POINTS,
                                                      compat.FIELD_NUMERIC))
        self.addParameter(QgsProcessingParameterEnum(self.AZIMUTH_TYPE, tr("p_azimuth_type"),
                                                     [tr("opt_dipdir"), tr("opt_strike")], False, 0))
        self.addParameter(QgsProcessingParameterField(self.UPPER, tr("p_upper"), "unit_code_u", self.POINTS,
                                                      compat.FIELD_ANY))
        self.addParameter(QgsProcessingParameterField(self.LOWER, tr("p_lower"), "unit_code_d", self.POINTS,
                                                      compat.FIELD_ANY))
        if overturned:
            self.addParameter(QgsProcessingParameterField(self.OVERTURNED, tr("p_overturned"), "overturned",
                                                          self.POINTS, compat.FIELD_ANY, optional=True))
        self.addParameter(QgsProcessingParameterField(self.CONTACT, tr("p_contact"), "contact", self.POINTS,
                                                      compat.FIELD_ANY, optional=True))

    def group(self):
        return tr("group_name")

    def groupId(self):  # noqa: N802
        return "geomapping"

    def icon(self):
        return QIcon(os.path.join(ICON_DIR, "check.svg"))


class CheckPointsAlgorithm(_PointFields, QgsProcessingAlgorithm):
    DEM = "DEM"
    BAND = "DEM_BAND"
    STRAT = "STRAT_TABLE"
    S_UNIT = "STRAT_UNIT_FIELD"
    S_ORDER = "STRAT_ORDER_FIELD"
    S_SERIES = "STRAT_SERIES_FIELD"
    S_KIND = "STRAT_KIND_FIELD"
    FAULTS = "FAULTS"
    FOLDS = "FOLDS"
    BEDDING = "BEDDING"
    BED_DIP = "BEDDING_DIP_FIELD"
    BED_AZ = "BEDDING_AZIMUTH_FIELD"
    RADIUS = "RADIUS"
    DUP = "DUPLICATE_DISTANCE"
    MISFIT = "MISFIT"
    OUTPUT = "OUTPUT"

    def name(self):
        return "checkboundarypoints"

    def displayName(self):  # noqa: N802
        return tr("alg_check")

    def shortHelpString(self):  # noqa: N802
        return tr("help_check")

    def createInstance(self):  # noqa: N802
        return CheckPointsAlgorithm()

    def initAlgorithm(self, config=None):  # noqa: N802
        self._add_point_params()
        self.addParameter(QgsProcessingParameterRasterLayer(self.DEM, tr("p_dem")))
        self.addParameter(QgsProcessingParameterBand(self.BAND, tr("p_band"), 1, self.DEM))
        self.addParameter(QgsProcessingParameterVectorLayer(self.STRAT, tr("q_strat"), [compat.TYPE_VECTOR_ANY],
                                                            optional=True))
        self.addParameter(QgsProcessingParameterField(self.S_UNIT, tr("m_unit"), "unit_code", self.STRAT,
                                                      compat.FIELD_ANY, optional=True))
        self.addParameter(QgsProcessingParameterField(self.S_ORDER, tr("m_order"), "strat_order", self.STRAT,
                                                      compat.FIELD_NUMERIC, optional=True))
        self.addParameter(QgsProcessingParameterField(self.S_SERIES, tr("m_series"), "series", self.STRAT,
                                                      compat.FIELD_NUMERIC, optional=True))
        self.addParameter(QgsProcessingParameterField(self.S_KIND, tr("m_kind"), "kind", self.STRAT,
                                                      compat.FIELD_ANY, optional=True))
        self.addParameter(QgsProcessingParameterFeatureSource(self.FAULTS, tr("p_faults"), [compat.TYPE_VECTOR_LINE],
                                                              optional=True))
        self.addParameter(QgsProcessingParameterFeatureSource(self.FOLDS, tr("q_folds"), [compat.TYPE_VECTOR_LINE],
                                                              optional=True))
        self.addParameter(QgsProcessingParameterFeatureSource(self.BEDDING, tr("q_bedding"),
                                                              [compat.TYPE_VECTOR_POINT], optional=True))
        self.addParameter(QgsProcessingParameterField(self.BED_DIP, tr("p_dip"), "dip", self.BEDDING,
                                                      compat.FIELD_NUMERIC, optional=True))
        self.addParameter(QgsProcessingParameterField(self.BED_AZ, tr("p_azimuth"), "dip_dir", self.BEDDING,
                                                      compat.FIELD_NUMERIC, optional=True))
        self.addParameter(_advanced(QgsProcessingParameterNumber(self.RADIUS, tr("q_radius"), compat.NUM_DOUBLE, 0.0,
                                                                 minValue=0.0)))
        self.addParameter(_advanced(QgsProcessingParameterNumber(self.DUP, tr("q_dup"), compat.NUM_DOUBLE, 10.0,
                                                                 minValue=0.0)))
        self.addParameter(_advanced(QgsProcessingParameterNumber(self.MISFIT, tr("q_misfit"), compat.NUM_DOUBLE,
                                                                 80.0, minValue=1.0)))
        self.addParameter(QgsProcessingParameterFeatureSink(self.OUTPUT, tr("q_output"), QgsProcessing.TypeVectorPoint))

    def processAlgorithm(self, parameters, context, feedback):  # noqa: N802
        source = self.parameterAsSource(parameters, self.POINTS, context)
        if source is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, self.POINTS))
        dem_layer = self.parameterAsRasterLayer(parameters, self.DEM, context)
        if dem_layer is None or dem_layer.providerType() != "gdal":
            raise QgsProcessingException(tr("msg_dem_file"))
        crs = dem_layer.crs()
        f_dip = self.parameterAsString(parameters, self.DIP, context)
        f_az = self.parameterAsString(parameters, self.AZIMUTH, context)
        strike = self.parameterAsEnum(parameters, self.AZIMUTH_TYPE, context) == 1
        f_up = self.parameterAsString(parameters, self.UPPER, context)
        f_lo = self.parameterAsString(parameters, self.LOWER, context)
        f_ov = existing_field(source, self.parameterAsString(parameters, self.OVERTURNED, context))
        f_ct = existing_field(source, self.parameterAsString(parameters, self.CONTACT, context))

        xf = QgsCoordinateTransform(source.sourceCrs(), crs, context.transformContext())
        back = QgsCoordinateTransform(crs, source.sourceCrs(), context.transformContext())
        pts, raw = [], {}
        for feat in source.getFeatures():
            g = feat.geometry()
            if g is None or g.isEmpty():
                continue
            g.transform(xf)
            p = g.asPoint() if not g.isMultipart() else g.asMultiPoint()[0]
            dip, az = _num(feat[f_dip]), _num(feat[f_az])
            if az is not None and strike:
                az = (az + 90.0) % 360.0
            c, rc = contact_of(feat[f_ct]) if f_ct else (None, None)
            ov = False
            if f_ov and not is_null(feat[f_ov]):
                ov = str(feat[f_ov]).strip().lower() in ("1", "y", "yes", "true", "t", "倒轉", "倒转")
            u = None if is_null(feat[f_up]) else feat[f_up]
            d = None if is_null(feat[f_lo]) else feat[f_lo]
            pts.append(pc.Pt(feat.id(), p.x(), p.y(), dip, az, u, d, c, ov, rc))
            raw[feat.id()] = (feat[f_up], feat[f_lo], feat[f_dip], feat[f_az], feat[f_ct] if f_ct else None)

        # stratigraphic table: unit code, order (1 = oldest), series, kind (from a geology map or any table)
        table, unit_geom, unit_polys = {}, {}, []
        strat = self.parameterAsVectorLayer(parameters, self.STRAT, context)
        if strat is not None:
            fu = existing_field(strat, self.parameterAsString(parameters, self.S_UNIT, context))
            fo = existing_field(strat, self.parameterAsString(parameters, self.S_ORDER, context))
            fs = existing_field(strat, self.parameterAsString(parameters, self.S_SERIES, context))
            fk = existing_field(strat, self.parameterAsString(parameters, self.S_KIND, context))
            if fu and fo:
                sx = QgsCoordinateTransform(strat.crs(), crs, context.transformContext())
                for feat in strat.getFeatures():
                    code, o = feat[fu], _num(feat[fo])
                    if is_null(code) or o is None:
                        continue
                    code = str(code).strip()
                    s = _num(feat[fs]) if fs else None
                    k = str(feat[fk]).strip().lower() if fk and not is_null(feat[fk]) else "sed"
                    k = "fill" if k.startswith(("fill", "inset")) else ("ign" if k.startswith("ign") else "sed")
                    table.setdefault(code, (o, int(s) if s is not None else 1, k))
                    g = feat.geometry()
                    if g is not None and not g.isEmpty():
                        g = QgsGeometry(g)
                        g.transform(sx)
                        if code not in unit_geom:
                            unit_geom[code] = g.pointOnSurface()
                        if g.type() == compat.GEOM_POLYGON:
                            unit_polys.append((g, code))
                if table:
                    feedback.pushInfo(tr("q_msg_table", n=len(table)))
                else:
                    feedback.pushWarning(tr("q_msg_table_empty", layer=strat.name()))
            else:
                feedback.pushWarning(tr("q_msg_table_fields"))
        if not table:
            feedback.pushInfo(tr("q_msg_no_table"))

        # measured bedding attitudes (optional), same azimuth convention as the points
        bedding = []
        bsrc = self.parameterAsSource(parameters, self.BEDDING, context)
        if bsrc is not None:
            bd = existing_field(bsrc, self.parameterAsString(parameters, self.BED_DIP, context))
            ba = existing_field(bsrc, self.parameterAsString(parameters, self.BED_AZ, context))
            if bd and ba:
                bx = QgsCoordinateTransform(bsrc.sourceCrs(), crs, context.transformContext())
                # the series of each bed from the map (only beds of the point's series are compared)
                pidx = mi.polygon_index(unit_polys) if unit_polys else None
                for feat in bsrc.getFeatures():
                    g = feat.geometry()
                    dip, az = _num(feat[bd]), _num(feat[ba])
                    if g is None or g.isEmpty() or dip is None or az is None:
                        continue
                    g.transform(bx)
                    q = g.asPoint() if not g.isMultipart() else g.asMultiPoint()[0]
                    code = mi.unit_at(unit_polys, pidx, q.x(), q.y()) if pidx is not None else None
                    # bedding measured where the map shows a valley fill or an intrusion is in the bedrock below
                    ser = table[code][1] if code in table and table[code][2] == "sed" else None
                    bedding.append((q.x(), q.y(), dip, (az + 90.0) % 360.0 if strike else az, ser))
                feedback.pushInfo(tr("q_msg_bedding", n=len(bedding)))
            else:
                feedback.pushWarning(tr("m_msg_nofields", layer=bsrc.sourceName()))
        dem = DemGrid(dem_layer.source(), self.parameterAsInt(parameters, self.BAND, context))
        radius = self.parameterAsDouble(parameters, self.RADIUS, context) or None
        issues = pc.check_points(pts, table or None, dem.sample,
                                 _lines(self.parameterAsSource(parameters, self.FAULTS, context), crs, context),
                                 _lines(self.parameterAsSource(parameters, self.FOLDS, context), crs, context),
                                 radius=radius, dup_dist=self.parameterAsDouble(parameters, self.DUP, context),
                                 tol_misfit=self.parameterAsDouble(parameters, self.MISFIT, context),
                                 bedding=bedding)

        fields = issue_fields()
        sink, dest_id = self.parameterAsSink(parameters, self.OUTPUT, context, fields, compat.WKB_POINT,
                                             source.sourceCrs())
        if sink is None:
            raise QgsProcessingException(self.invalidSinkError(parameters, self.OUTPUT))
        counts = {}
        for it in issues:
            counts[it.code] = counts.get(it.code, 0) + 1
            f = QgsFeature(fields)
            if it.pt is not None:
                g = QgsGeometry.fromPointXY(QgsPointXY(it.pt.x, it.pt.y))
            else:
                g = unit_geom.get(it.args.get("code"))
            if g is not None:
                g = QgsGeometry(g)
                g.transform(back)
                f.setGeometry(g)
            r = raw.get(it.fid, (None,) * 5)
            s = it.sug
            sug_dir = s.get("dd")
            if sug_dir is not None and strike:
                sug_dir = (sug_dir - 90.0) % 360.0
            f.setAttributes([
                it.fid, it.code, tr("q_sev_" + it.severity), tr("q_" + it.code, **it.args)[:254],
                None if is_null(r[0]) else str(r[0]), None if is_null(r[1]) else str(r[1]),
                _num(r[2]), _num(r[3]), None if r[4] is None or is_null(r[4]) else str(r[4]),
                s.get("u"), s.get("d"), s.get("dip"), sug_dir, s.get("contact"), APPLY_NO])
            sink.addFeature(f)
        n_pts = len({it.fid for it in issues if it.fid is not None})
        if not issues:
            feedback.pushInfo(tr("q_msg_none", t=len(pts)))
        else:
            feedback.pushInfo(tr("q_msg_done", n=len(issues), p=n_pts, t=len(pts),
                                 c=", ".join("%s %d" % kv for kv in sorted(counts.items())) or "-"))
        if context.willLoadLayerOnCompletion(dest_id):
            context.layerToLoadOnCompletionDetails(dest_id).setPostProcessor(StylePostProcessor.create("check"))
        return {self.OUTPUT: dest_id}


class ApplyFixesAlgorithm(_PointFields, QgsProcessingAlgorithm):
    ISSUES = "ISSUES"
    OUTPUT = "OUTPUT"

    def name(self):
        return "applypointfixes"

    def displayName(self):  # noqa: N802
        return tr("alg_apply")

    def shortHelpString(self):  # noqa: N802
        return tr("help_apply")

    def createInstance(self):  # noqa: N802
        return ApplyFixesAlgorithm()

    def initAlgorithm(self, config=None):  # noqa: N802
        self._add_point_params(overturned=False)
        self.addParameter(QgsProcessingParameterFeatureSource(self.ISSUES, tr("q_issues"), [compat.TYPE_VECTOR_ANY]))
        self.addParameter(QgsProcessingParameterFeatureSink(self.OUTPUT, tr("q_fixed"), QgsProcessing.TypeVectorPoint))

    def processAlgorithm(self, parameters, context, feedback):  # noqa: N802
        source = self.parameterAsSource(parameters, self.POINTS, context)
        issues = self.parameterAsSource(parameters, self.ISSUES, context)
        if source is None or issues is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, self.POINTS if source is None else self.ISSUES))
        for k in ("src_fid", "apply"):
            if issues.fields().indexOf(k) < 0:
                raise QgsProcessingException(tr("q_msg_not_issues"))
        fmap = {"u": self.parameterAsString(parameters, self.UPPER, context),
                "d": self.parameterAsString(parameters, self.LOWER, context),
                "dip": self.parameterAsString(parameters, self.DIP, context),
                "dd": self.parameterAsString(parameters, self.AZIMUTH, context),
                "contact": existing_field(source, self.parameterAsString(parameters, self.CONTACT, context))}
        fields = QgsFields(source.fields())
        add_contact = not fmap["contact"]
        if add_contact:
            fmap["contact"] = "contact"
            if fields.indexOf("contact") < 0:
                fields.append(compat.field_string("contact", 1))
        if fields.indexOf("qc_fix") < 0:
            fields.append(compat.field_string("qc_fix", 60))
        changes, delete = {}, set()
        n_yes = 0
        for f in issues.getFeatures():
            a, fid = _num(f["apply"]), f["src_fid"]
            if a is None or is_null(fid):
                continue
            fid = int(fid)
            if int(a) == APPLY_DELETE:
                delete.add(fid)
                continue
            if int(a) != APPLY_YES:
                continue
            n_yes += 1
            ch = changes.setdefault(fid, ({}, []))
            for key, col in (("u", "sug_u"), ("d", "sug_d"), ("dip", "sug_dip"), ("dd", "sug_dir"),
                             ("contact", "sug_contact")):
                if issues.fields().indexOf(col) >= 0 and not is_null(f[col]) and f[col] not in ("", None):
                    ch[0][key] = f[col]
            ch[1].append(str(f["check"]) if issues.fields().indexOf("check") >= 0 else "?")
        sink, dest_id = self.parameterAsSink(parameters, self.OUTPUT, context, fields, source.wkbType(),
                                             source.sourceCrs())
        if sink is None:
            raise QgsProcessingException(self.invalidSinkError(parameters, self.OUTPUT))
        n_changed = n_deleted = 0
        for feat in source.getFeatures():
            if feat.id() in delete:
                n_deleted += 1
                continue
            out = QgsFeature(fields)
            out.setGeometry(feat.geometry())
            attrs = list(feat.attributes()) + [None] * (len(fields) - len(feat.attributes()))
            ch = changes.get(feat.id())
            if ch:
                for key, val in ch[0].items():
                    i = fields.indexOf(fmap[key])
                    if i >= 0:
                        attrs[i] = val
                attrs[fields.indexOf("qc_fix")] = ",".join(sorted(set(ch[1])))
                n_changed += 1
            out.setAttributes(attrs)
            sink.addFeature(out)
        feedback.pushInfo(tr("q_msg_applied", n=n_changed, d=n_deleted, a=n_yes))
        return {self.OUTPUT: dest_id}
