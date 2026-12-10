#!/usr/bin/env python3
"""制图模块：卫星影像底图 + 专题叠加（仿 QGIS 成图）。"""
import os, sys, math, json, time
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import matplotlib.patheffects as pe
from pyproj import Transformer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro

plt.rcParams["font.sans-serif"] = ["Hiragino Sans GB", "Songti SC", "Arial Unicode MS", "STHeiti"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 200
plt.rcParams["savefig.dpi"] = 200

CACHE = os.path.join(hydro.WORK, "tiles")
os.makedirs(CACHE, exist_ok=True)
ESRI = ("https://server.arcgisonline.com/ArcGIS/rest/services/"
        "{svc}/MapServer/tile/{z}/{y}/{x}")

T_UTM2LL = Transformer.from_crs("EPSG:32645", "EPSG:4326", always_xy=True)
T_LL2UTM = Transformer.from_crs("EPSG:4326", "EPSG:32645", always_xy=True)


# ---------------------------------------------------------------- 瓦片
def _lon2px(lon, z):
    return (lon + 180.0) / 360.0 * (2 ** z) * 256.0


def _lat2px(lat, z):
    lat = np.clip(lat, -85.05, 85.05)
    s = np.sin(np.deg2rad(lat))
    return (0.5 - np.log((1 + s) / (1 - s)) / (4 * np.pi)) * (2 ** z) * 256.0


def _fetch(z, x, y, tries=4, svc="World_Imagery"):
    p = os.path.join(CACHE, f"{svc}_{z}_{x}_{y}.jpg")
    if os.path.exists(p) and os.path.getsize(p) > 500:
        return p
    import urllib.request
    url = ESRI.format(svc=svc, z=z, x=x, y=y)
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
            if len(data) > 500:
                open(p, "wb").write(data)
                return p
        except Exception:
            time.sleep(1 + k)
    return None


def build_basemap(extent, out_w, z=11, verbose=True, style="World_Imagery"):
    """extent=(xmin,ymin,xmax,ymax) UTM；返回 (rgb[h,w,3], imshow_extent)"""
    xmin, ymin, xmax, ymax = extent
    lons, lats = [], []
    for x in (xmin, xmax):
        for y in (ymin, ymax):
            lo, la = T_UTM2LL.transform(x, y)
            lons.append(lo); lats.append(la)
    lon0, lon1 = min(lons), max(lons)
    lat0, lat1 = min(lats), max(lats)
    px0 = _lon2px(lon0, z); px1 = _lon2px(lon1, z)
    py0 = _lat2px(lat1, z); py1 = _lat2px(lat0, z)
    tx0, tx1 = int(px0 // 256), int(px1 // 256)
    ty0, ty1 = int(py0 // 256), int(py1 // 256)
    nx, ny = tx1 - tx0 + 1, ty1 - ty0 + 1
    if verbose:
        print(f"[map] 影像 z{z}: {nx}x{ny} = {nx*ny} 块")
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as ex:
        paths = list(ex.map(lambda a: _fetch(z, a[0], a[1], svc=style),
                            [(tx0 + i, ty0 + j) for j in range(ny) for i in range(nx)]))
    big = np.zeros((ny * 256, nx * 256, 3), np.uint8)
    from PIL import Image
    for k, p in enumerate(paths):
        i, j = k % nx, k // nx
        if p is None:
            continue
        im = np.array(Image.open(p).convert("RGB"))
        big[j * 256:(j + 1) * 256, i * 256:(i + 1) * 256] = im

    # 目标 UTM 网格 -> 经纬度 -> 瓦片像素，双线性重采样
    h = int(round(out_w * (ymax - ymin) / (xmax - xmin)))
    xs = np.linspace(xmin, xmax, out_w)
    ys = np.linspace(ymax, ymin, h)
    XX, YY = np.meshgrid(xs, ys)
    LON, LAT = T_UTM2LL.transform(XX, YY)
    u = _lon2px(LON, z) - tx0 * 256.0
    v = _lat2px(LAT, z) - ty0 * 256.0
    H, W = big.shape[:2]
    u = np.clip(u, 0, W - 1.001); v = np.clip(v, 0, H - 1.001)
    u0 = np.floor(u).astype(np.int32); v0 = np.floor(v).astype(np.int32)
    du = (u - u0)[..., None]; dv = (v - v0)[..., None]
    out = (big[v0, u0] * (1 - du) * (1 - dv) + big[v0, u0 + 1] * du * (1 - dv)
           + big[v0 + 1, u0] * (1 - du) * dv + big[v0 + 1, u0 + 1] * du * dv)
    # 注意：matplotlib 的 extent 顺序是 (left, right, bottom, top)
    return out.astype(np.uint8), (xmin, xmax, ymin, ymax)


# ---------------------------------------------------------------- 装饰
def scalebar(ax, extent, length_km=20, loc=(0.06, 0.05), color="k"):
    xmin, ymin, xmax, ymax = extent
    L = length_km * 1000.0
    x0 = xmin + (xmax - xmin) * loc[0]
    y0 = ymin + (ymax - ymin) * loc[1]
    hgt = (ymax - ymin) * 0.006
    for i in range(2):
        ax.add_patch(plt.Rectangle((x0 + i * L / 2, y0), L / 2, hgt,
                                   facecolor=color if i == 0 else "white",
                                   edgecolor=color, lw=1.2, zorder=20))
    for i, lab in enumerate(["0", f"{length_km/2:.0f}", f"{length_km:.0f}"]):
        ax.text(x0 + i * L / 2, y0 + hgt * 2.2, lab, ha="center", va="bottom",
                fontsize=8, color=color, zorder=20,
                path_effects=[pe.withStroke(linewidth=2.5, foreground="white")])
    ax.text(x0 + L / 2, y0 + hgt * 5.0, "km", ha="center", va="bottom", fontsize=8,
            color=color, zorder=20,
            path_effects=[pe.withStroke(linewidth=2.5, foreground="white")])


def north_arrow(ax, extent, loc=(0.94, 0.90), size=0.055):
    xmin, ymin, xmax, ymax = extent
    w, hh = xmax - xmin, ymax - ymin
    cx = xmin + w * loc[0]; cy = ymin + hh * loc[1]
    s = hh * size
    ax.annotate("", xy=(cx, cy + s), xytext=(cx, cy - s * 0.6),
                arrowprops=dict(arrowstyle="-|>", color="k", lw=1.6,
                                mutation_scale=18), zorder=21)
    ax.text(cx, cy + s * 1.15, "N", ha="center", va="bottom", fontsize=13,
            fontweight="bold", zorder=21,
            path_effects=[pe.withStroke(linewidth=3, foreground="white")])


def graticule(ax, extent, step=0.25, color="white", fs=7):
    xmin, ymin, xmax, ymax = extent
    lo0, la0 = T_UTM2LL.transform(xmin, ymin)
    lo1, la1 = T_UTM2LL.transform(xmax, ymax)
    for lo in np.arange(np.ceil(lo0 / step) * step, lo1, step):
        pts = [T_LL2UTM.transform(lo, la0 + (la1 - la0) * t) for t in np.linspace(0, 1, 20)]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color=color, lw=0.5,
                alpha=0.55, ls="--", zorder=8)
        ax.text(pts[0][0], ymax, f"{lo:.2f}°E", fontsize=fs, color=color, alpha=0.9,
                ha="left", va="bottom", zorder=22)
    for la in np.arange(np.ceil(la0 / step) * step, la1, step):
        pts = [T_LL2UTM.transform(lo0 + (lo1 - lo0) * t, la) for t in np.linspace(0, 1, 20)]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color=color, lw=0.5,
                alpha=0.55, ls="--", zorder=8)
        ax.text(xmin, pts[0][1], f"{la:.2f}°N", fontsize=fs, color=color, alpha=0.9,
                ha="right", va="center", zorder=22)


def new_fig(extent, width_in=9.0, gsd=30.0):
    """按图幅长宽比建图，并让输出 1 像素正好对应 gsd 米地面距离（默认 30 m）。

    返回 (fig, ax, out_px)，out_px 为该图幅应有的栅格像素宽度，供底图重采样使用。
    """
    w = extent[2] - extent[0]; h = extent[3] - extent[1]
    out_px = int(round(w / gsd))
    dpi = out_px / (width_in * 0.97)
    fig = plt.figure(figsize=(width_in, width_in * h / w), dpi=dpi)
    ax = fig.add_axes([0.015, 0.02, 0.97, 0.905])
    return fig, ax, out_px


def finish(fig, ax, title, out, extent, sb=20, grat=True):
    ax.set_xlim(extent[0], extent[2]); ax.set_ylim(extent[1], extent[3])
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_linewidth(1.4)
    if grat:
        graticule(ax, extent)
    scalebar(ax, extent, sb)
    north_arrow(ax, extent)
    ax.set_title(title, fontsize=15, fontweight="bold", pad=10)
    fig.savefig(out, dpi=fig.dpi, facecolor="white")
    plt.close(fig)
    print("[map] ->", out)
