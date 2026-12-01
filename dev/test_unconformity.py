"""Trace + build geology on the unconformity samples (c21, c22 of the plugin's sample download) and compare with the
original geology of the geomap-workbench case. Runs with contact types (1.5) and without (= 1.4 behaviour).

usage: test_unconformity.py [c21|c22 ...]      outputs and PNGs in dev/out
"""
import os
import sys

from qgis_env import *  # noqa: F401,F403
import numpy as np
from osgeo import gdal

from processing.core.Processing import Processing
Processing.initialize()
import processing  # noqa: E402
from qgis.core import (QgsApplication, QgsHillshadeRenderer, QgsMapRendererParallelJob, QgsMapSettings,  # noqa: E402
                       QgsRasterLayer, QgsVectorLayer)
from qgis.PyQt.QtCore import QSize  # noqa: E402
from qgis.PyQt.QtGui import QColor  # noqa: E402
from autotrace_strat_boundary.core.model_inputs import rasterize_mask  # noqa: E402
from autotrace_strat_boundary.processing_provider.provider import AutoTraceStratProvider  # noqa: E402
from autotrace_strat_boundary.processing_provider.styles import style_trace_layer  # noqa: E402

PROV = AutoTraceStratProvider()
QgsApplication.processingRegistry().addProvider(PROV)
FOLDERS = SAMPLE_DIRS  # dev/out/sample/case/c21, c22
OUTD = os.path.join(HERE, "out")
os.makedirs(OUTD, exist_ok=True)


def rasterize(lyr, demf, field="unit_code"):
    ref = gdal.Open(demf)
    gt, nx, ny = ref.GetGeoTransform(), ref.RasterXSize, ref.RasterYSize
    out = np.full((ny, nx), "", dtype=object)
    for f in lyr.getFeatures():
        c = f[field]
        if c is None or str(c) == "NULL":
            continue
        out[rasterize_mask([f.geometry()], gt, (ny, nx))] = str(c)
    return out


def run(case, tag, contact_field, fit=True):
    d = FOLDERS[case]
    gp, demf = os.path.join(d, "data.gpkg"), os.path.join(d, "DEM.tif")
    truth_l = QgsVectorLayer(gp + "|layername=geology", "truth", "ogr")
    truth = rasterize(truth_l, demf)
    faults = QgsVectorLayer(gp + "|layername=faults", "f", "ogr")
    faults = faults if faults.featureCount() else None
    e = truth_l.extent()
    r = processing.run("autotracestrat:tracestratboundary", {
        "POINTS": gp + "|layername=Stratigraphic_Boundary", "DIP_FIELD": "dip", "AZIMUTH_FIELD": "dip_dir",
        "UPPER_FIELD": "unit_code_u", "LOWER_FIELD": "unit_code_d", "OVERTURNED_FIELD": "overturned",
        "CONTACT_FIELD": contact_field, "FIT_UNCONFORMITY": fit, "DEM": demf, "FAULTS": faults, "DERIVE_MISSING": os.environ.get("DERIVE") == "1",
        "OUTPUT": os.path.join(OUTD, "trace_%s_%s.gpkg" % (case, tag))})
    lines = QgsVectorLayer(r["OUTPUT"], "trace", "ogr")
    g = processing.run("autotracestrat:buildgeology", {
        "BOUNDARIES": lines, "UPPER_FIELD": "unit_u", "LOWER_FIELD": "unit_d", "SIDE_FIELD": "upper_side",
        "CONTACT_FIELD": "contact" if contact_field else "", "FAULTS": faults, "SNAP_TOLERANCE": 10.0,
        "EXTENT": "%f,%f,%f,%f [EPSG:3826]" % (e.xMinimum(), e.xMaximum(), e.yMinimum(), e.yMaximum()),
        "OUTPUT": os.path.join(OUTD, "geology_%s_%s.gpkg" % (case, tag)),
        "DANGLES": os.path.join(OUTD, "dangles_%s_%s.gpkg" % (case, tag))})
    geo = QgsVectorLayer(g["OUTPUT"], "geology", "ogr")
    pred = rasterize(geo, demf)
    ok = (pred == truth).mean() * 100
    per = {u: "%.0f%%" % ((pred[truth == u] == u).mean() * 100) for u in sorted(set(truth.ravel())) if u}
    units = sorted({(f["unit_code"], f["strat_order"], f["series"], f["kind"]) for f in geo.getFeatures()},
                   key=lambda a: (a[1] is None, a[1] or 0))
    nd = QgsVectorLayer(g["DANGLES"], "d", "ogr").featureCount()
    print("[%s %s] lines %d  agreement %.1f%%  dangles %d  %s" % (case, tag, lines.featureCount(), ok, nd, per))
    print("    units:", units)
    render(case, tag, d, lines, geo)
    return ok


def render(case, tag, d, lines, geo):
    style_trace_layer(lines)
    lines.setLabelsEnabled(False)
    gp = os.path.join(d, "data.gpkg")
    tpl = QgsVectorLayer(gp + "|layername=geology", "t", "ogr")
    tpl.loadDefaultStyle()
    geo.setRenderer(tpl.renderer().clone())
    geo.setOpacity(0.85)
    hs = QgsRasterLayer(os.path.join(d, "DEM.tif"), "hs")
    hs.setRenderer(QgsHillshadeRenderer(hs.dataProvider(), 1, 315, 45))
    pts = QgsVectorLayer(gp + "|layername=Stratigraphic_Boundary", "p", "ogr")
    pts.loadDefaultStyle()
    flt = QgsVectorLayer(gp + "|layername=faults", "f", "ogr")
    flt.loadDefaultStyle()
    ms = QgsMapSettings()
    ms.setLayers([pts, flt, lines, geo, hs])
    ms.setDestinationCrs(hs.crs())
    ms.setExtent(tpl.extent())
    ms.setOutputSize(QSize(800, 800))
    ms.setBackgroundColor(QColor("white"))
    job = QgsMapRendererParallelJob(ms)
    job.start()
    job.waitForFinished()
    job.renderedImage().save(os.path.join(OUTD, "unconf_%s_%s.png" % (case, tag)))


for case in (sys.argv[1:] or ["c21", "c22"]):
    run(case, "contact", "contact")
    run(case, "nocontact", "")
    run(case, "contact_nofit", "contact", fit=False)
