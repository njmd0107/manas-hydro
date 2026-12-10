#!/usr/bin/env python3
"""生成可直接用 QGIS 打开的工程文件 (.qgz)：图层、配色、叠放顺序都已配好。"""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from qgis.core import (QgsApplication, QgsProject, QgsRasterLayer, QgsVectorLayer,
                       QgsCoordinateReferenceSystem, QgsRectangle,
                       QgsReferencedRectangle, QgsColorRampShader, QgsRasterShader,
                       QgsSingleBandPseudoColorRenderer, QgsHillshadeRenderer,
                       QgsCategorizedSymbolRenderer, QgsRendererCategory,
                       QgsGraduatedSymbolRenderer, QgsRendererRange,
                       QgsFillSymbol, QgsLineSymbol, QgsMarkerSymbol,
                       QgsPalLayerSettings, QgsTextFormat, QgsTextBufferSettings,
                       QgsVectorLayerSimpleLabeling, QgsUnitTypes, QgsProperty)
from qgis.PyQt.QtGui import QColor, QFont

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
OUT = (BASE if os.path.isdir(os.path.join(BASE, "vector"))
       else os.path.join(BASE, "out"))   # 兼容两种目录结构
GPKG = os.path.join(OUT, "vector", "manas_hydro.gpkg")
RAST = os.path.join(OUT, "raster")
RBA = os.path.join(OUT, "raster", "basin")
QGS = os.path.join(OUT, "manas_hydro.qgz")

QgsApplication.setPrefixPath("/Applications/QGIS.app/Contents", True)
QgsApplication.setPluginPath("/Applications/QGIS.app/Contents/PlugIns/qgis")
app = QgsApplication([], False)
app.initQgis()

proj = QgsProject.instance()
proj.setCrs(QgsCoordinateReferenceSystem("EPSG:32645"))
proj.setTitle("玛纳斯河上游流域水文自动测报系统规划 — 基础地理与水文分析")

added = []


def add_raster(path, name, style=None, opacity=None):
    lyr = QgsRasterLayer(path, name, "gdal")
    if not lyr.isValid():
        print("!! 无效栅格:", path)
        return None
    if style:
        style(lyr)
    if opacity:
        lyr.setOpacity(opacity)
    proj.addMapLayer(lyr)
    added.append(lyr)
    return lyr


def add_vector(layername, name, style=None, label=None, subset=None, path=None):
    lyr = QgsVectorLayer(f"{path or GPKG}|layername={layername}", name, "ogr")
    if not lyr.isValid():
        print("!! 无效矢量:", layername)
        return None
    if style:
        style(lyr)
    if subset:
        lyr.setSubsetString(subset)
    if label:
        label(lyr)
    proj.addMapLayer(lyr)
    added.append(lyr)
    return lyr


def labeler(field, size=9, bold=True, dist=1.5, expr=False):
    def _f(lyr):
        s = QgsPalLayerSettings()
        if expr:
            s.fieldName = field
            s.isExpression = True
        else:
            s.fieldName = field
        f = QgsTextFormat()
        f.setFont(QFont("PingFang SC", size, QFont.Bold if bold else QFont.Normal))
        f.setSize(size)
        f.setSizeUnit(QgsUnitTypes.RenderPoints)
        buf = QgsTextBufferSettings()
        buf.setEnabled(True); buf.setSize(1.5); buf.setColor(QColor("white"))
        f.setBuffer(buf)
        s.setFormat(f)
        s.dist = dist
        lyr.setLabeling(QgsVectorLayerSimpleLabeling(s))
        lyr.setLabelsEnabled(True)
    return _f


# ================================================================ 从下往上叠加
# 1) 本地影像底图（已裁剪到流域及周边 3 km，界外无像素）
# 1a) 在线全球影像（可随意缩放平移）
_xyz = ("type=xyz&url=https://server.arcgisonline.com/ArcGIS/rest/services/"
        "World_Imagery/MapServer/tile/{z}/{y}/{x}&zmax=17&zmin=0")
