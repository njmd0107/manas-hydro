#!/usr/bin/env python3
"""重出第 2 章两张图：QGIS 渲染地图主体 + 程序合成图例/比例尺/指北针。"""
import json
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, FancyBboxPatch
from qgis.core import (QgsApplication, QgsProject, QgsMapSettings,
                       QgsMapRendererParallelJob, QgsRectangle, QgsLayerTreeLayer,
                       QgsCategorizedSymbolRenderer)
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QColor

plt.rcParams["font.sans-serif"] = ["PingFang SC", "Arial Unicode MS", "SimHei"]
plt.rcParams["svg.fonttype"] = "none"

QgsApplication.setPrefixPath("/Applications/QGIS.app/Contents", True)
QgsApplication.setPluginPath("/Applications/QGIS.app/Contents/PlugIns/qgis")
app = QgsApplication([], False); app.initQgis()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "报告书", "图")
TMP = os.path.join(OUT, "_tmp")
os.makedirs(TMP, exist_ok=True)

p = QgsProject.instance()
p.read(os.path.join(BASE, "manas_hydro.qgz"))
root = p.layerTreeRoot()
LAY = {l.name(): l for l in p.mapLayers().values()}

SUB = "子流域 (6 个)"
RIV = "河网 (3 级以上)"
BASIN = "流域界线"
CONT = "等高线 (40 m，显示 100 m 整倍，带高程注记)"
HILL = "地形晕渲 (Hillshade)"
ST = "测站布设（雨量/流量/水位/水质/气象站）"
OFF = ["ESRI 卫星影像（在线·全球）", "卫星影像（离线备用）", "坡度 (30 m)",
       "汇流累积量（像元数）", "站点 / 控制节点", "DEM 高程 (30 m)"]

# 取子流域配色
subcols = []
r = LAY[SUB].renderer()
if isinstance(r, QgsCategorizedSymbolRenderer):
    for cat in r.categories():
        c = cat.symbol().color()
        subcols.append((cat.value(), c.name()))

# 取河流颜色
rivcol = "#3182bd"
rr = LAY[RIV].renderer()
if isinstance(rr, QgsCategorizedSymbolRenderer) and rr.categories():
    rivcol = rr.categories()[0].symbol().color().name()

ext = LAY[BASIN].extent()
pad = max(ext.width(), ext.height()) * 0.08
ext = QgsRectangle(ext.xMinimum() - pad, ext.yMinimum() - pad,
                   ext.xMaximum() + pad, ext.yMaximum() + pad)
W, H = 2720, 1920


def visible_in_order():
    out = []
    def walk(n):
        if isinstance(n, QgsLayerTreeLayer):
            if n.isVisible() and n.layer():
                out.append(n.layer())
        else:
            for ch in n.children():
                walk(ch)
    walk(root)
    return out


def render(name, on):
    for n in LAY:
        nd = root.findLayer(LAY[n].id())
        if nd:
            nd.setItemVisibilityChecked(n in on)
    ms = QgsMapSettings()
    ms.setLayers(visible_in_order())
    ms.setDestinationCrs(p.crs())
    ms.setExtent(ext)
    ms.setOutputSize(QSize(W, H))
    ms.setOutputDpi(300)
    ms.setBackgroundColor(QColor("white"))
    ms.setFlag(QgsMapSettings.Antialiasing, True)
    job = QgsMapRendererParallelJob(ms)
    job.start(); job.waitForFinished()
    path = os.path.join(TMP, name + ".png")
    job.renderedImage().save(path)
    print("[主体]", name)
    return path


