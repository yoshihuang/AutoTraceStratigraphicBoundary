"""Check the tools on every geomap-workbench case (case/workbench/cNN_*.zip, the page's own GeoPackage downloads).

For each case: DEM (TIN of the contours) -> boundary points along the shared edges of the original geology
(contact C / U / I, attitude of the nearest bedding) -> trace -> geology map (thick_m from the attitudes) ->
3D model and sections. Reported: map agreement (traced map vs original), 3D surface agreement, section-top
agreement with the original map along the section line.

usage: test_workbench.py [c01 c02 ...]      outputs in dev/out/wb/<case>
"""
import glob
import math
import os
import sqlite3
import sys
import zipfile

from qgis_env import *  # noqa: F401,F403
from processing.core.Processing import Processing
Processing.initialize()
import processing  # noqa: E402
import numpy as np  # noqa: E402
from osgeo import gdal  # noqa: E402
from qgis.core import (QgsApplication, QgsCoordinateTransformContext, QgsFeature, QgsField, QgsFields,  # noqa: E402
                       QgsGeometry, QgsPointXY, QgsVectorFileWriter, QgsVectorLayer, QgsWkbTypes)
from qgis.PyQt.QtCore import QVariant  # noqa: E402
from autotrace_strat_boundary.core.model_inputs import rasterize_mask  # noqa: E402
from autotrace_strat_boundary.processing_provider.provider import AutoTraceStratProvider  # noqa: E402

PROV = AutoTraceStratProvider()
QgsApplication.processingRegistry().addProvider(PROV)
from qgis.core import QgsFeatureRequest, QgsProcessingContext, QgsProcessingFeedback, QgsProject  # noqa: E402
CTX = QgsProcessingContext()
CTX.setProject(QgsProject.instance())
CTX.setInvalidGeometryCheck(QgsFeatureRequest.GeometryNoCheck)
FB = QgsProcessingFeedback()
if os.environ.get("VERBOSE"):
    class _FB(QgsProcessingFeedback):
        def pushInfo(self, m):
            print("  INFO:", m)

        def pushWarning(self, m):
            print("  WARN:", m)
    FB = _FB()
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "case", "workbench")
OUT = os.path.join(HERE, "out", "wb")
SPACING, SPACING_C = 300.0, 200.0


def extract(zpath, d):
    os.makedirs(d, exist_ok=True)
    gp = os.path.join(d, "data.gpkg")
    with zipfile.ZipFile(zpath) as z:
        n = [x for x in z.namelist() if x.lower().endswith(".gpkg")][0]
        with open(gp, "wb") as fh:
            fh.write(z.read(n))
    return gp


def make_dem(gpkg, out):
    contours = QgsVectorLayer(gpkg + "|layername=contours", "contours", "ogr")
    idx = contours.fields().indexOf("elev")
    ext = QgsVectorLayer(gpkg + "|layername=geology", "g", "ogr").extent()
    processing.run("qgis:tininterpolation", {
        "INTERPOLATION_DATA": "%s::~::0::~::%d::~::1" % (contours.source(), idx), "METHOD": 1,
        "EXTENT": "%f,%f,%f,%f [EPSG:3826]" % (ext.xMinimum(), ext.xMaximum(), ext.yMinimum(), ext.yMaximum()),
        "PIXEL_SIZE": 5.0, "OUTPUT": out}, feedback=FB, context=CTX)
    ds = gdal.Open(out, gdal.GA_Update)
    gdal.FillNodata(ds.GetRasterBand(1), None, 200, 0)
    ds = None


def mean_attitude(beds, xy, units, k=3):
    cand = sorted((b for b in beds if b[1] in units), key=lambda b: b[0].sqrDist(xy))[:k] or beds[:1]
    n = [0.0, 0.0, 0.0]
    for b in cand:
        w = 1.0 / max(math.sqrt(b[0].sqrDist(xy)), 1.0)
        d, a = math.radians(b[2]), math.radians(b[3])
        sgn = -1.0 if b[4] else 1.0
        n[0] += w * sgn * math.sin(d) * math.sin(a)
        n[1] += w * sgn * math.sin(d) * math.cos(a)
        n[2] += w * sgn * math.cos(d)
    h = math.hypot(n[0], n[1])
    ov = 1 if n[2] < 0 else 0
    if ov:
        n = [-v for v in n]
    return round(math.degrees(math.atan2(h, n[2])), 1), round(math.degrees(math.atan2(n[0], n[1])) % 360.0, 0), ov


