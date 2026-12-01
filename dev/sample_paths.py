"""Paths of the sample projects for the dev scripts: the plugin's own download (data/case_sample.zip), extracted to
dev/out/sample (re-extracted when the zip changes). No QGIS import here."""
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE_ZIP = os.path.join(os.path.dirname(HERE), "autotrace_strat_boundary", "data", "case_sample.zip")
SAMPLE_ROOT = os.path.join(HERE, "out", "sample")


def _extract_sample():
    stamp = os.path.join(SAMPLE_ROOT, ".zip_mtime")
    mtime = str(os.path.getmtime(SAMPLE_ZIP))
    if os.path.exists(stamp) and open(stamp).read() == mtime:
        return
    with zipfile.ZipFile(SAMPLE_ZIP) as z:
        z.extractall(SAMPLE_ROOT)
    with open(stamp, "w") as fh:
        fh.write(mtime)


_extract_sample()
SAMPLE = os.path.join(SAMPLE_ROOT, "case")
SAMPLE_DIRS = {"case": SAMPLE, "c21": os.path.join(SAMPLE, "c21"), "c22": os.path.join(SAMPLE, "c22")}
