#!/usr/bin/env python3
"""第二步：把 QGIS 地图主体合成为规范版式（标题 + 图例 + 比例尺 + 指北针）。

图例为程序绘制，位置与条目完全可控，不会被裁切。
输出 PNG（300 dpi）与 SVG。
"""
import json
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, Circle, FancyBboxPatch
from matplotlib.lines import Line2D
import numpy as np

plt.rcParams["font.sans-serif"] = ["PingFang SC", "Arial Unicode MS", "SimHei",
                                   "STHeiti", "Heiti SC"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["svg.fonttype"] = "none"

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.path.join(BASE, "报告书", "图", "_tmp")
OUT = os.path.join(BASE, "报告书", "图")

INF = json.load(open(os.path.join(TMP, "extent.json")))
MAP_W_M = INF["xmax"] - INF["xmin"]

# ---- 读取测站并换算到图像像素坐标（用于绘制站码）
import pandas as pd
from pyproj import Transformer

_ST = pd.read_csv(os.path.join(BASE, "统计表", "stations.csv"))
_to_utm = Transformer.from_crs(4326, 32645, always_xy=True)


def station_px(row):
    x, y = _to_utm.transform(row["lon"], row["lat"])
    px = (x - INF["xmin"]) / (INF["xmax"] - INF["xmin"]) * INF["width_px"]
    py = (INF["ymax"] - y) / (INF["ymax"] - INF["ymin"]) * INF["height_px"]
    return px, py


STATIONS = [(r["code"], *station_px(r)) for _, r in _ST.iterrows()]

# 站点符号（与工程内一致）
STATION = [
    ("雨量站", "o", "#1f77b4", "filled", 7.5),
    ("支流流量站", "s", "#2ca02c", "filled", 7.0),
    ("干流控制站", "*", "#d62728", "filled", 11.0),
    ("水位站", "D", "#00acc1", "filled", 6.8),
    ("水质站", "h", "#8e24aa", "filled", 7.0),
    ("气象站", "^", "#6a1b9a", "hollow", 8.5),
]


def compose(body, out_name, title, subtitle, show_contour=False):
    fig = plt.figure(figsize=(11.7, 8.3), dpi=300)
    fig.patch.set_facecolor("white")

    # ---------- 地图区
    ax = fig.add_axes([0.045, 0.125, 0.700, 0.696])
    img = plt.imread(os.path.join(TMP, body + ".png"))
    ax.imshow(img, interpolation="bilinear")
    # 站码注记：白底小标签，保证在任何底图上都清晰
    for code, px, py in STATIONS:
        ax.annotate(code, xy=(px, py), xytext=(8, -8), textcoords="offset points",
                    fontsize=7.2, color="black", zorder=20,
                    bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="#666666",
                              lw=0.3, alpha=0.88))
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_edgecolor("black"); s.set_linewidth(1.0)

    # ---------- 标题
    fig.text(0.045, 0.945, title, fontsize=19, fontweight="bold", va="center", ha="left")
    fig.text(0.047, 0.905, subtitle, fontsize=9.5, va="center", ha="left", color="#222222")

    # ---------- 图例
    lax = fig.add_axes([0.770, 0.255, 0.205, 0.52])
    lax.set_xlim(0, 1); lax.set_ylim(0, 1); lax.axis("off")
    lax.add_patch(FancyBboxPatch((0.0, 0.0), 1.0, 1.0, boxstyle="square,pad=0",
                                 fc="white", ec="black", lw=0.8,
                                 transform=lax.transAxes, clip_on=False))
    lax.text(0.5, 0.965, "图　例", ha="center", va="top", fontsize=10.5,
             fontweight="bold")

    y = 0.895
    dy = 0.072

    # 测站
    lax.text(0.07, y + 0.035, "测站", fontsize=8.6, fontweight="bold", va="bottom")
    y -= 0.02
    for name, mk, col, kind, size in STATION:
        if kind == "hollow":
            lax.plot(0.14, y, marker=mk, ms=size, mec=col, mfc="none",
                     mew=1.3, ls="none")
        else:
            lax.plot(0.14, y, marker=mk, ms=size, mec="black", mfc=col,
                     mew=0.4, ls="none")
        lax.text(0.27, y, name, fontsize=8.2, va="center")
        y -= dy

    # 线状要素
    y -= 0.015
    lax.text(0.07, y + 0.035, "线状要素", fontsize=8.6, fontweight="bold", va="bottom")
    y -= 0.02
    lax.plot([0.08, 0.21], [y, y], color="#b00020", lw=1.6)
    lax.text(0.27, y, "流域界线", fontsize=8.2, va="center")
    y -= dy
    lax.plot([0.08, 0.21], [y, y], color="#3182bd", lw=1.9)
    lax.text(0.27, y, "主要河流", fontsize=8.2, va="center")
    y -= dy
    lax.plot([0.08, 0.21], [y, y], color="#3182bd", lw=0.7)
    lax.text(0.27, y, "支沟（1～4 级）", fontsize=8.2, va="center")
    y -= dy
    if show_contour:
        lax.plot([0.08, 0.21], [y, y], color="#7f7f7f", lw=0.5)
        lax.text(0.27, y, "等高线（100 m）", fontsize=8.2, va="center")
        y -= dy
    # 底图说明
    y -= 0.01
    base_note = "DEM 高程分级" if show_contour else "DEM 地形晕渲"
    lax.text(0.07, y, "底图：" + base_note, fontsize=7.8, va="center", color="#333333")

    # ---------- 比例尺
    sax = fig.add_axes([0.045, 0.045, 0.30, 0.045])
    sax.set_xlim(0, 20); sax.set_ylim(0, 1); sax.axis("off")
    sax.plot([0, 20], [0.62, 0.62], color="black", lw=1.2)
    for i, x in enumerate([0, 5, 10, 15, 20]):
        h = 0.34 if i % 2 == 0 else 0.22
        sax.plot([x, x], [0.62, 0.62 + h], color="black", lw=1.0)
        sax.text(x, 0.20, str(x), ha="center", va="center", fontsize=7.6)
    sax.text(21.2, 0.2, "km", ha="left", va="center", fontsize=7.6)

    # ---------- 指北针
    nax = fig.add_axes([0.700, 0.845, 0.045, 0.075])
    nax.set_xlim(0, 1); nax.set_ylim(0, 1); nax.axis("off")
    nax.add_patch(Polygon([[0.5, 0.05], [0.28, 0.62], [0.5, 0.50], [0.72, 0.62]],
                          closed=True, fc="black", ec="black"))
    nax.text(0.5, 0.88, "N", ha="center", va="center", fontsize=10,
             fontweight="bold")

    # ---------- 外框（整图）
    fig.add_artist(Rectangle((0.018, 0.018), 0.964, 0.964, transform=fig.transFigure,
                             fill=False, ec="black", lw=1.2))

    fig.savefig(os.path.join(OUT, out_name + ".png"), dpi=300, facecolor="white")
    fig.savefig(os.path.join(OUT, out_name + ".svg"), facecolor="white")
    plt.close(fig)
    print("[合成]", out_name, "(png + svg)")


compose("map_body_1", "图2-1_站点分布图_DEM晕渲",
        "玛纳斯河流域水文站点分布图",
        "底图：DEM 地形晕渲（30 m）　　流域面积 1711.07 km²　　测站 26 处",
        show_contour=False)

compose("map_body_2", "图2-2_站点分布图_DEM高程分级",
        "玛纳斯河流域水文站点分布图（高程分级）",
        "底图：DEM 高程分级渲染 + 等高线　　高程 2183～5097 m",
        show_contour=True)

print("完成 →", OUT)
