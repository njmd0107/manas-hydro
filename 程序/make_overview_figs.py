#!/usr/bin/env python3
"""为《项目概况》生成配套图件：交通区位、通信分区、地形剖面、气象站分布、河网分级。"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import matplotlib.patheffects as pe
import geopandas as gpd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro, maps

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(BASE, "项目概况", "图片")
GPKG = os.path.join(BASE, "vector", "manas_hydro.gpkg")

basin = gpd.read_file(GPKG, layer="basin")
subs = gpd.read_file(GPKG, layer="subbasins")
riv = gpd.read_file(GPKG, layer="streams")
st = gpd.read_file(os.path.join(BASE, "vector", "stations.gpkg"), layer="stations")
qx = gpd.read_file(os.path.join(BASE, "vector", "stations.gpkg"), layer="stations")  # 占位

DEM, GT, _ = hydro.read_raster(os.path.join(BASE, "raster", "basin", "dem_30m_basin.tif"))
DEM = np.where(DEM < -1000, np.nan, DEM)
b = basin.total_bounds


def save(fig, name):
    p = os.path.join(IMG, name)
    fig.savefig(p, dpi=fig.dpi, facecolor="white")
    plt.close(fig)
    print("[图]", name, f"{os.path.getsize(p)/1e6:.1f} MB")


# ============================================ 1) 河网分级图（水文）
EXT = (b[0] - 6000, b[1] - 6000, b[2] + 6000, b[3] + 6000)
fig, ax, ow = maps.new_fig(EXT)
ax.set_xlim(EXT[0], EXT[2]); ax.set_ylim(EXT[1], EXT[3])
COL = {1: "#c6dbef", 2: "#9ecae1", 3: "#6baed6", 4: "#3182bd", 5: "#08519c", 6: "#08306b"}
W = {1: 0.25, 2: 0.35, 3: 0.55, 4: 0.85, 5: 1.3, 6: 1.9}
for o in range(1, 7):
    d = riv[riv.strahler == o]
    if len(d):
        d.plot(ax=ax, color=COL[o], lw=W[o], zorder=2 + o)
basin.plot(ax=ax, facecolor="none", edgecolor="#d50000", lw=1.8, zorder=9)
ax.legend(handles=[Line2D([0], [0], color=COL[o], lw=W[o] + 0.3, label=f"{o} 级")
                   for o in range(1, 7)] + [Line2D([0], [0], color="#d50000", lw=1.8, label="流域界线")],
          loc="upper left", fontsize=9, framealpha=0.92, edgecolor="k", title="Strahler 分级",
          title_fontsize=9)
maps.scalebar(ax, EXT, 10); maps.north_arrow(ax, EXT)
ax.set_xticks([]); ax.set_yticks([])
for s in ax.spines.values():
    s.set_linewidth(1.2)
ax.set_title("流域河网分级图（1～6 级，共 881 段）", fontsize=14, fontweight="bold", pad=10)
save(fig, "03_河网分级图.jpg")


# ============================================ 2) 通信条件分区图
fig, ax, ow = maps.new_fig(EXT)
ax.set_xlim(EXT[0], EXT[2]); ax.set_ylim(EXT[1], EXT[3])
hs, _, _ = hydro.read_raster(os.path.join(BASE, "raster", "basin", "hillshade_30m_basin.tif"))
hs = np.where(hs <= 0, np.nan, hs)
he = (GT[0], GT[0] + DEM.shape[1] * GT[1], GT[3] + DEM.shape[0] * GT[5], GT[3])
ax.imshow(np.ma.masked_invalid(hs), extent=he, cmap="gray", vmin=0, vmax=255, alpha=0.35, zorder=0)

levels = [0, 2500, 3200, 3800, 6000]
cmap = ListedColormap(["#a6dba0", "#fee08b", "#fdae61", "#d73027"])
norm = BoundaryNorm(levels, cmap.N)
ax.imshow(np.ma.masked_invalid(DEM), extent=he, cmap=cmap, norm=norm, alpha=0.55,
          interpolation="bilinear", zorder=1)
basin.plot(ax=ax, facecolor="none", edgecolor="#333333", lw=1.6, zorder=5)
st.plot(ax=ax, marker="^", markersize=7, color="#1f77b4", edgecolor="k", linewidth=0.5, zorder=6)
ax.legend(handles=[Patch(facecolor="#a6dba0", edgecolor="k", label="< 2500 m　4G 强 / 2G 有"),
                   Patch(facecolor="#fee08b", edgecolor="k", label="2500–3200 m　4G 弱 / 2G 有"),
                   Patch(facecolor="#fdae61", edgecolor="k", label="3200–3800 m　无 4G / 2G 弱"),
                   Patch(facecolor="#d73027", edgecolor="k", label="> 3800 m　无公网"),
                   Line2D([0], [0], marker="^", color="w", markerfacecolor="#1f77b4",
                          markeredgecolor="k", markersize=8, label="测站")],
          loc="upper left", fontsize=8.5, framealpha=0.94, edgecolor="k",
          title="公网信号条件", title_fontsize=9)
maps.scalebar(ax, EXT, 10); maps.north_arrow(ax, EXT)
ax.set_xticks([]); ax.set_yticks([])
for s in ax.spines.values():
    s.set_linewidth(1.2)
ax.set_title("流域公网通信条件分区图", fontsize=14, fontweight="bold", pad=10)
save(fig, "04_通信条件分区图.jpg")


# ============================================ 3) 地形剖面图（南北 / 东西）
def profile(line_start, line_end, n=400):
    xs = np.linspace(line_start[0], line_end[0], n)
    ys = np.linspace(line_start[1], line_end[1], n)
    cols = ((xs - GT[0]) / GT[1]).astype(int)
    rows = ((ys - GT[3]) / GT[5]).astype(int)
    ok = (rows >= 0) & (rows < DEM.shape[0]) & (cols >= 0) & (cols < DEM.shape[1])
    z = np.full(n, np.nan)
    z[ok] = DEM[rows[ok], cols[ok]]
    d = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xs), np.diff(ys)))]) / 1000
    return d, z


fig, axes = plt.subplots(2, 1, figsize=(9, 7), dpi=200)
sx = b[0] + (b[2] - b[0]) * 0.62
d1, z1 = profile((sx, b[1] - 2000), (b[0] + (b[2] - b[0]) * 0.55, b[3] + 2000))
d2, z2 = profile((b[0] + (b[2] - b[0]) * 0.05, b[1] + (b[3] - b[1]) * 0.55),
                 (b[2] + 2000, b[1] + (b[3] - b[1]) * 0.55))

for ax, d, z, t in ((axes[0], d1, z1, "(a) 南北向剖面（沿主河道方向）"),
                    (axes[1], d2, z2, "(b) 东西向剖面（横穿流域）")):
    ax.fill_between(d, 1800, z, color="#d9c9a8", alpha=0.85)
    ax.plot(d, z, color="#6b4f2a", lw=1.2)
    ax.set_ylim(1800, 5400)
    ax.set_xlim(0, d[-1])
    ax.set_ylabel("海拔 / m", fontsize=10)
    ax.grid(alpha=0.25, ls="--")
    ax.set_title(t, fontsize=11, loc="left")
    ax.axhline(3600, color="#e67700", ls="--", lw=0.9, alpha=0.8)
    ax.text(d[-1] * 0.01, 3640, "3600 m 雪线", fontsize=8, color="#e67700")
axes[1].set_xlabel("水平距离 / km", fontsize=10)
fig.suptitle("流域地形剖面图", fontsize=14, fontweight="bold")
fig.tight_layout()
save(fig, "05_地形剖面图.jpg")


# ============================================ 4) 气象站分布图
fig, ax, ow = maps.new_fig(EXT)
img, e = maps.build_basemap(EXT, ow, z=11)
ax.imshow(img, extent=e, interpolation="nearest", resample=False, zorder=0)
basin.plot(ax=ax, facecolor="none", edgecolor="#ff2d2d", lw=1.8, zorder=4)
QX = [("出山口气象站", 85.78341, 43.45052, 2201),
      ("中山气象站", 85.98836, 43.32245, 3343),
      ("西支气象站", 85.60740, 43.33263, 3617)]
for i, (name, lon, lat, elev) in enumerate(QX, 1):
    x, y = hydro.ll_to_xy(lon, lat)
    ax.plot(x, y, marker="^", ms=14, mfc="#ffd400", mec="k", mew=1.0, zorder=7)
    ax.annotate(f"{name}\n{elev} m", xy=(x, y), xytext=(0, -26), textcoords="offset points",
                ha="center", va="top", fontsize=9, fontweight="bold", zorder=8,
                path_effects=[pe.withStroke(linewidth=2.6, foreground="white")])
maps.scalebar(ax, EXT, 10); maps.north_arrow(ax, EXT)
ax.set_xticks([]); ax.set_yticks([])
for s in ax.spines.values():
    s.set_linewidth(1.2)
ax.set_title("拟设气象站位置图（3 处）", fontsize=14, fontweight="bold", pad=10)
save(fig, "06_气象站分布图.jpg")


# ============================================ 5) 交通区位图
EXT2 = (b[0] - 45000, b[1] - 45000, b[2] + 45000, b[3] + 45000)
fig, ax, ow = maps.new_fig(EXT2, width_in=8.0)
img, e = maps.build_basemap(EXT2, ow, z=9, style="World_Street_Map")
ax.imshow(img, extent=e, interpolation="nearest", resample=False, zorder=0)
basin.plot(ax=ax, facecolor="#e6194b", alpha=0.18, edgecolor="#c00000", lw=1.8, zorder=3)
riv[riv.strahler >= 4].plot(ax=ax, color="#1565c0", lw=0.8, zorder=2)
CITY = [("乌鲁木齐", 87.617, 43.792), ("石河子", 86.050, 44.300),
        ("玛纳斯县", 86.216, 44.305), ("呼图壁", 86.900, 44.190)]
for name, lon, lat in CITY:
    x, y = hydro.ll_to_xy(lon, lat)
    ax.plot(x, y, marker="s", ms=8, mfc="white", mec="#333", mew=1.2, zorder=6)
    ax.annotate(name, xy=(x, y), xytext=(7, 5), textcoords="offset points",
                fontsize=9, fontweight="bold", zorder=7,
                path_effects=[pe.withStroke(linewidth=2.4, foreground="white")])
x, y = hydro.ll_to_xy(85.78341, 43.45052)
ax.plot(x, y, marker="*", ms=18, mfc="#ffd400", mec="k", zorder=8)
ax.annotate("K 断面\n(流域出口)", xy=(x, y), xytext=(10, -18), textcoords="offset points",
            fontsize=9, fontWeight="bold", zorder=9,
            path_effects=[pe.withStroke(linewidth=2.6, foreground="white")])
maps.scalebar(ax, EXT2, 50); maps.north_arrow(ax, EXT2)
ax.set_xticks([]); ax.set_yticks([])
for s in ax.spines.values():
    s.set_linewidth(1.2)
ax.set_title("项目区交通区位图", fontsize=14, fontweight="bold", pad=10)
save(fig, "07_交通区位图.jpg")
print("全部完成")