def boundary_points(gpkg):
    geo = QgsVectorLayer(gpkg + "|layername=geology", "g", "ogr")
    bed = QgsVectorLayer(gpkg + "|layername=bedding", "b", "ogr")
    flt = QgsVectorLayer(gpkg + "|layername=faults", "f", "ogr")
    frame = QgsGeometry.fromRect(geo.extent()).convertToType(QgsWkbTypes.LineGeometry, False)
    faults = QgsGeometry.unaryUnion([f.geometry() for f in flt.getFeatures()]) if flt.featureCount() else None
    polys = [(f["unit_code"], int(f["strat_order"] or 0), int(f["series"] or 1), str(f["kind"] or "sed").lower(),
              f.geometry()) for f in geo.getFeatures() if f["unit_code"]]
    beds = [(f.geometry().asPoint(), f["unit_code"], float(f["dip"]), float(f["dip_dir"]), int(f["overturned"] or 0))
            for f in bed.getFeatures() if f["dip"] is not None]
    if not beds:
        return []
    pts = []
    for i in range(len(polys)):
        for j in range(i + 1, len(polys)):
            ui, oi, si, ki, gi = polys[i]
            uj, oj, sj, kj, gj = polys[j]
            if ui == uj or "ign" in (ki, kj) or "fill" in (ki, kj) or not gi.intersects(gj):
                continue
            shared = gi.intersection(gj)
            lines = shared.convertToType(QgsWkbTypes.LineGeometry, True) if shared.type() != QgsWkbTypes.LineGeometry else shared
            if lines is None or lines.isEmpty():
                continue
            (up, so_u), (lo, so_l) = sorted([(ui, (oi, si)), (uj, (oj, sj))], key=lambda t: -t[1][0])
            contact = "U" if so_u[1] != so_l[1] else "C"
            for part in lines.mergeLines().asGeometryCollection():
                L = part.length()
                if L < 60:
                    continue
                n = max(1, int(round(L / (SPACING_C if contact == "C" else SPACING))))
                for k in range(n):
                    p = part.interpolate(L * (k + 0.5) / n)
                    if (faults is not None and p.distance(faults) < 15) or p.distance(frame) < 40:
                        continue
                    xy = p.asPoint()
                    if contact == "U":
                        dip, ddir, ov = 0.0, 0.0, 0
                    else:
                        dip, ddir, ov = mean_attitude(beds, xy, {u for u, o, s_, k_, g in polys if s_ == so_u[1]})
                    pts.append((xy, dip, ddir, ov, up, lo, contact))
    for uf, of, sf, kf, gf in polys:  # valley fills: inset unconformity along the outline
        if kf != "fill":
            continue
        for part in gf.convertToType(QgsWkbTypes.LineGeometry, True).asGeometryCollection():
            L = part.length()
            for k in range(max(1, int(round(L / SPACING)))):
                d = L * (k + 0.5) / max(1, int(round(L / SPACING)))
                p = part.interpolate(d)
                if p.distance(frame) < 40:
                    continue
                q = part.interpolate(min(L, d + 2.0)).asPoint()
                xy = p.asPoint()
                tx, ty = q.x() - xy.x(), q.y() - xy.y()
                h = math.hypot(tx, ty) or 1.0
                for sgn in (1, -1):
                    probe = QgsGeometry.fromPointXY(QgsPointXY(xy.x() - sgn * ty / h * 8, xy.y() + sgn * tx / h * 8))
                    hit = [u for u, o, s_, k_, g in polys if u != uf and k_ == "sed" and g.contains(probe)]
                    if hit:
                        pts.append((xy, 0.0, 0.0, 0, uf, hit[0], "I"))
                        break
    return pts


