"""Unconformity samples from the geomap-workbench cases c21 and c22 (case/c21.zip, case/c22.zip).

  c21  angular unconformity and outliers: Z1-Z3 (series 2) cap the hills over A1-A5 (series 1, dip 35 / 115)
  c22  folds and a fault below an unconformity: Y1-Y2 (series 2) over folded M1-M5 (series 1), fault F1

For each case (-> dev/out/unconformity_samples/<case>; copy the result into an extracted sample folder and run
make_sample.py --from <folder> to put it into the plugin):
  * data.gpkg   the workbench GeoPackage (all layers and styles) + layer Stratigraphic_Boundary
  * DEM.tif     5 m DEM interpolated (TIN) from the contours
  * <case>.qgz  QGIS project; README.txt
Stratigraphic_Boundary: points along the shared boundaries of the geology polygons (about every 300 m on unconformities, 200 m on bedding contacts), upper =
younger unit (strat_order), contact = U where the series differ (dip 0, fitted by the plugin), else C with the attitude
of the nearest bedding point of the two units.
"""
import math
import os
import shutil
import tempfile
import zipfile

from qgis_env import *  # noqa: F401,F403
from processing.core.Processing import Processing
Processing.initialize()
import processing  # noqa: E402
import numpy as np  # noqa: E402
from osgeo import gdal, ogr  # noqa: E402
from qgis.core import (QgsCategorizedSymbolRenderer, QgsFeature, QgsFillSymbol, QgsField, QgsFields, QgsGeometry,  # noqa: E402
                       QgsHillshadeRenderer, QgsMarkerSymbol, QgsPalLayerSettings, QgsPointXY, QgsProject,
                       QgsRasterLayer, QgsRendererCategory, QgsTextBufferSettings, QgsTextFormat,
                       QgsVectorFileWriter, QgsVectorLayer, QgsVectorLayerSimpleLabeling, QgsWkbTypes,
                       QgsCoordinateTransformContext)
from qgis.PyQt.QtCore import QVariant  # noqa: E402

ROOT = os.path.dirname(HERE)
CASES = [("c21", "CASE03"), ("c22", "CASE04")]
if os.environ.get("SAMPLE_CASES"):  # e.g. SAMPLE_CASES=c22 rebuilds only that case
    CASES = [c for c in CASES if c[0] in os.environ["SAMPLE_CASES"].split(",")]
SPACING = 300.0  # unconformity contacts
SPACING_C = 200.0  # bedding contacts (folds need more points)
README = {
    "c21": ("c21 角度不整合與外露層（Angular unconformity and outliers）",
            "Z1–Z3（series 2，近水平）以角度不整合蓋在山頂上，成為外露層（outlier）；其下為向東南東傾斜 35° 的 A1–A5（series 1）。\n"
            "Z1 的底面是覆蓋不整合（contact = U），沿著等高線繞山頂一圈；A 系列的層面（C）遇到不整合即截斷。\n"
            "Z1-Z3 (series 2, nearly flat) cap the hills as outliers on an angular unconformity over A1-A5 (series 1, dip 35 deg to 115)."),
    "c22": ("c22 不整合下的褶皺與斷層（Folds and a fault below an unconformity）",
            "Y1–Y2（series 2，水平）以不整合覆蓋在褶皺（褶皺軸 trend 40°、plunge 10°）並被斷層 F1 錯開的 M1–M5（series 1）之上。\n"
            "subcrop 圖層為不整合面下的潛露圖。Y1 的底面為覆蓋不整合（contact = U）。\n"
            "另在中央東流的河谷加入沖積層 Qa（kind = fill，原 workbench 範例沒有）：Qa 切入下方地層，為嵌入不整合（contact = I），\n"
            "洪泛面由西約 199 m 降到東約 148 m；DEM 沿河道修整為連續的平坦洪泛面。\n"
            "Y1-Y2 (series 2, flat) lie unconformably on M1-M5 (series 1), folded (axis 40 / 10) and cut by fault F1.\n"
            "Alluvium Qa (inset unconformity, contact = I; added to the workbench case) fills the east-flowing valley."),
}


