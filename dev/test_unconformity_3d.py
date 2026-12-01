"""3D model of the unconformity samples (c21, c22) from the predicted geology (run test_unconformity.py first).

Renders the first section of each case to dev/out/sec_<case>.png.
"""
import os
import sqlite3
import subprocess
import sys
import time

from qgis_env import *  # noqa: F401,F403
from processing.core.Processing import Processing
Processing.initialize()
import processing  # noqa: E402
from qgis.core import QgsApplication, QgsVectorLayer  # noqa: E402
from autotrace_strat_boundary.processing_provider.provider import AutoTraceStratProvider  # noqa: E402

PROV = AutoTraceStratProvider()
QgsApplication.processingRegistry().addProvider(PROV)
FOLDERS = SAMPLE_DIRS  # dev/out/sample/case/c21, c22

for case in (sys.argv[1:] or ["c21", "c22"]):
    d = FOLDERS[case]
    gp = os.path.join(d, "data.gpkg")
    outd = os.path.join(HERE, "out", "model3d_" + case)
    src = os.environ.get("GEO_SRC", "pred")
    geo = (QgsVectorLayer(gp + "|layername=geology", "geology", "ogr") if src == "truth" else
           QgsVectorLayer(os.path.join(HERE, "out", "geology_%s_contact.gpkg" % case), "geology", "ogr"))
    outd = outd + ("_truth" if src == "truth" else "")
    params = {"GEOLOGY": geo, "DEM": os.path.join(d, "DEM.tif"), "ATTITUDES": gp + "|layername=bedding",
              "ATTITUDES2": gp + "|layername=Stratigraphic_Boundary", "SECTIONS": gp + "|layername=section_line",
              "VERTICAL_EXAGGERATION": 1, "OUTPUT_FOLDER": outd, "FILE_PREFIX": "model3d", "CAD_FORMATS": [0],
              "OPEN_VIEWER": False, "OPEN_SECTIONS": False}
    for key, layer in (("FAULTS", "faults"), ("FOLDS", "fold_axes")):
        lyr = QgsVectorLayer(gp + "|layername=" + layer, layer, "ogr")
        if lyr.featureCount():
            params[key] = lyr
    t = time.time()
    r = processing.run("autotracestrat:buildmodel3d", params)
    c = sqlite3.connect(r["OUTPUT_GPKG"])
    print("[%s] %.1fs" % (case, time.time() - t),
          c.execute("select unit_code, kind, series, n_tri from units_3d").fetchall())
    proj = r["SECTION_PROJECTS"].split(";")[0]
    subprocess.run([sys.executable, os.path.join(HERE, "render_layout.py"), proj,
                    os.path.join(HERE, "out", "sec_%s%s.png" % (case, "_truth" if src == "truth" else "")), "90"], check=False)