def write_points(gpkg, pts):
    mem = QgsVectorLayer("Point?crs=EPSG:3826", "Stratigraphic_Boundary", "memory")
    mem.dataProvider().addAttributes([QgsField(n, t) for n, t in (
        ("dip", QVariant.Double), ("dip_dir", QVariant.Double), ("overturned", QVariant.Int),
        ("unit_code_u", QVariant.String), ("unit_code_d", QVariant.String), ("contact", QVariant.String))])
    mem.updateFields()
    feats = []
    for xy, dip, ddir, ov, up, lo, contact in pts:
        f = QgsFeature(mem.fields())
        f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(xy)))
        f.setAttributes([dip, ddir, ov, up, lo, contact])
        feats.append(f)
    mem.dataProvider().addFeatures(feats)
    opt = QgsVectorFileWriter.SaveVectorOptions()
    opt.driverName = "GPKG"
    opt.layerName = "Stratigraphic_Boundary"
    opt.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer
    QgsVectorFileWriter.writeAsVectorFormatV3(mem, gpkg, QgsCoordinateTransformContext(), opt)


def rasterize(lyr, demf):
    ref = gdal.Open(demf)
    gt, nx, ny = ref.GetGeoTransform(), ref.RasterXSize, ref.RasterYSize
    out = np.full((ny, nx), "", dtype=object)
    for f in lyr.getFeatures():
        if f["unit_code"]:
            out[rasterize_mask([f.geometry()], gt, (ny, nx))] = str(f["unit_code"])
    return out


def layer(gp, name):
    lyr = QgsVectorLayer(gp + "|layername=" + name, name, "ogr")
    return lyr if lyr.isValid() and lyr.featureCount() else None


def run(zpath):
    cid = os.path.basename(zpath)[:3]
    d = os.path.join(OUT, cid)
    gp = extract(zpath, d)
    demf = os.path.join(d, "DEM.tif")
    make_dem(gp, demf)
    pts = boundary_points(gp)
    if not pts:
        return cid, "no bedding / boundary points"
    write_points(gp, pts)
    truth_l = QgsVectorLayer(gp + "|layername=geology", "truth", "ogr")
    ign = {f["unit_code"] for f in truth_l.getFeatures() if str(f["kind"]).lower() == "ign"}
    truth = rasterize(truth_l, demf)
    faults = layer(gp, "faults")
    e = truth_l.extent()
    if os.environ.get("ORIG3D"):  # 3D from the original map, as the web app imports it (no tracing)
        return run3d(cid, d, gp, demf, truth_l, ign, truth_l, float("nan"), {})
    r = processing.run("autotracestrat:tracestratboundary", {
        "POINTS": gp + "|layername=Stratigraphic_Boundary", "DIP_FIELD": "dip", "AZIMUTH_FIELD": "dip_dir",
        "UPPER_FIELD": "unit_code_u", "LOWER_FIELD": "unit_code_d", "OVERTURNED_FIELD": "overturned",
        "CONTACT_FIELD": "contact", "FIT_UNCONFORMITY": True, "DEM": demf, "FAULTS": faults, "FOLDS": None if os.environ.get("NOFOLD") else layer(gp, "fold_axes"),
        "OUTPUT": os.path.join(d, "trace.gpkg"), "SUBCROP": os.path.join(d, "subcrop.gpkg")}, feedback=FB, context=CTX)
    g = processing.run("autotracestrat:buildgeology", {
        "BOUNDARIES": r["OUTPUT"], "CONTACT_FIELD": "contact", "FAULTS": faults, "SNAP_TOLERANCE": 10.0,
        "ATTITUDES": gp + "|layername=Stratigraphic_Boundary", "DEM": demf,
        "UNIT_POINTS": None if os.environ.get("NOUNITPTS") else gp + "|layername=bedding",  # as the plugin dialog
        "UNIT_FIELD": "unit_code",
        "EXTENT": "%f,%f,%f,%f [EPSG:3826]" % (e.xMinimum(), e.xMaximum(), e.yMinimum(), e.yMaximum()),
        "OUTPUT": os.path.join(d, "geology.gpkg"), "DANGLES": "TEMPORARY_OUTPUT"}, feedback=FB, context=CTX)
    geo = QgsVectorLayer(g["OUTPUT"], "geology", "ogr")
    pred = rasterize(geo, demf)
    mask = ~np.isin(truth, list(ign) + [""])
    agree = (pred[mask] == truth[mask]).mean() * 100 if mask.any() else float("nan")
    thick = {f["unit_code"]: f["thick_m"] for f in geo.getFeatures() if f["unit_code"] and f["thick_m"]}
    return run3d(cid, d, gp, demf, truth_l, ign, geo, agree, thick)