_bm = QgsRasterLayer(_xyz.replace("{", "%7B").replace("}", "%7D"),
                     "ESRI 卫星影像（在线·全球）", "wms")
if _bm.isValid():
    proj.addMapLayer(_bm); added.append(_bm)
    print("在线影像图层已加载")
else:
    print("!! 在线影像加载失败（断网时正常）")

# 1b) 本地离线影像（备用，默认关闭）
add_raster(os.path.join(RAST, "basemap_manas.tif"), "卫星影像（离线备用）")

# 2) 晕渲
hs = add_raster(os.path.join(RBA, "hillshade_30m_basin.tif"), "地形晕渲 (Hillshade)",
                opacity=0.55)
if hs:
    hs.setOpacity(0.55)


# 3) DEM 分色
def style_dem(lyr):
    ramp = [(0.00, "#2b6a2b"), (0.12, "#7ba05b"), (0.28, "#d9c27a"),
            (0.45, "#c08a4a"), (0.62, "#9c6b3f"), (0.78, "#8d8d8d"),
            (0.90, "#e8e8e8"), (1.00, "#ffffff")]
    zmin, zmax = 578.0, 5242.0
    fcn = QgsColorRampShader()
    fcn.setColorRampType(QgsColorRampShader.Interpolated)
    fcn.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(zmin + (zmax - zmin) * f, QColor(c),
                                         f"{zmin + (zmax - zmin) * f:.0f} m")
        for f, c in ramp])
    sh = QgsRasterShader(); sh.setRasterShaderFunction(fcn)
    r = QgsSingleBandPseudoColorRenderer(lyr.dataProvider(), 1, sh)
    r.setClassificationMin(zmin); r.setClassificationMax(zmax)
    lyr.setRenderer(r)


add_raster(os.path.join(RBA, "dem_30m_basin.tif"), "DEM 高程 (30 m)", style_dem, opacity=0.85)


# 4) 坡度
def style_slope(lyr):
    ramp = [(0, "#1a9850"), (5, "#91cf60"), (15, "#d9ef8b"), (25, "#fee08b"),
            (35, "#fc8d59"), (45, "#d73027"), (60, "#7f0000")]
    fcn = QgsColorRampShader()
    fcn.setColorRampType(QgsColorRampShader.Interpolated)
    fcn.setColorRampItemList([QgsColorRampShader.ColorRampItem(z, QColor(c), f"{z}°")
                              for z, c in ramp])
    sh = QgsRasterShader(); sh.setRasterShaderFunction(fcn)
    r = QgsSingleBandPseudoColorRenderer(lyr.dataProvider(), 1, sh)
    r.setClassificationMin(0); r.setClassificationMax(60)
    lyr.setRenderer(r)


add_raster(os.path.join(RBA, "slope_30m_basin.tif"), "坡度 (30 m)", style_slope, opacity=0.75)


# 5) 汇流累积
def style_acc(lyr):
    fcn = QgsColorRampShader()
    fcn.setColorRampType(QgsColorRampShader.Interpolated)
    fcn.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(1, QColor("#ffffff"), "1"),
        QgsColorRampShader.ColorRampItem(2000, QColor("#9ecae1"), "2"),
        QgsColorRampShader.ColorRampItem(20000, QColor("#3182bd"), "20"),
        QgsColorRampShader.ColorRampItem(200000, QColor("#08306b"), "200")])
    sh = QgsRasterShader(); sh.setRasterShaderFunction(fcn)
    r = QgsSingleBandPseudoColorRenderer(lyr.dataProvider(), 1, sh)
    r.setClassificationMin(1); r.setClassificationMax(600000)
    lyr.setRenderer(r)


add_raster(os.path.join(RBA, "flowacc_30m_basin.tif"), "汇流累积量（像元数）", style_acc, opacity=0.9)


