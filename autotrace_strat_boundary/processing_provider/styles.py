# -*- coding: utf-8 -*-
"""Default styles for the algorithm outputs (applied in the main thread)."""
from qgis.core import (
    QgsCategorizedSymbolRenderer,
    QgsFillSymbol,
    QgsLineSymbol,
    QgsPalLayerSettings,
    QgsProperty,
    QgsProcessingLayerPostProcessorInterface,
    QgsRendererCategory,
    QgsVectorLayerSimpleLabeling,
)

from .. import compat

PALETTE = [
    "#e41a1c", "#ff7f00", "#4daf4a", "#377eb8", "#984ea3",
    "#a65628", "#f781bf", "#1b9e77", "#d95f02", "#7570b3",
]
FILL_PALETTE = [
    "#f4a582", "#fddbc7", "#d1e5f0", "#92c5de", "#b8e186",
    "#fee08b", "#c2a5cf", "#e6f598", "#fdae61", "#abdda4",
]


def _line_label(layer, expression):
    s = QgsPalLayerSettings()
    s.fieldName = expression
    s.isExpression = True
    # Qgis.LabelPlacement since QGIS 3.26, scoped QgsPalLayerSettings.Placement before
    s.placement = compat._enum("Qgis.LabelPlacement.Line", "QgsPalLayerSettings.Placement.Line")
    layer.setLabeling(QgsVectorLayerSimpleLabeling(s))
    layer.setLabelsEnabled(True)


def style_trace_layer(layer):
    idx = layer.fields().indexOf("unit_u")
    if idx < 0:
        return
    values = sorted({str(v) for v in layer.uniqueValues(idx)})
    has_contact = layer.fields().indexOf("contact") >= 0
    style_prop = compat._enum("QgsSymbolLayer.Property.StrokeStyle", "QgsSymbolLayer.PropertyStrokeStyle")
    width_prop = compat._enum("QgsSymbolLayer.Property.StrokeWidth", "QgsSymbolLayer.PropertyStrokeWidth")
    cats = []
    for i, v in enumerate(values):
        sym = QgsLineSymbol.createSimple(
            {"line_color": PALETTE[i % len(PALETTE)], "line_width": "0.6", "line_style": "dash"}
        )
        if has_contact:
            # C bedding: dashed, U overlap unconformity: solid, I inset unconformity: dotted
            sl = sym.symbolLayer(0)
            sl.setDataDefinedProperty(style_prop, QgsProperty.fromExpression(
                "CASE WHEN \"contact\" = 'U' THEN 'solid' WHEN \"contact\" = 'I' THEN 'dot' ELSE 'dash' END"))
            sl.setDataDefinedProperty(width_prop, QgsProperty.fromExpression(
                "CASE WHEN \"contact\" IN ('U', 'I') THEN 0.9 ELSE 0.6 END"))
        cats.append(QgsRendererCategory(v, sym, v))
    layer.setRenderer(QgsCategorizedSymbolRenderer("unit_u", cats))
    if has_contact:
        _line_label(layer, "\"unit_u\" || '/' || coalesce(\"unit_d\", '') || "
                           "CASE WHEN \"contact\" IN ('U', 'I') THEN ' (' || \"contact\" || ')' ELSE '' END")
    else:
        _line_label(layer, "\"unit_u\" || '/' || \"unit_d\"")
    layer.triggerRepaint()


def style_check_layer(layer):
    """Point check issues: red errors, orange warnings, blue notes; labelled with the check code."""
    from qgis.core import QgsMarkerSymbol

    from ..i18n import tr

    cats = []
    for key, color, size in (("error", "#d62728", "3.2"), ("warning", "#ff7f0e", "2.8"), ("info", "#1f77b4", "2.4")):
        label = tr("q_sev_" + key)
        sym = QgsMarkerSymbol.createSimple({"name": "circle", "color": "0,0,0,0", "outline_color": color,
                                            "outline_width": "0.8", "size": size})
        cats.append(QgsRendererCategory(label, sym, label))
    layer.setRenderer(QgsCategorizedSymbolRenderer("severity", cats))
    s = QgsPalLayerSettings()
    s.fieldName = "\"check\" || CASE WHEN \"apply\" = 1 THEN ' ✓' WHEN \"apply\" = 2 THEN ' ✗' ELSE '' END"
    s.isExpression = True
    layer.setLabeling(QgsVectorLayerSimpleLabeling(s))
    layer.setLabelsEnabled(True)


def style_geology_layer(layer, template_renderer=None):
    if template_renderer is not None:
        layer.setRenderer(template_renderer)
        layer.triggerRepaint()
        return
    idx = layer.fields().indexOf("unit_code")
    if idx < 0:
        return
    values = sorted({str(v) for v in layer.uniqueValues(idx) if v is not None and str(v) != "NULL"})
    cats = []
    for i, v in enumerate(values):
        sym = QgsFillSymbol.createSimple(
            {"color": FILL_PALETTE[i % len(FILL_PALETTE)], "outline_color": "#555555", "outline_width": "0.2"}
        )
        cats.append(QgsRendererCategory(v, sym, v))
    unk = QgsFillSymbol.createSimple({"color": "#bbbbbb", "style": "b_diagonal", "outline_color": "#ff0000"})
    cats.append(QgsRendererCategory(None, unk, "?"))
    layer.setRenderer(QgsCategorizedSymbolRenderer("unit_code", cats))
    layer.triggerRepaint()


class StylePostProcessor(QgsProcessingLayerPostProcessorInterface):
    """Keeps a reference to itself; Processing does not take ownership in Python."""

    _alive = []

    def __init__(self, kind, renderer=None):
        super().__init__()
        self.kind = kind
        self.renderer = renderer

    def postProcessLayer(self, layer, context, feedback):  # noqa: N802
        try:
            if self.kind == "trace":
                style_trace_layer(layer)
            elif self.kind == "geology":
                style_geology_layer(layer, self.renderer)
            elif self.kind == "check":
                style_check_layer(layer)
        except Exception as e:  # styling must never fail the algorithm
            feedback.reportError(str(e))

    @classmethod
    def create(cls, kind, renderer=None):
        inst = cls(kind, renderer)
        cls._alive.append(inst)
        del cls._alive[:-20]
        return inst
