#!/usr/bin/env python3
"""从 QGIS 工程导出 2 张基于 DEM 的流域站点分布图（打印质量 A4 横向，300 dpi）。"""
import os
import sys
from qgis.core import (QgsApplication, QgsProject, QgsPrintLayout, QgsLayoutItemMap,
                       QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemScaleBar,
                       QgsLayoutItemPicture, QgsLayoutSize, QgsLayoutPoint,
                       QgsUnitTypes, QgsRectangle, QgsMapSettings, QgsLayoutItemPage,
                       QgsLayoutExporter, QgsLayerTree)
from qgis.PyQt.QtCore import QRectF, QSizeF, Qt, QSize
from qgis.PyQt.QtGui import QColor, QFont

QgsApplication.setPrefixPath("/Applications/QGIS.app/Contents", True)
QgsApplication.setPluginPath("/Applications/QGIS.app/Contents/PlugIns/qgis")
app = QgsApplication([], False)
app.initQgis()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "报告书", "图")
os.makedirs(OUT, exist_ok=True)

p = QgsProject.instance()
p.read(os.path.join(BASE, "manas_hydro.qgz"))

root = p.layerTreeRoot()
LAY = {l.name(): l for l in p.mapLayers().values()}

# 盆地范围（用于地图范围）
basin = LAY["流域界线"]
ext = basin.extent()
ext.grow((ext.width() + ext.height()) * 0.04)


def set_vis(names_on, names_off):
    for n in names_on:
        nd = root.findLayer(LAY[n].id())
        if nd:
            nd.setItemVisibilityChecked(True)
    for n in names_off:
        nd = root.findLayer(LAY[n].id())
        if nd:
            nd.setItemVisibilityChecked(False)


def layer_node(name):
    return root.findLayer(LAY[name].id())


def make_map(path, title, subtitle, vis_on, vis_off, legend_layers):
    set_vis(vis_on, vis_off)

    layout = QgsPrintLayout(p)
    layout.initializeDefaults()
    page = layout.pageCollection().pages()[0]
    # A4 横向
    pc = layout.pageCollection()
    pc.beginPageSizeChange()
    pc.page(0).setPageSize("A4", QgsLayoutItemPage.Landscape)
    pc.endPageSizeChange()

    # 主地图
    m = QgsLayoutItemMap(layout)
    m.setRect(QRectF(8, 26, 236, 158))
    m.setFrameEnabled(True)
    m.setFrameStrokeColor(QColor("#333333"))
    crs = p.crs()
    m.setCrs(crs)
    m.zoomToExtent(ext)
    m.setLayers([l for l in p.mapLayers().values()
                 if root.findLayer(l.id()).isVisible()])
    layout.addLayoutItem(m)

    # 标题
    t = QgsLayoutItemLabel(layout)
    t.setText(title)
    t.setFont(QFont("PingFang SC", 22, 75))
    t.adjustSizeToText()
    t.attemptMove(QgsLayoutPoint(8, 6, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(t)

    s = QgsLayoutItemLabel(layout)
    s.setText(subtitle)
    s.setFont(QFont("PingFang SC", 10, 50))
    s.adjustSizeToText()
    s.attemptMove(QgsLayoutPoint(9, 20, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(s)

    # 图例
    if legend_layers:
        from qgis.core import QgsLayerTree
        _tree = QgsLayerTree()
        for nm in legend_layers:
            _tree.addLayer(LAY[nm])
        lg = QgsLayoutItemLegend(layout)
        lg.setTitle("图例")
        lg.model().setRootGroup(_tree)
        lg.setLinkedMap(m)
        lg.setFrameEnabled(True)
        lg.setFrameStrokeColor(QColor("#999999"))
        lg.setLegendFilterByMapEnabled(False)
        lg.setSymbolWidth(7.0)
        lg.setSymbolHeight(5.0)
        lg.attemptMove(QgsLayoutPoint(249, 30, QgsUnitTypes.LayoutMillimeters))
        lg.setFixedSize(QgsLayoutSize(44, 90, QgsUnitTypes.LayoutMillimeters))
        layout.addLayoutItem(lg)

    # 比例尺
    sb = QgsLayoutItemScaleBar(layout)
    sb.setStyle("Line Ticks Up")
    sb.setLinkedMap(m)
    sb.setUnits(QgsUnitTypes.DistanceKilometers)
    sb.setNumberOfSegments(4)
    sb.setNumberOfSegmentsLeft(1)
    sb.setUnitLabel("km")
    sb.setFont(QFont("PingFang SC", 9))
    sb.applyDefaultSize()
    sb.attemptMove(QgsLayoutPoint(12, 190, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(sb)

    # 指北针（文字）
    na = QgsLayoutItemLabel(layout)
    na.setText("N ↑")
    na.setFont(QFont("PingFang SC", 14, 75))
    na.adjustSizeToText()
    na.attemptMove(QgsLayoutPoint(248, 188, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(na)

    # 导出
    settings = QgsLayoutExporter(layout).ImageExportSettings()
    settings.dpi = 300
    settings.imageSize = QSize(3508, 2480)
    QgsLayoutExporter(layout).exportToImage(path, settings)
    sv = QgsLayoutExporter.SvgExportSettings()
    sv.dpi = 300
    QgsLayoutExporter(layout).exportToSvg(path.replace(".png", ".svg"), sv)
    print("[图]", os.path.basename(path), "(png + svg)")


# 图 1：DEM 地形晕渲 + 子流域 + 河网 + 站点
make_map(
    os.path.join(OUT, "图2-1_站点分布图_DEM晕渲.png"),
    "玛纳斯河流域水文站点分布图",
    "底图：DEM 地形晕渲（30 m）　流域面积 1711.07 km²　测站 26 处",
    ["地形晕渲 (Hillshade)", "子流域 (6 个)", "河网 (3 级以上)", "流域界线",
     "测站布设（雨量/流量/水位/水质/气象站）"],
    ["ESRI 卫星影像（在线·全球）", "卫星影像（离线备用）", "DEM 高程 (30 m)",
     "等高线 (40 m，显示 100 m 整倍，带高程注记)", "坡度 (30 m)", "汇流累积量（像元数）"],
    ["测站布设（雨量/流量/水位/水质/气象站）", "河网 (3 级以上)"])

# 图 2：DEM 高程分级 + 等高线 + 河网 + 站点
make_map(
    os.path.join(OUT, "图2-2_站点分布图_DEM高程分级.png"),
    "玛纳斯河流域水文站点分布图（高程分级）",
    "底图：DEM 高程分级渲染 + 100 m 等高线　高程 2183～5097 m",
    ["DEM 高程 (30 m)", "等高线 (40 m，显示 100 m 整倍，带高程注记)",
     "河网 (3 级以上)", "流域界线", "测站布设（雨量/流量/水位/水质/气象站）"],
    ["ESRI 卫星影像（在线·全球）", "卫星影像（离线备用）", "地形晕渲 (Hillshade)",
     "子流域 (6 个)", "坡度 (30 m)", "汇流累积量（像元数）"],
    ["测站布设（雨量/流量/水位/水质/气象站）", "DEM 高程 (30 m)"])

app.exitQgis()
print("两张站点分布图完成 →", OUT)
