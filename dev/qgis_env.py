"""Start a headless QGIS application for dev tests."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from qgis.core import QgsApplication
qgs = QgsApplication([], False)
qgs.initQgis()
sys.path.append(os.path.join(QgsApplication.pkgDataPath(), "python", "plugins"))
from sample_paths import SAMPLE, SAMPLE_DIRS, SAMPLE_ROOT, SAMPLE_ZIP  # noqa: E402,F401
GPKG = os.path.join(SAMPLE, "data.gpkg")
DEM = os.path.join(SAMPLE, "DEM.tif")
