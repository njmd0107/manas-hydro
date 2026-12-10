#!/usr/bin/env python3
"""第一步：从 QGIS 工程渲染地图主体（不含图例、标题等装饰）。

输出 map_body_1.png / map_body_2.png 及 extent.json（供合成脚本使用）。
"""
import json
import os
from qgis.core import (QgsApplication, QgsProject, QgsMapSettings, QgsMapRendererParallelJob,
                       QgsRectangle, QgsLayoutItemPage, QgsLayerTreeLayer)
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QColor

QgsApplication.setPrefixPath("/Applications/QGIS.app/Contents", True)
QgsApplication.setPluginPath("/Applications/QGIS.app/Contents/PlugIns/qgis")
app = QgsApplication([], False)
app.initQgis()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.path.join(BASE, "报告书", "图", "_tmp")
os.makedirs(TMP, exist_ok=True)

p = QgsProject.instance()
p.read(os.path.join(BASE, "manas_hydro.qgz"))
root = p.layerTreeRoot()
LAY = {l.name(): l for l in p.mapLayers().values()}

# 站点符号放大（成图用，不改原工程）
def enlarge_stations():
    from qgis.core import (QgsCategorizedSymbolRenderer, QgsRendererCategory,
                           QgsMarkerSymbol)
    kinds = {"雨量站": ("circle", "#1f77b4", "6.0"),
             "支流流量站": ("square", "#2ca02c", "5.6"),
             "干流控制站": ("star", "#d62728", "8.6"),
             "水位站": ("diamond", "#00acc1", "5.8"),
             "水质站": ("hexagon", "#8e24aa", "6.0"),
             "气象站": ("triangle", "#6a1b9a", "7.6")}
    cats = []
    from qgis.core import QgsUnitTypes
    px = {"雨量站": 26, "支流流量站": 24, "干流控制站": 36,
          "水位站": 26, "水质站": 26, "气象站": 32}
    for k, (shape, col, _size) in kinds.items():
        sym = QgsMarkerSymbol.createSimple({
            "name": shape, "color": col,
            "outline_color": "#ffffff" if k == "干流控制站" else "#222222",
            "outline_width": "0.8"})
        for li in range(sym.symbolLayerCount()):
            lay = sym.symbolLayer(li)
            lay.setSizeUnit(QgsUnitTypes.RenderPixels)
            lay.setSize(px[k])
            lay.setStrokeWidthUnit(QgsUnitTypes.RenderPixels)
            lay.setStrokeWidth(1.2)
        cats.append(QgsRendererCategory(k, sym, k))
    stl = LAY["测站布设（雨量/流量/水位/水质/气象站）"]
    stl.setRenderer(QgsCategorizedSymbolRenderer("stype", cats))
    stl.setLabelsEnabled(False)      # 注记由 compose_maps.py 统一绘制


enlarge_stations()

# 范围：流域包围盒外扩 8%，保证四边留白、图形完整
ext = LAY["流域界线"].extent()
pad = max(ext.width(), ext.height()) * 0.08
ext = QgsRectangle(ext.xMinimum() - pad, ext.yMinimum() - pad,
                   ext.xMaximum() + pad, ext.yMaximum() + pad)

W, H = 2720, 1920      # 230 mm 宽 @300 dpi


def visible_in_order():
    """按图层树自上而下顺序返回可见图层（setLayers 要求 top→bottom）"""
    out = []

    def walk(node):
        if isinstance(node, QgsLayerTreeLayer):
            if node.isVisible() and node.layer() is not None:
                out.append(node.layer())
        else:
            for ch in node.children():
                walk(ch)

    walk(root)
    return out


def render(name, on, off):
    for n in on:
        root.findLayer(LAY[n].id()).setItemVisibilityChecked(True)
    for n in off:
        root.findLayer(LAY[n].id()).setItemVisibilityChecked(False)
    ms = QgsMapSettings()
    ms.setLayers(visible_in_order())
    ms.setDestinationCrs(p.crs())
    ms.setExtent(ext)
    ms.setOutputSize(QSize(W, H))
    ms.setOutputDpi(300)                      # 关键：否则符号按 96 dpi 绘制会被缩小
    ms.setBackgroundColor(QColor("white"))
    ms.setFlag(QgsMapSettings.Antialiasing, True)
    ms.setFlag(QgsMapSettings.DrawLabeling, True)   # 关键：否则站点注记不画
    job = QgsMapRendererParallelJob(ms)
    job.start()
    job.waitForFinished()
    img = job.renderedImage()
    path = os.path.join(TMP, name + ".png")
    img.save(path)
    print("[地图主体]", name)


OFF_BASE = ["ESRI 卫星影像（在线·全球）", "卫星影像（离线备用）", "坡度 (30 m)",
            "汇流累积量（像元数）", "站点 / 控制节点"]

render("map_body_1",
       ["地形晕渲 (Hillshade)", "河网 (3 级以上)", "流域界线",
        "测站布设（雨量/流量/水位/水质/气象站）"],
       OFF_BASE + ["DEM 高程 (30 m)", "等高线 (40 m，显示 100 m 整倍，带高程注记)", "子流域 (6 个)"])

render("map_body_2",
       ["DEM 高程 (30 m)", "等高线 (40 m，显示 100 m 整倍，带高程注记)",
        "河网 (3 级以上)", "流域界线",
        "测站布设（雨量/流量/水位/水质/气象站）"],
       OFF_BASE + ["地形晕渲 (Hillshade)", "子流域 (6 个)"])

# 经纬度范围，供合成脚本算比例尺
d = ext
info = {"xmin": d.xMinimum(), "xmax": d.xMaximum(),
        "ymin": d.yMinimum(), "ymax": d.yMaximum(),
        "width_px": W, "height_px": H,
        "crs": "EPSG:32645"}
json.dump(info, open(os.path.join(TMP, "extent.json"), "w"), indent=1)
print("extent.json 已写出")

app.exitQgis()