# 6) 等高线（只显示 100 m 整数倍）
def style_contour(lyr):
    s = QgsLineSymbol.createSimple({"color": "255,170,40,200", "width": "0.22"})
    lyr.renderer().setSymbol(s)


def label_contour(lyr):
    s = QgsPalLayerSettings()
    s.fieldName = "elev"
    s.placement = QgsPalLayerSettings.Line
    s.priority = 3          # 沿线上标注（曲线排布）
    s.linePlacementFlags = QgsPalLayerSettings.OnLine
    f = QgsTextFormat()
    f.setFont(QFont("PingFang SC", 7, QFont.Normal))
    f.setSize(7); f.setSizeUnit(QgsUnitTypes.RenderPoints)
    f.setColor(QColor("#7a3f00"))
    buf = QgsTextBufferSettings(); buf.setEnabled(True); buf.setSize(1.4)
    buf.setColor(QColor("white"))
    f.setBuffer(buf)
    s.setFormat(f)
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(s))
    lyr.setLabelsEnabled(True)


add_vector("contours", "等高线 (40 m，显示 100 m 整倍，带高程注记)",
           style_contour, label_contour, subset="elev % 100 = 0",
           path=os.path.join(OUT, "vector", "contours_basin.gpkg"))


# 7) 河网
PALETTE = ["#e6194b", "#3cb44b", "#4363d8", "#911eb4", "#f58231", "#46f0f0",
           "#f032e6", "#bcf60c", "#008080", "#9a6324", "#800000", "#808000"]


def style_rivers(lyr):
    widths = {1: 0.25, 2: 0.4, 3: 0.7, 4: 1.1, 5: 1.6, 6: 2.2}
    colors = {1: "#6baed6", 2: "#4292c6", 3: "#2171b5", 4: "#08519c",
              5: "#08306b", 6: "#00204d"}
    ranges = []
    for o in range(1, 7):
        sym = QgsLineSymbol.createSimple({"color": colors[o], "width": str(widths[o])})
        ranges.append(QgsRendererRange(o - 1, o, sym, f"{o} 级"))
    lyr.setRenderer(QgsGraduatedSymbolRenderer("strahler", ranges))


add_vector("streams", "河网 (3 级以上)", style_rivers,
           subset="strahler >= 3")


# 8) 子流域
def style_subbasin(lyr):
    cats = []
    vals = sorted(lyr.uniqueValues(lyr.fields().indexOf("sub_id")))
    for i, fid in enumerate(vals):
        sym = QgsFillSymbol.createSimple({
            "color": PALETTE[i % len(PALETTE)], "outline_color": "30,30,30,255",
            "outline_width": "0.4"})
        sym.setOpacity(0.45)
        cats.append(QgsRendererCategory(int(fid), sym, f"子流域 S{int(fid)}"))
    lyr.setRenderer(QgsCategorizedSymbolRenderer("sub_id", cats))


add_vector("subbasins", "子流域 (6 个)", style_subbasin,
           labeler("concat('S', \"sub_id\", '  ', round(\"area_km2\"), ' km²')",
                   size=9, expr=True))

# 9) 流域界线
def style_basin(lyr):
    lyr.renderer().setSymbol(QgsFillSymbol.createSimple({
        "color": "0,0,0,0", "outline_color": "220,0,0,255", "outline_width": "0.9"}))


add_vector("basin", "流域界线", style_basin, labeler("name", size=11))

# 10) 站点
def style_points(lyr):
    lyr.renderer().setSymbol(QgsMarkerSymbol.createSimple({
        "name": "star", "color": "255,212,0", "size": "4",
        "outline_color": "0,0,0", "outline_width": "0.4"}))


add_vector("points", "站点 / 控制节点", style_points, labeler("name", size=9))

