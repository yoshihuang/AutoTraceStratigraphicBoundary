"""Repackage the sample projects of the plugin (data/case_sample.zip) in place.

  case/        case.qgz, data.gpkg, DEM.tif: fault and fold
  case/c21/    c21.qgz: angular unconformity and outliers (from geomap-workbench)
  case/c22/    c22.qgz: folds and a fault below an unconformity

The source is the zip itself (the former case/CASE01, CASE03, CASE04 folders are not used any more); a project
folder given with --from <dir> (e.g. an edited copy extracted with the plugin's sample download) replaces it.

Empty temporary (memory) layers are dropped from the projects; each project opens zoomed to its layers. The result is extracted and opened as a check.
"""
from qgis_env import *  # noqa: F401,F403
import shutil
import tempfile
import zipfile

from qgis.core import QgsCoordinateTransform, QgsProject, QgsRectangle, QgsReferencedRectangle

OUT = os.path.join(os.path.dirname(HERE), "autotrace_strat_boundary", "data", "case_sample.zip")
PARTS = [("case", "case.qgz"), ("case/c21", "c21.qgz"), ("case/c22", "c22.qgz")]
IGNORE = shutil.ignore_patterns("*.gpkg-shm", "*.gpkg-wal", "*.qgz~", "*.qgs~", "*.qgd")

tmp = tempfile.mkdtemp()
if "--from" in sys.argv:  # an edited sample folder (contains case.qgz, c21/, c22/)
    shutil.copytree(sys.argv[sys.argv.index("--from") + 1], os.path.join(tmp, "case"), ignore=IGNORE)
else:
    with zipfile.ZipFile(OUT) as z:
        z.extractall(tmp)
prj = QgsProject.instance()
for rel, qgz in PARTS:
    src = rel
    dst = os.path.join(tmp, *rel.split("/"))
    prj.read(os.path.join(dst, qgz))
    drop = [l.id() for l in prj.mapLayers().values() if l.providerType() == "memory" and l.featureCount() == 0]
    if drop:
        print(src, "removing empty temporary layers:", [prj.mapLayer(i).name() for i in drop])
        prj.removeMapLayers(drop)
    # open zoomed to the full extent of the layers (default view extent of the project)
    ext = QgsRectangle()
    ext.setNull()
    for lyr in prj.mapLayers().values():
        if lyr.isValid() and not lyr.extent().isEmpty():
            ct = QgsCoordinateTransform(lyr.crs(), prj.crs(), prj.transformContext())
            ext.combineExtentWith(ct.transformBoundingBox(lyr.extent()))
    if not ext.isNull():
        ext.scale(1.03)
        prj.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(ext, prj.crs()))
        print(src, "default view extent", ext.toString(0))
    assert prj.write(os.path.join(dst, qgz))
    prj.clear()

out = OUT
os.makedirs(os.path.dirname(out), exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for dp, dn, fn in os.walk(tmp):
        dn.sort()
        for f in sorted(fn):
            full = os.path.join(dp, f)
            z.write(full, os.path.relpath(full, tmp).replace(os.sep, "/"))
print("written", out, os.path.getsize(out) // 1024, "KB")
print(zipfile.ZipFile(out).namelist())

# verify: extract with the plugin function + open every project
from autotrace_strat_boundary.sample_data import extract_sample_projects  # noqa: E402
chk = tempfile.mkdtemp()
for p in extract_sample_projects(chk):
    prj.read(p)
    print(os.path.relpath(p, chk), {l.name(): (l.isValid(), l.featureCount() if hasattr(l, "featureCount") else "-")
                                    for l in prj.mapLayers().values()})
    prj.clear()