def run3d(cid, d, gp, demf, truth_l, ign, geo, agree, thick):
    params = {"GEOLOGY": geo, "DEM": demf, "ATTITUDES": gp + "|layername=bedding",
              "ATTITUDES2": None if os.environ.get("NOATT2") else gp + "|layername=Stratigraphic_Boundary",
              "VERTICAL_EXAGGERATION": 1,
              "OUTPUT_FOLDER": os.path.join(d, "m"), "FILE_PREFIX": "model3d", "CAD_FORMATS": [],
              "OPEN_VIEWER": False, "OPEN_SECTIONS": False}
    for key, name in (("FAULTS", "faults"), ("FOLDS", "fold_axes"), ("SECTIONS", "section_line")):
        lyr = layer(gp, name)
        if lyr is not None:
            params[key] = lyr
    try:
        m = processing.run("autotracestrat:buildmodel3d", params, feedback=FB, context=CTX)
    except Exception as ex:  # report and continue
        return cid, "2D %.1f%% | 3D failed: %s" % (agree, str(ex)[:120])
    c = sqlite3.connect(m["OUTPUT_GPKG"])
    surf = dict(c.execute("select key, value from model_info")).get("surface_agreement_pct")
    # section top vs the original map
    top = "-"
    secs = [n for (n,) in c.execute("select table_name from gpkg_contents") if n.startswith("section_") and n.endswith("_units")]
    sl = layer(gp, "section_line")
    if secs and sl is not None:
        line = next(sl.getFeatures()).geometry()
        su = [(f["unit_code"], f.geometry()) for f in QgsVectorLayer(m["OUTPUT_GPKG"] + "|layername=" + secs[0], "s", "ogr").getFeatures()]
        pg = next(QgsVectorLayer(m["OUTPUT_GPKG"] + "|layername=" + secs[0].replace("_units", "_profile"), "p", "ogr").getFeatures()).geometry()
        tp = [(f["unit_code"], f.geometry()) for f in truth_l.getFeatures() if f["unit_code"] and f["unit_code"] not in ign]
        ok = n = 0
        L = line.length()
        for i in range(1, 200):
            x = L * i / 200.0
            cut = QgsGeometry.fromPolylineXY([QgsPointXY(x, -1e6), QgsPointXY(x, 1e6)]).intersection(pg)
            if cut.isEmpty():
                continue
            yg = max(v.y() for v in cut.vertices())
            probe = QgsGeometry.fromPointXY(QgsPointXY(x, yg - 1.0))
            s_u = next((u for u, gg in su if gg.contains(probe)), None)
            pt = QgsGeometry.fromPointXY(line.interpolate(x).asPoint())
            mu = next((u for u, gg in tp if gg.contains(pt)), None)
            if mu is None:
                continue
            n += 1
            ok += s_u == mu
        top = "%.1f%%" % (100.0 * ok / max(n, 1))
    nf = "-"
    if secs:
        fl = secs[0].replace("_units", "_faults")
        nf = ",".join(sorted({str(r_[0]) for r_ in c.execute('select fault from "%s"' % fl)})) or "none"
    return cid, "map %.1f%% | 3D surface %s%% | section top %s | section faults %s | thick_m %s" % (
        agree, surf, top, nf, ", ".join("%s %.0f" % (k, v) for k, v in sorted(thick.items())) or "-")


if __name__ == "__main__":
    want = sys.argv[1:]
    for z in sorted(glob.glob(os.path.join(SRC, "c*_gpkg.zip"))):
        if want and os.path.basename(z)[:3] not in want:
            continue
        try:
            cid, msg = run(z)
        except Exception as ex:
            cid, msg = os.path.basename(z)[:3], "FAILED %s" % str(ex)[:160]
        print("[%s] %s" % (cid, msg))
        sys.stdout.flush()