# 11) 测站布设（雨量站 / 支流流量站 / 干流控制站）
def style_stations(lyr):
    kinds = {"雨量站": ("circle", "#1f77b4", "3.6", "255"),
             "支流流量站": ("square", "#2ca02c", "3.4", "255"),
             "干流控制站": ("star", "#d62728", "5.4", "255"),
             "气象站": ("triangle", "#6a1b9a", "10.0", "0"),
             "水位站": ("diamond", "#00acc1", "3.8", "255"),
             "水质站": ("hexagon", "#8e24aa", "4.0", "255")}
    cats = []
    for k, (shape, color, size, alpha) in kinds.items():
        sym = QgsMarkerSymbol.createSimple({
            "name": shape,
            "color": "0,0,0,0" if k == "气象站" else color,
            "size": size,
            "outline_color": color if k == "气象站" else "0,0,0",
            "outline_width": "1.0" if k == "气象站" else "0.4"})
        cats.append(QgsRendererCategory(k, sym, k))
    lyr.setRenderer(QgsCategorizedSymbolRenderer("stype", cats))


def label_stations(lyr):
    """气象站标签朝上、其他朝下，避免同址站点标签互压"""
    s_ = QgsPalLayerSettings()
    s_.fieldName = "code"
    f = QgsTextFormat()
    f.setFont(QFont("PingFang SC", 8, QFont.Bold))
    f.setSize(8); f.setSizeUnit(QgsUnitTypes.RenderPoints)
    buf = QgsTextBufferSettings()
    buf.setEnabled(True); buf.setSize(1.5); buf.setColor(QColor("white"))
    f.setBuffer(buf)
    s_.setFormat(f)
    s_.offsetUnits = QgsUnitTypes.RenderPoints
    s_.offsetX, s_.offsetY = 0, -7
    s_.priority = 10          # 测站标注优先，不被面标注挤掉
    try:
        props = s_.dataDefinedProperties()
        props.setProperty(
            QgsPalLayerSettings.OffsetXY,
            QgsProperty.fromExpression(
                "if(\"stype\"='气象站', '0,16', '0,-8')"))
    except Exception as e:
        print("标签偏移未生效:", e)
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(s_))
    lyr.setLabelsEnabled(True)


_st = QgsVectorLayer(os.path.join(OUT, "vector", "stations.gpkg") + "|layername=stations",
                     "测站布设（雨量/流量/水位/水质/气象站）", "ogr")
if _st.isValid():
    style_stations(_st)
    label_stations(_st)
    proj.addMapLayer(_st)
    added.append(_st)
    print("测站图层已加入")
else:
    print("!! 测站图层无效")

# ================================================================ 默认只显示影像+矢量，栅格专题默认关闭
root = proj.layerTreeRoot()
for lyr in added:
    node = root.findLayer(lyr.id())
    if node and lyr.name() in ("DEM 高程 (30 m)", "坡度 (30 m)",
                               "汇流累积量（像元数）", "地形晕渲 (Hillshade)",
                               "卫星影像（离线备用）", "站点 / 控制节点"):
        node.setItemVisibilityChecked(False)
    # 缩小到 1:50 万以上自动隐藏，避免缩远后标注堆在一起
    if lyr.type() == 0:
        lyr.setMinimumScale(500000)

# ================================================================ 视图与保存
_b = [l for l in added if l.name() == "流域界线"][0].extent()
_pad = 12000
proj.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(
    QgsRectangle(_b.xMinimum() - _pad, _b.yMinimum() - _pad,
                 _b.xMaximum() + _pad, _b.yMaximum() + _pad), proj.crs()))
print("视图范围:", [round(v) for v in (_b.xMinimum()-_pad, _b.yMinimum()-_pad,
                                       _b.xMaximum()+_pad, _b.yMaximum()+_pad)])
proj.write(QGS)
print("图层数:", len(added))
for l in added:
    print("  -", l.name())
print("已写出:", QGS)

app.exitQgis()