def extract(case):
    tmp = tempfile.mkdtemp()
    own = os.path.join(ROOT, "case", case, case + ".gpkg")  # a GeoPackage already unpacked in case/<case>/
    if os.path.exists(own):
        shutil.copy(own, os.path.join(tmp, "data.gpkg"))
        return os.path.join(tmp, "data.gpkg")
    with zipfile.ZipFile(os.path.join(ROOT, "case", case + ".zip")) as z:
        for info in z.infolist():
            name = info.filename
            try:
                name = name.encode("cp437").decode("utf-8")
            except UnicodeError:
                pass
            if name.lower().endswith(".gpkg"):
                with open(os.path.join(tmp, "data.gpkg"), "wb") as fh:
                    fh.write(z.read(info))
    return os.path.join(tmp, "data.gpkg")


def make_dem(gpkg, out):
    contours = QgsVectorLayer(gpkg + "|layername=contours", "contours", "ogr")
    idx = contours.fields().indexOf("elev")
    ext = QgsVectorLayer(gpkg + "|layername=geology", "g", "ogr").extent()
    processing.run("qgis:tininterpolation", {
        "INTERPOLATION_DATA": "%s::~::0::~::%d::~::1" % (contours.source(), idx),
        "METHOD": 1,  # Clough-Tocher (cubic): smooth surface through the contour lines
        "EXTENT": "%f,%f,%f,%f [EPSG:3826]" % (ext.xMinimum(), ext.xMaximum(), ext.yMinimum(), ext.yMaximum()),
        "PIXEL_SIZE": 5.0, "OUTPUT": out})
    # the TIN leaves the corners outside the contours empty: fill them
    ds = gdal.Open(out, gdal.GA_Update)
    band = ds.GetRasterBand(1)
    gdal.FillNodata(band, None, 200, 0)
    ds = None


def _dilate(m):
    p = np.pad(m, 1)
    return m | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]


