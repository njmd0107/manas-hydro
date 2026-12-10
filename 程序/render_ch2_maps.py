#!/usr/bin/env python3
"""补出报告第 2 章的两张图：流域范围与子流域、地形晕渲与等高线。"""
import os
from qgis.core import (QgsApplication, QgsProject, QgsPrintLayout, QgsLayoutItemMap,
                       QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemScaleBar,
                       QgsLayoutSize, QgsLayoutPoint, QgsUnitTypes, QgsLayoutItemPage,
                       QgsLayoutExporter, QgsLayerTree)
from qgis.PyQt.QtCore import QRectF, QSize
from qgis.PyQt.QtGui import QColor, QFont

QgsApplication.setPrefixPath("/Applications/QGIS.app/Contents", True)
QgsApplication.setPluginPath("/Applications/QGIS.app/Contents/PlugIns/qgis")
app = QgsApplication([], False); app.initQgis()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "报告书", "图")
p = QgsProject.instance(); p.read(os.path.join(BASE, "manas_hydro.qgz"))
root = p.layerTreeRoot()
LAY = {l.name(): l for l in p.mapLayers().values()}

SUB = "子流域 (6 个)"; RIV = "河网 (3 级以上)"; BASIN = "流域界线"
CONT = "等高线 (40 m，显示 100 m 整倍，带高程注记)"
HILL = "地形晕渲 (Hillshade)"; DEM = "DEM 高程 (30 m)"
ST = "测站布设（雨量/流量/水位/水质/气象站）"
OFF_ALWAYS = ["ESRI 卫星影像（在线·全球）", "卫星影像（离线备用）", "坡度 (30 m)",
              "汇流累积量（像元数）", "站点 / 控制节点"]

ext = LAY[BASIN].extent()
pad = max(ext.width(), ext.height()) * 0.06
from qgis.core import QgsRectangle
ext = QgsRectangle(ext.xMinimum() - pad, ext.yMinimum() - pad,
                   ext.xMaximum() + pad, ext.yMaximum() + pad)


def vis(on):
    for n in OFF_ALWAYS:
        nd = root.findLayer(LAY[n].id())
        if nd:
            nd.setItemVisibilityChecked(False)
    for n in LAY:
        nd = root.findLayer(LAY[n].id())
        if nd:
            nd.setItemVisibilityChecked(n in on)


def make(name, title, sub, on, legend_layers):
    vis(on)
    layout = QgsPrintLayout(p); layout.initializeDefaults()
    pc = layout.pageCollection(); pc.beginPageSizeChange()
    pc.page(0).setPageSize("A4", QgsLayoutItemPage.Landscape); pc.endPageSizeChange()

    m = QgsLayoutItemMap(layout)
    m.setRect(QRectF(12, 28, 234, 160))
    m.setFrameEnabled(True); m.setFrameStrokeColor(QColor("#000000"))
    m.setCrs(p.crs()); m.zoomToExtent(ext)
    m.setLayers([l for l in p.mapLayers().values()
                 if root.findLayer(l.id()) and root.findLayer(l.id()).isVisible()])
    layout.addLayoutItem(m)

    t = QgsLayoutItemLabel(layout); t.setText(title)
    f = QFont("PingFang SC", 19, QFont.Bold); f.setBold(True); t.setFont(f)
    t.adjustSizeToText()
    t.attemptMove(QgsLayoutPoint(12, 8, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(t)

    s = QgsLayoutItemLabel(layout); s.setText(sub)
    s.setFont(QFont("PingFang SC", 10)); s.adjustSizeToText()
    s.attemptMove(QgsLayoutPoint(13, 21, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(s)

    tree = QgsLayerTree()
    for nm in legend_layers:
        tree.addLayer(LAY[nm])
    lg = QgsLayoutItemLegend(layout); lg.setTitle("图　例")
    lg.model().setRootGroup(tree); lg.setLinkedMap(m)
    lg.setLegendFilterByMapEnabled(False)
    lg.setFrameEnabled(True); lg.setFrameStrokeColor(QColor("#000000"))
    lg.setSymbolWidth(6.0); lg.setSymbolHeight(4.0)
    lg.attemptMove(QgsLayoutPoint(250, 32, QgsUnitTypes.LayoutMillimeters))
    lg.setFixedSize(QgsLayoutSize(40, 90, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(lg)

    sb = QgsLayoutItemScaleBar(layout); sb.setStyle("Line Ticks Up")
    sb.setLinkedMap(m); sb.setUnits(QgsUnitTypes.DistanceKilometers)
    sb.setNumberOfSegments(4); sb.setNumberOfSegmentsLeft(1); sb.setUnitLabel("km")
    sb.setFont(QFont("PingFang SC", 9)); sb.applyDefaultSize()
    sb.attemptMove(QgsLayoutPoint(15, 192, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(sb)

    na = QgsLayoutItemLabel(layout); na.setText("N")
    f2 = QFont("PingFang SC", 14, QFont.Bold); f2.setBold(True); na.setFont(f2)
    na.adjustSizeToText()
    na.attemptMove(QgsLayoutPoint(240, 190, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(na)

    exp = QgsLayoutExporter(layout)
    st = QgsLayoutExporter.ImageExportSettings(); st.dpi = 300
    st.imageSize = QSize(3508, 2480)
    exp.exportToImage(os.path.join(OUT, name + ".png"), st)
    sv = QgsLayoutExporter.SvgExportSettings(); sv.dpi = 300
    exp.exportToSvg(os.path.join(OUT, name + ".svg"), sv)
    print("[图]", name)


make("图2-1_流域范围与子流域", "玛纳斯河上游流域范围与子流域划分",
     "流域面积 1711.07 km²　子流域 6 个　干流长 71.30 km",
     [SUB, RIV, BASIN, ST], [SUB, RIV])

make("图2-2_地形晕渲与等高线", "玛纳斯河流域地形晕渲与等高线",
     "高程 2183～5097 m　等高距 100 m　流域面积 1711.07 km²",
     [HILL, CONT, SUB, RIV, BASIN], [HILL, CONT, SUB])

app.exitQgis()
print("完成")
