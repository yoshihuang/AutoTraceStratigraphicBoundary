# -*- coding: utf-8 -*-
"""Save the bundled sample projects to a user folder.

case/case.qgz: oblique-slip fault displacing a plunging fold; case/c21/c21.qgz: angular unconformity and
outliers; case/c22/c22.qgz: folds and a fault below an unconformity (both from geomap-workbench, 1.5).
Every project opens zoomed to its layers.
"""
import os
import zipfile

from qgis.core import QgsSettings
from qgis.PyQt.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from .i18n import tr

PLUGIN_DIR = os.path.dirname(__file__)
SAMPLE_ZIP = os.path.join(PLUGIN_DIR, "data", "case_sample.zip")
LAST_DIR_KEY = "AutoTraceStratBoundary/sampleDir"


def _yes_no(parent, text):
    btn = QMessageBox.StandardButton
    r = QMessageBox.question(parent, tr("plugin_name"), text, btn.Yes | btn.No, btn.Yes)
    return r == btn.Yes


def extract_sample(target_dir, overwrite=True):
    """Extract the sample zip into *target_dir*; return the main .qgz project (the shallowest one)."""
    return extract_sample_projects(target_dir, overwrite)[0]


def extract_sample_projects(target_dir, overwrite=True):
    """Extract the sample zip into *target_dir*; return the .qgz projects, main project first."""
    projects = []
    with zipfile.ZipFile(SAMPLE_ZIP) as z:
        root = os.path.realpath(target_dir)
        for info in z.infolist():
            dest = os.path.realpath(os.path.join(root, info.filename))
            if not dest.startswith(root + os.sep):  # zip-slip guard
                continue
            if info.is_dir():
                os.makedirs(dest, exist_ok=True)
                continue
            if overwrite or not os.path.exists(dest):
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with z.open(info) as src, open(dest, "wb") as out:
                    out.write(src.read())
            if dest.lower().endswith((".qgz", ".qgs")):
                projects.append(dest)
    projects.sort(key=lambda p: (p.count(os.sep), p))
    return projects or [None]


def sample_root_name():
    with zipfile.ZipFile(SAMPLE_ZIP) as z:
        first = z.namelist()[0]
    return first.split("/")[0]


def download_sample_dialog(iface):
    parent = iface.mainWindow()
    settings = QgsSettings()
    start = settings.value(LAST_DIR_KEY, os.path.expanduser("~"))
    folder = QFileDialog.getExistingDirectory(parent, tr("sample_choose_dir"), start)
    if not folder:
        return
    settings.setValue(LAST_DIR_KEY, folder)
    target = os.path.join(folder, sample_root_name())
    if os.path.exists(target) and not _yes_no(parent, tr("sample_exists", path=target)):
        return
    try:
        projects = [p for p in extract_sample_projects(folder) if p]
    except Exception as e:  # disk full, permission ...
        QMessageBox.critical(parent, tr("plugin_name"), tr("sample_error", err=e))
        return
    if not projects:
        return
    if len(projects) == 1:
        if not _yes_no(parent, tr("sample_done", path=target)):
            return
        project = projects[0]
    else:
        names = [os.path.relpath(p, target) for p in projects]
        item, ok = QInputDialog.getItem(parent, tr("plugin_name"), tr("sample_pick", path=target), names, 0, False)
        if not ok:
            return
        project = projects[names.index(item)]
    if iface.newProject(True):  # asks to save the current project first
        iface.addProject(project)
        zoom_to_layers(iface)


def zoom_to_layers(iface):
    """Zoom the map canvas to the full extent of the project's layers."""
    canvas = iface.mapCanvas()
    canvas.zoomToFullExtent()
    canvas.refresh()