def add_alluvium(gpkg, dem_path):
    """c22: alluvium Qa (inset unconformity, kind = fill) in the east-flowing valley between the two Y covers.

    The top of the fill is a floodplain 6 m above the smoothed valley floor, falling downstream (east); the DEM is
    carved to a continuous flat strip along the valley; Qa is the ground below the floodplain connected to it. Qa is cut out of the units it overlies; bedding inside is removed.
    """
    ds = gdal.Open(dem_path)
    a = ds.GetRasterBand(1).ReadAsArray().astype(float)
    gt = ds.GetGeoTransform()
    ny, nx = a.shape
    r0, r1 = 130, 260  # rows of the valley
    cols = np.arange(nx)
    thal = np.argmin(a[r0:r1], axis=0) + r0
    floor = a[thal, cols]
    k = 61
    sm = np.convolve(np.pad(floor, k // 2, mode="edge"), np.ones(k) / k, "valid")
    ztop = np.minimum.accumulate(sm) + 6.0  # floodplain: falls downstream to the east
    # the DEM interpolated from 20 m contours has bumps on the valley floor; a river cannot climb them, so the
    # floodplain is carved as a continuous flat strip (1 m below its top) along the smoothed thalweg
    trow = np.convolve(np.pad(thal.astype(float), k // 2, mode="edge"), np.ones(k) / k, "valid")
    rows = np.arange(ny)[:, None]
    strip = np.abs(rows - trow[None, :]) <= 5  # 2 x 25 m wide
    a = np.where(strip, np.minimum(a, ztop[None, :] - 1.0), a)
    dsw = gdal.Open(dem_path, gdal.GA_Update)
    dsw.GetRasterBand(1).WriteArray(a.astype(np.float32))
    dsw = None
    thal = np.clip(np.round(trow).astype(int), 0, ny - 1)
    mask = a < ztop[None, :]
    mask[: r0 - 40] = False
    mask[r1 + 40:] = False
    comp = np.zeros_like(mask)
    comp[thal, cols] = True
    comp &= mask
    while True:
        nxt = _dilate(comp) & mask
        if (nxt == comp).all():
            break
        comp = nxt
    mem = gdal.GetDriverByName("MEM").Create("", nx, ny, 1, gdal.GDT_Byte)
    mem.SetGeoTransform(gt)
    mem.GetRasterBand(1).WriteArray(comp.astype(np.uint8))
    from autotrace_strat_boundary.core.tracer import _memory_vector_datasource
    vds = _memory_vector_datasource()
    lyr = vds.CreateLayer("qa", geom_type=ogr.wkbPolygon)
    lyr.CreateField(ogr.FieldDefn("v", ogr.OFTInteger))
    gdal.Polygonize(mem.GetRasterBand(1), mem.GetRasterBand(1), lyr, 0)
    parts = []
    for f in lyr:
        g = QgsGeometry()
        g.fromWkb(bytes(f.GetGeometryRef().ExportToIsoWkb()))
        if g.area() > 5000:
            parts.append(g)
    geo = QgsVectorLayer(gpkg + "|layername=geology", "geology", "ogr")
    frame = QgsGeometry.fromRect(geo.extent())
    qa = QgsGeometry.unaryUnion(parts).simplify(3.0).smooth(3, 0.25).intersection(frame)
    qa = qa.makeValid()
    print("    Qa area %.0f m2, floodplain %.1f m (west) -> %.1f m (east)" % (qa.area(), ztop[0], ztop[-1]))
    # cut Qa out of the other units, add it
    order = max(int(f["strat_order"]) for f in geo.getFeatures())
    series = max(int(f["series"] or 1) for f in geo.getFeatures())
    prov = geo.dataProvider()
    prov.changeGeometryValues({f.id(): f.geometry().difference(qa) for f in geo.getFeatures()})
    nf = QgsFeature(geo.fields())
    qa.convertToMultiType()
    nf.setGeometry(qa)
    for k_, v in (("unit_code", "Qa"), ("unit_name", "Qa 沖積層"), ("strat_order", order + 1),
                  ("series", series + 1), ("thick_m", 15.0), ("kind", "fill")):
        nf[k_] = v
    prov.addFeatures([nf])
    # style: one more category
    geo = QgsVectorLayer(gpkg + "|layername=geology", "geology", "ogr")
    geo.loadDefaultStyle()
    rend = geo.renderer()
    if isinstance(rend, QgsCategorizedSymbolRenderer):
        sym = QgsFillSymbol.createSimple({"color": "#fbf3c8", "outline_color": "#555555", "outline_width": "0.2"})
        rend.addCategory(QgsRendererCategory("Qa", sym, "Qa 沖積層"))
        geo.saveStyleToDatabase("geology", "with Qa alluvium", True, "")
    # no bedrock bedding inside the alluvium
    bed = QgsVectorLayer(gpkg + "|layername=bedding", "bedding", "ogr")
    drop = [f.id() for f in bed.getFeatures() if qa.contains(f.geometry())]
    bed.dataProvider().deleteFeatures(drop)
    print("    bedding removed inside Qa:", len(drop))


def mean_attitude(beds, xy, units, k=3):
    """Attitude at xy: inverse-distance mean of the unit normals of the k nearest bedding points of *units*."""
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
    faults = QgsGeometry.unaryUnion([f.geometry() for f in flt.getFeatures()]) if flt.isValid() and flt.featureCount() else None
    # intrusions (kind = ign) have no strat_order: their contacts are not stratigraphic boundaries
    polys = [(f["unit_code"], int(f["strat_order"]), int(f["series"] or 1), f.geometry()) for f in geo.getFeatures()
             if str(f["kind"]).lower() != "ign" and f["strat_order"] not in (None, "")]
    fills = {f["unit_code"] for f in geo.getFeatures() if str(f["kind"]).lower() == "fill"}
    beds = [(f.geometry().asPoint(), f["unit_code"], float(f["dip"]), float(f["dip_dir"]), int(f["overturned"] or 0))
            for f in bed.getFeatures()]
    pts = []
    for i in range(len(polys)):
        for j in range(i + 1, len(polys)):
            ui, oi, si, gi = polys[i]
            uj, oj, sj, gj = polys[j]
            if ui == uj or not gi.intersects(gj) or ui in fills or uj in fills:
                continue
            shared = gi.intersection(gj)
            lines = shared.convertToType(QgsWkbTypes.LineGeometry, True) if shared.type() != QgsWkbTypes.LineGeometry else shared
            if lines is None or lines.isEmpty():
                continue
            lines = lines.mergeLines()
            (up, so_u), (lo, so_l) = sorted([(ui, (oi, si)), (uj, (oj, sj))], key=lambda t: -t[1][0])
            contact = "I" if up in fills else ("U" if so_u[1] != so_l[1] else "C")
            for part in lines.asGeometryCollection():
                L = part.length()
                if L < 60:
                    continue
                n = max(1, int(round(L / (SPACING_C if contact == "C" else SPACING))))
                for k in range(n):
                    p = part.interpolate(L * (k + 0.5) / n)
                    if faults is not None and p.distance(faults) < 15:
                        continue
                    if p.distance(frame) < 40:
                        continue
                    xy = p.asPoint()
                    if contact in ("U", "I"):
                        dip, ddir, ov = 0.0, 0.0, 0
                    else:
                        dip, ddir, ov = mean_attitude(beds, xy, {u for u, o, s_, g in polys if s_ == so_u[1]})
                    pts.append((xy, dip, ddir, ov, up, lo, contact))
    # valley fills (inset unconformity): points along the fill outline, lower unit = the polygon just outside
    for uf, of, sf, gf in polys:
        if uf not in fills:
            continue
        ring = gf.convertToType(QgsWkbTypes.LineGeometry, True)
        for part in ring.asGeometryCollection():
            L = part.length()
            n = max(1, int(round(L / SPACING)))
            for k in range(n):
                d = L * (k + 0.5) / n
                p = part.interpolate(d)
                if p.distance(frame) < 40:
                    continue
                q = part.interpolate(min(L, d + 2.0)).asPoint()
                xy = p.asPoint()
                tx, ty = q.x() - xy.x(), q.y() - xy.y()
                h = math.hypot(tx, ty) or 1.0
                lo = None
                for sgn in (1, -1):  # whichever side is not the fill
                    probe = QgsGeometry.fromPointXY(QgsPointXY(xy.x() - sgn * ty / h * 8, xy.y() + sgn * tx / h * 8))
                    hit = [u for u, o, s_, g in polys if u != uf and g.contains(probe)]
                    if hit:
                        lo = hit[0]
                        break
                if lo:
                    pts.append((xy, 0.0, 0.0, 0, uf, lo, "I"))
    return pts


def write_points(gpkg, pts):
    fields = QgsFields()
    for n, t in (("dip", QVariant.Double), ("dip_dir", QVariant.Double), ("overturned", QVariant.Int),
                 ("unit_code_u", QVariant.String), ("unit_code_d", QVariant.String), ("contact", QVariant.String)):
        fields.append(QgsField(n, t))
    mem = QgsVectorLayer("Point?crs=EPSG:3826", "Stratigraphic_Boundary", "memory")
    mem.dataProvider().addAttributes(fields.toList())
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
    err = QgsVectorFileWriter.writeAsVectorFormatV3(mem, gpkg, QgsCoordinateTransformContext(), opt)
    assert err[0] == QgsVectorFileWriter.NoError, err


def style_points(lyr):
    lyr.setRenderer(QgsCategorizedSymbolRenderer("contact", [
        QgsRendererCategory(c, QgsMarkerSymbol.createSimple({"name": "circle", "color": col, "size": "2.4",
                                                             "outline_color": "#000000"}), lab)
        for c, col, lab in (("C", "#1f78b4", "C 整合 conformable"), ("U", "#e31a1c", "U 覆蓋不整合 overlap unconformity"),
                            ("I", "#ff7f00", "I 嵌入不整合 inset unconformity"))]))
    ls = QgsPalLayerSettings()
    ls.fieldName = "\"unit_code_u\" || '/' || \"unit_code_d\""
    ls.isExpression = True
    tf = QgsTextFormat()
    tf.setSize(7.5)
    bf = QgsTextBufferSettings()
    bf.setEnabled(True)
    bf.setSize(0.7)
    tf.setBuffer(bf)
    ls.setFormat(tf)
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(ls))
    lyr.setLabelsEnabled(True)


def make_project(case, out_dir):
    gpkg = os.path.join(out_dir, "data.gpkg")
    prj = QgsProject.instance()
    prj.clear()
    prj.setTitle(README[case][0])
    root = prj.layerTreeRoot()
    order = ["Stratigraphic_Boundary", "section_line", "faults", "fold_axes", "fold_domes", "bedding", "cleavage",
             "boreholes", "contours", "aureole", "geology", "subcrop"]
    for name in order:
        lyr = QgsVectorLayer(gpkg + "|layername=" + name, name, "ogr")
        if not lyr.isValid() or lyr.featureCount() == 0:
            continue
        lyr.loadDefaultStyle()
        if name == "Stratigraphic_Boundary":
            style_points(lyr)
            lyr.saveStyleToDatabase("Stratigraphic_Boundary", "contact C / U / I", True, "")
        prj.addMapLayer(lyr, False)
        node = root.addLayer(lyr)
        if name in ("subcrop", "contours"):
            node.setItemVisibilityChecked(name == "contours")
    hs = QgsRasterLayer(os.path.join(out_dir, "DEM.tif"), "Hillshade")
    hs.setRenderer(QgsHillshadeRenderer(hs.dataProvider(), 1, 315, 45))
    dem = QgsRasterLayer(os.path.join(out_dir, "DEM.tif"), "DEM")
    for lyr in (hs, dem):
        prj.addMapLayer(lyr, False)
        root.addLayer(lyr)
    root.findLayer(dem.id()).setItemVisibilityChecked(False)
    prj.setCrs(dem.crs())
    prj.writeEntryBool("Paths", "/Absolute", False)
    assert prj.write(os.path.join(out_dir, case + ".qgz"))
    prj.clear()


for case, folder in CASES:
    out_dir = os.path.join(HERE, "out", "unconformity_samples", case)
    if os.path.exists(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(out_dir)
    src = extract(case)
    gpkg = os.path.join(out_dir, "data.gpkg")
    shutil.copy(src, gpkg)
    make_dem(gpkg, os.path.join(out_dir, "DEM.tif"))
    if case == "c22":
        add_alluvium(gpkg, os.path.join(out_dir, "DEM.tif"))
    pts = boundary_points(gpkg)
    write_points(gpkg, pts)
    make_project(case, out_dir)
    title, text = README[case]
    with open(os.path.join(out_dir, "README.txt"), "w", encoding="utf-8") as fh:
        fh.write(title + "\n\n" + text + "\n\n"
                 "來源：地質圖判釋工作台 geomap-workbench（https://yoshihuang.github.io/geomap-workbench/）的範例 %s。\n"
                 "座標系統 EPSG:3826（示範用的虛擬位置）。DEM.tif 由 contours 以 TIN（Clough-Tocher）內插，5 m。\n\n"
                 "Stratigraphic_Boundary（點）：dip, dip_dir, overturned, unit_code_u（新）, unit_code_d（舊）, contact\n"
                 "  contact：C 整合、U 覆蓋不整合（dip 填 0，由外掛自動擬合）、I 嵌入不整合。\n"
                 "  點位取自 geology 圖層的共用界線，C 點位的位態取自最近的 bedding。\n"
                 "geology：原始地質圖（可與預判成果比對）；subcrop：不整合面下的潛露圖。\n\n"
                 "操作：1. 繪製地層邊界預判線（接觸類型欄位 contact，勾選自動擬合）→ 2. 產生地質圖 → 3. 產生 3D 地質模型。\n"
                 % case)
    n = {c: sum(1 for p in pts if p[6] == c) for c in "CUI"}
    print(case, "->", folder, "points", n)
