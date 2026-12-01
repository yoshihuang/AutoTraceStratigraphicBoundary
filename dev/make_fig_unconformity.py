"""Panels for help figure 8: c21 / c22 true geology, 1.4 (no contact type) and 1.5 (contact types).

Run test_unconformity.py first (dev/out/geology_<case>_<tag>.gpkg, trace_<case>_<tag>.gpkg).
Writes dev/out/fig8_<case>_<tag>.png; compose with make_fig_unconformity_pil.py (system Python + Pillow).
"""
import os

from qgis_env import *  # noqa: F401,F403
from qgis.core import (QgsHillshadeRenderer, QgsMapRendererParallelJob, QgsMapSettings, QgsRasterLayer,
                       QgsVectorLayer)
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QColor
from autotrace_strat_boundary.processing_provider.styles import style_trace_layer

OUTD = os.path.join(HERE, "out")
for case, folder in (("c21", SAMPLE_DIRS["c21"]), ("c22", SAMPLE_DIRS["c22"])):
    d = folder
    gp = os.path.join(d, "data.gpkg")
    tpl = QgsVectorLayer(gp + "|layername=geology", "t", "ogr")
    tpl.loadDefaultStyle()
    hs = QgsRasterLayer(os.path.join(d, "DEM.tif"), "hs")
    hs.setRenderer(QgsHillshadeRenderer(hs.dataProvider(), 1, 315, 45))
    pts = QgsVectorLayer(gp + "|layername=Stratigraphic_Boundary", "p", "ogr")
    pts.loadDefaultStyle()
    pts.setLabelsEnabled(False)
    flt = QgsVectorLayer(gp + "|layername=faults", "f", "ogr")
    flt.loadDefaultStyle()
    for tag in ("truth", "nocontact", "contact"):
        if tag == "truth":
            geo = tpl
            layers = [pts, flt, geo, hs]
        else:
            geo = QgsVectorLayer(os.path.join(OUTD, "geology_%s_%s.gpkg" % (case, tag)), "g", "ogr")
            geo.setRenderer(tpl.renderer().clone())
            lines = QgsVectorLayer(os.path.join(OUTD, "trace_%s_%s.gpkg" % (case, tag)), "l", "ogr")
            style_trace_layer(lines)
            lines.setLabelsEnabled(False)
            layers = [pts, flt, lines, geo, hs]
        geo.setOpacity(0.85)
        ms = QgsMapSettings()
        ms.setLayers(layers)
        ms.setDestinationCrs(hs.crs())
        ms.setExtent(tpl.extent())
        ms.setOutputSize(QSize(640, 640))
        ms.setBackgroundColor(QColor("white"))
        job = QgsMapRendererParallelJob(ms)
        job.start()
        job.waitForFinished()
        job.renderedImage().save(os.path.join(OUTD, "fig8_%s_%s.png" % (case, tag)))
        print("panel", case, tag)
