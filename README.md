# AutoTrace Stratigraphic Boundary (QGIS plugin)

地層邊界自動追蹤 · 地层边界自动追踪 · 地層境界自動トレース

Predicts stratigraphic boundary outcrop lines from outcrop points (dip / dip direction, upper / lower unit codes) and a
DEM using the **structure-contour method**. The lines stop at faults, and the plugin builds a geological map from the edited lines.

依**構造等高線原理**，由地層邊界露頭點（傾角、傾向、上下層代號）與 DEM 預判地層邊界線，遇斷層即停止並接於斷層上；
編修後可與斷層一起產生地質圖。

1.5 adds a **point check** before tracing (*Check stratigraphic boundary points*: wrong unit codes, upper / lower swapped, contact types, attitudes against neighbouring points and bedding, with suggested fixes that are applied after review). 1.5 新增**檢核地層界線點**：追蹤前列出不合理的點位與建議修正，經使用者確認後再套用。

1.5 also adds **unconformities**: give each boundary point a contact type (`contact` = C conformable, U overlap unconformity,
I inset / cut-and-fill unconformity such as terraces and alluvium). 1.5 新增**不整合**：點位欄位 `contact` 填 C 整合、
U 覆蓋不整合、I 嵌入不整合（階地、沖積層）；不整合先畫、截斷較舊的界線，並可由鄰近點位自動擬合不整合面的傾角。

## Video tutorials / 操作影片

| Language / 語言 | Video / 影片 |
|---|---|
| 繁體中文 | [1.5 實作教學：範例 c22 逐步操作（檢核點位 → 預判線 → 地質圖 → 3D 模型與剖面）](https://youtu.be/Pe6jOgQQ1Mo) |
| English | [1.5 tutorial: step by step on sample c22 (check points → trace → map → 3D model and sections)](https://youtu.be/n-wolRDxy5o) |
| 繁體中文 | [1.4 功能介紹與操作說明](https://youtu.be/5PLR4HU3O1w) |
| English | [1.4 introduction and step-by-step operation](https://youtu.be/risDZpzG0dE) |

| # | Requirement / 需求 | Where |
|---|---|---|
| 1 | Points + DEM → lines extended to both sides along dip/dip-direction (temporary layer) | *Trace predicted boundary lines* (`core/tracer.py`) |
| 2 | Stop at faults and end on the fault | fault blocks + clipping (`core/tracer.py`) |
| 3 | Same upper & lower code → lines joined end to end | IDW-blended planes per block + gap joining |
| 4 | Edited lines + faults → new geology layer | *Build geological map* (`core/geology_builder.py`) |
| 5 | Download the sample project & GeoPackage | menu *Download sample project and data…* (`data/case_sample.zip`) |
| 6 | Principle & user guide | menu *Principle and user guide* (`help/<lang>/index.html`) |
| 7 | Geology → 3D geological model + geological sections, exported to GeoPackage and 3D CAD | *Build 3D geological model and sections* (`core/model3d.py`, `core/model_outputs.py`, `core/export3d.py`, `viewer3d/`) |
| 8 | Unconformities (1.5): contact types C / U / I, drawing order and truncation, fitted dips, valley fills in 3D | field `contact` (`core/tracer.py`, `core/geology_builder.py`, `core/model3d.py`); samples `case/c21/`, `case/c22/` |

Languages: English, 繁體中文, 简体中文, 日本語. The language follows the QGIS locale and can be switched in the plugin menu.
Supports QGIS 3.22 – 4.x (Qt5 and Qt6).

## Layout

```
autotrace_strat_boundary/      ← the plugin (this folder goes into the zip)
  metadata.txt, LICENSE, __init__.py, plugin.py
  compat.py                    QGIS 3 / QGIS 4 enum & field-type compatibility
  i18n.py                      all UI strings (en / zh_TW / zh_CN / ja)
  core/tracer.py               structure-contour tracing (NumPy + GDAL contour)
  core/geology_builder.py      polygonize + unit labelling
  core/model3d.py              implicit potential-field 3D model (cubic RBF, faults, series)
  core/mesh.py                 marching tetrahedra (numpy)
  core/model_outputs.py        solids, interfaces, fault planes, terrain, sections
  core/export3d.py             DXF (polyface) / OBJ + MTL / STL
  viewer3d/                    offline three.js viewer template (three.js MIT licence)
  processing_provider/         Processing algorithms (toolbox, batch, models)
  help/<lang>/index.html       guide; help/img/*.png figures made from the sample data
  data/case_sample.zip          sample projects: case/case.qgz (fault, fold), case/c21/c21.qgz, case/c22/c22.qgz (unconformities)
dev/                           test & build scripts (not shipped)
```

## Development

Run the tests with the Python of a QGIS installation, e.g.

```
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\test_trace.py
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\test_geo.py
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\test_processing.py
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\test_gui.py
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\test_load.py
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\test_model3d.py
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\test_mesh.py
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\test_model_alg.py C:\temp\m3d\c19_model.gpkg
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\test_unconformity.py      (unconformity sample vs. the true geology)
"C:\Program Files\QGIS 4.2.3\bin\python-qgis.bat" dev\test_unconformity_3d.py
```

`dev/make_unconformity_samples.py` builds the unconformity samples from the geomap-workbench cases `case/c21.zip` and
`case/c22.zip` (→ `dev/out/unconformity_samples/`: DEM from the contours, boundary points with contact types).
`dev/make_sample.py` repackages `data/case_sample.zip` (case, c21, c22) from the zip itself, or from an edited
sample folder with `--from <dir>`, dropping empty temporary layers and setting the default view extent. The dev tests
use the sample extracted to `dev/out/sample`.

To try it in QGIS, copy (or symlink) `autotrace_strat_boundary` into
`%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\` (QGIS 4: `...\QGIS\QGIS4\...`) and enable it in
*Plugins ▸ Manage and Install Plugins*.

## Publishing to plugins.qgis.org

1. Fill in `author`, `email`, `homepage`, `repository`, `tracker` in `metadata.txt` (the repository must be public, e.g. GitHub).
2. `python dev/package.py` → `dist/autotrace_strat_boundary-<version>.zip`.
3. Sign in at <https://plugins.qgis.org> with an OSGeo ID → *Upload a plugin* → choose the zip.
4. New plugins are reviewed by the QGIS team. Set `experimental=True` in `metadata.txt` for test versions, `False` for stable releases.

License: GNU GPL v2 or later.