def compose(body, out_name, title, subtitle, legend_rows, note=None):
    fig = plt.figure(figsize=(11.7, 8.3), dpi=300)
    fig.patch.set_facecolor("white")
    ax = fig.add_axes([0.045, 0.125, 0.700, 0.696])
    ax.imshow(plt.imread(body), interpolation="bilinear")
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_edgecolor("black"); s.set_linewidth(1.0)

    fig.text(0.045, 0.945, title, fontsize=19, fontweight="bold", va="center")
    fig.text(0.047, 0.905, subtitle, fontsize=9.5, va="center", color="#222222")

    lax = fig.add_axes([0.772, 0.255, 0.200, 0.52])
    lax.set_xlim(0, 1); lax.set_ylim(0, 1); lax.axis("off")
    lax.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="square,pad=0",
                                 fc="white", ec="black", lw=0.8,
                                 transform=lax.transAxes, clip_on=False))
    lax.text(0.5, 0.965, "图　例", ha="center", va="top", fontsize=10.5, fontweight="bold")

    n = len(legend_rows)
    y = 0.88
    step = min(0.075, 0.55 / max(n, 1))
    for row in legend_rows:
        kind = row[0]
        if kind == "patch":
            _, color, label, style = row
            lax.add_patch(Rectangle((0.07, y - 0.018), 0.13, 0.036, fc=color,
                                    ec="black", lw=0.5, ls=style))
        elif kind == "line":
            _, color, label, lw, style = row
            lax.plot([0.07, 0.20], [y, y], color=color, lw=lw, ls=style)
        elif kind == "text":
            _, label, bold = row
            lax.text(0.05, y, label, fontsize=8.4, va="center",
                     fontweight="bold" if bold else "normal")
            y -= step * 0.8
            continue
        lax.text(0.24, y, label, fontsize=8.0, va="center")
        y -= step

    if note:
        lax.text(0.05, max(y - 0.02, 0.04), note, fontsize=7.4, va="top", color="#333333")

    sax = fig.add_axes([0.045, 0.045, 0.30, 0.045])
    sax.set_xlim(0, 20); sax.set_ylim(0, 1); sax.axis("off")
    sax.plot([0, 20], [0.62, 0.62], color="black", lw=1.2)
    for i, x in enumerate([0, 5, 10, 15, 20]):
        h = 0.34 if i % 2 == 0 else 0.22
        sax.plot([x, x], [0.62, 0.62 + h], color="black", lw=1.0)
        sax.text(x, 0.20, str(x), ha="center", va="center", fontsize=7.6)
    sax.text(21.2, 0.2, "km", ha="left", va="center", fontsize=7.6)

    nax = fig.add_axes([0.700, 0.845, 0.045, 0.075])
    nax.set_xlim(0, 1); nax.set_ylim(0, 1); nax.axis("off")
    nax.add_patch(Polygon([[0.5, 0.05], [0.28, 0.62], [0.5, 0.50], [0.72, 0.62]],
                          closed=True, fc="black", ec="black"))
    nax.text(0.5, 0.88, "N", ha="center", va="center", fontsize=10, fontweight="bold")

    fig.add_artist(Rectangle((0.018, 0.018), 0.964, 0.964, transform=fig.transFigure,
                             fill=False, ec="black", lw=1.2))
    fig.savefig(os.path.join(OUT, out_name + ".png"), dpi=300, facecolor="white")
    fig.savefig(os.path.join(OUT, out_name + ".svg"), facecolor="white")
    plt.close(fig)
    print("[合成]", out_name)


# ---------------- 图 2-1 流域范围与子流域
b1 = render("ch2_body_1", [SUB, RIV, BASIN, ST])
rows1 = [("text", "子流域", True)]
for i, (val, col) in enumerate(subcols):
    rows1.append(("patch", col, f"S{i+1}", "--"))
rows1 += [("text", "线状要素", True),
          ("line", "#b00020", "流域界线", 1.6, "-"),
          ("line", rivcol, "主要河流", 1.6, "-"),
          ("line", rivcol, "支沟（1～4 级）", 0.6, "-")]
compose(b1, "图2-1_流域范围与子流域", "玛纳斯河上游流域范围与子流域划分",
        "流域面积 1711.07 km²　子流域 6 个　干流长 71.30 km　测站 26 处",
        rows1, note="底图：30 m DEM 地形晕渲")

# ---------------- 图 2-2 地形晕渲与等高线
b2 = render("ch2_body_2", [HILL, CONT, SUB, RIV, BASIN])
rows2 = [("text", "地形", True),
         ("patch", "#f0f0f0", "低（约 2180 m）", "-"),
         ("patch", "#9a9a9a", "中（约 3600 m）", "-"),
         ("patch", "#4d4d4d", "高（约 5100 m）", "-"),
         ("text", "线状要素", True),
         ("line", "#7f7f7f", "等高线（100 m）", 0.5, "-"),
         ("line", rivcol, "河流", 1.2, "-"),
         ("line", "#b00020", "流域界线", 1.6, "-")]
compose(b2, "图2-2_地形晕渲与等高线", "玛纳斯河流域地形晕渲与等高线",
        "高程 2183～5097 m　等高距 100 m　流域面积 1711.07 km²",
        rows2, note="晕渲：30 m DEM，光照方位 315°")

app.exitQgis()
print("完成")
