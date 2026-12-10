#!/usr/bin/env python3
"""批量生成课程设计专题图（卫星底图 + 专题叠加）。"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.collections import LineCollection
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import matplotlib.patheffects as pe
import geopandas as gpd
from shapely.geometry import Point
import hydro, maps

MDIR = os.path.join(hydro.OUT, "图件")
os.makedirs(MDIR, exist_ok=True)
GPKG = os.path.join(hydro.OUT, "vector", "manas_hydro.gpkg")

basin = gpd.read_file(GPKG, layer="basin")
subs = gpd.read_file(GPKG, layer="subbasins")
riv = gpd.read_file(GPKG, layer="streams")
pts = gpd.read_file(GPKG, layer="points")
b = basin.total_bounds
PAD = 10000
EXT = (b[0] - PAD, b[1] - PAD, b[2] + PAD, b[3] + PAD)
DEM, GT, PROJ = hydro.read_raster(os.path.join(hydro.OUT, "raster", "basin", "dem_30m_basin.tif"))
HS, _, _ = hydro.read_raster(os.path.join(hydro.OUT, "raster", "basin", "hillshade_30m_basin.tif"))
SLP, _, _ = hydro.read_raster(os.path.join(hydro.OUT, "raster", "basin", "slope_30m_basin.tif"))

DEM = np.where(DEM < -1000, np.nan, DEM)
SLP = np.where(SLP < -1000, np.nan, SLP)
HS = np.where(HS <= 0, np.nan, HS)

_BM = None


def basemap(ax, ow=None, z=None):
    """本地裁剪影像底图（流域外为白底）"""
    global _BM
    if _BM is None:
        a, g, p = hydro.read_raster(os.path.join(hydro.OUT, "raster", "basemap_manas.tif"))
        rgb = np.transpose(a, (1, 2, 0)).astype(np.uint8)
        e = (g[0], g[0] + a.shape[2] * g[1], g[3] + a.shape[1] * g[5], g[3])
        _BM = (rgb, e)
    img, e = _BM
    ax.imshow(img, extent=e, interpolation="nearest", resample=False, zorder=0)
    return e


def clip_extent(arr):
    """把栅格裁剪到 EXT 对应窗口，返回 (子数组, imshow_extent)"""
    gt = GT
    c0 = max(0, int((EXT[0] - gt[0]) / gt[1])); c1 = min(arr.shape[1], int((EXT[2] - gt[0]) / gt[1]) + 1)
    r0 = max(0, int((EXT[3] - gt[3]) / gt[5])); r1 = min(arr.shape[0], int((EXT[1] - gt[3]) / gt[5]) + 1)
    sub = arr[r0:r1, c0:c1]
    e = (gt[0] + c0 * gt[1], gt[0] + c1 * gt[1], gt[3] + r1 * gt[5], gt[3] + r0 * gt[5])
    return sub, e


def thin(arr, target=1600):
    k = max(1, int(np.ceil(max(arr.shape) / target)))
    return arr[::k, ::k], k


def outlet_xy():
    r = pts[pts["kind"] == "outlet"].iloc[0]
    return r.geometry.x, r.geometry.y


def contour_lines(d, extent, interval=100.0, base=0.0, proj=PROJ):
    d = np.nan_to_num(np.asarray(d, dtype=np.float32), nan=-9999.0)
    """用 GDAL 生成等高线（避免 matplotlib 对 contourpy 的依赖）。"""
    from osgeo import gdal as _gdal, ogr as _ogr, osr as _osr
    h, w = d.shape
    gt = (extent[0], (extent[1] - extent[0]) / w, 0.0,
          extent[3], 0.0, -(extent[3] - extent[2]) / h)
    tmp = os.path.join(hydro.WORK, "_tmp_contour.tif")
    hydro.write_raster(tmp, d.astype(np.float32), gt, proj, nodata=-9999)
    src = _gdal.Open(tmp)
    mem = _ogr.GetDriverByName("Memory").CreateDataSource("m")
    srs = _osr.SpatialReference(); srs.ImportFromEPSG(32645)
    lyr = mem.CreateLayer("c", srs, _ogr.wkbLineString)
    lyr.CreateField(_ogr.FieldDefn("elev", _ogr.OFTReal))
    _gdal.ContourGenerate(src.GetRasterBand(1), interval, base, [], 0, 0, lyr, -1, 0)
    out = []
    for f in lyr:
        g = f.GetGeometryRef()
        if g is None:
            continue
        n = g.GetGeometryCount()
        parts = [g.GetGeometryRef(i) for i in range(n)] if n else [g]
        for p in parts:
            if p is None or p.GetPointCount() < 2:
                continue
            out.append((np.array([p.GetX(k) for k in range(p.GetPointCount())]),
                        np.array([p.GetY(k) for k in range(p.GetPointCount())]),
                        float(f.GetField("elev"))))
    src = None; mem = None
    os.remove(tmp)
    return out


def plot_contours(ax, lines, interval=100, index_every=500, zorder=5,
                  spacing=7000, min_clear=5000):
    """绘制等高线并沿线密集标注高程（仿 QGIS/ArcGIS 的 inline label）。"""
    minor = [l for l in lines if l[2] % index_every != 0]
    major = [l for l in lines if l[2] % index_every == 0]
    if minor:
        ax.add_collection(LineCollection([np.column_stack(p[:2]) for p in minor],
                                         colors="#ffe082", linewidths=0.35,
                                         alpha=0.85, zorder=zorder))
    if major:
        ax.add_collection(LineCollection([np.column_stack(p[:2]) for p in major],
                                         colors="#ff8f00", linewidths=1.0, zorder=zorder + 1))
    xl = ax.get_xlim(); yl = ax.get_ylim()
    mx = (xl[1] - xl[0]) * 0.035; my = (yl[1] - yl[0]) * 0.035
    placed = []
    for group, color, fs in ((minor, "#8a6d00", 5.2), (major, "#7a3f00", 6.2)):
        for xs, ys, z in group:
            if len(xs) < 8:
                continue
            d = np.hypot(np.diff(xs), np.diff(ys))
            s = np.concatenate([[0.0], np.cumsum(d)])
            total = float(s[-1])
            if total < spacing * 0.4:
                continue
            n = max(1, int(total / spacing))
            for k in range(n):
                t = total * (k + 0.5) / n
                i = int(np.searchsorted(s, t))
                i = min(max(i, 3), len(xs) - 4)
                x, y = xs[i], ys[i]
                if not (xl[0] + mx < x < xl[1] - mx and yl[0] + my < y < yl[1] - my):
                    continue
                if any((x - px) ** 2 + (y - py) ** 2 < min_clear ** 2 for px, py in placed):
                    continue
                placed.append((x, y))
                dx = xs[i + 3] - xs[i - 3]
                dy = ys[i + 3] - ys[i - 3]
                ang = np.degrees(np.arctan2(dy, dx))
                if ang > 90:
                    ang -= 180
                if ang < -90:
                    ang += 180
                ax.text(x, y, f"{z:.0f}", fontsize=fs, color=color, rotation=ang,
                        rotation_mode="anchor", ha="center", va="center",
                        zorder=zorder + 2,
                        path_effects=[pe.withStroke(linewidth=2.2, foreground="white")])


# ------------------------------------------------------------------ 图1
def fig_location():
    fig, ax, ow = maps.new_fig(EXT)
    basemap(ax, ow)
    basin.plot(ax=ax, facecolor="none", edgecolor="#ff2d2d", lw=2.2, zorder=6)
    for o, lw, col in [(3, 0.7, "#1e88e5"), (4, 1.2, "#1565c0"),
                       (5, 1.8, "#0d47a1"), (6, 2.5, "#002171")]:
        s = riv[riv["strahler"] == o]
        if len(s):
            s.plot(ax=ax, color=col, lw=lw, zorder=7)
    x, y = outlet_xy()
    ax.plot(x, y, marker="*", ms=20, mfc="#ffd400", mec="k", mew=1.2, zorder=12)
    ax.annotate("K 断面\n(85°47′E, 43°27′N)\n集水面积 1711 $km^2$", xy=(x, y),
                xytext=(x - 15000, y - 12000), ha="center",
                fontsize=10, fontweight="bold", zorder=13,
                bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="k", alpha=0.85),
                arrowprops=dict(arrowstyle="->", lw=1.2))
    _m = riv[riv["strahler"] == riv["strahler"].max()]
    if len(_m):
        _c = _m.geometry.union_all().centroid
        _L = float(basin.iloc[0].get("main_stem_km", 71.3))
        ax.annotate(f"玛纳斯河干流\n({_L:.0f} km)", xy=(_c.x, _c.y),
                    xytext=(_c.x + 13000, _c.y - 9000), fontsize=10, color="#002171",
                    fontweight="bold", ha="center", zorder=13,
                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#002171", alpha=0.9),
                    arrowprops=dict(arrowstyle="->", color="#002171", lw=1.1))
    leg = [Line2D([0], [0], color=c, lw=w, label=f"{o} 级") for o, w, c in
           [(3, 0.7, "#1e88e5"), (4, 1.2, "#1565c0"),
            (5, 1.8, "#0d47a1"), (6, 2.5, "#002171")]]
    leg.append(Line2D([0], [0], color="#ff2d2d", lw=2.2, label="流域界线"))
    ax.legend(handles=leg, loc="upper left", fontsize=9, framealpha=0.9, edgecolor="k",
              title="河网 Strahler 分级", title_fontsize=9)
    maps.finish(fig, ax, "图1  玛纳斯河上游流域位置与河网分布", os.path.join(MDIR, "fig01_location.png"), EXT, sb=20)


# ------------------------------------------------------------------ 图2
def fig_subbasin():
    fig, ax, ow = maps.new_fig(EXT)
    basemap(ax, ow)
    cmap = plt.get_cmap("tab20")
    for k, (_, r) in enumerate(subs.iterrows()):
        gpd.GeoSeries([r.geometry]).plot(ax=ax, facecolor=cmap(k % 20), alpha=0.45,
                                         edgecolor="k", lw=1.0, zorder=4)
        p = r.geometry.representative_point()
        ax.text(p.x, p.y, f"S{r['sub_id']}\n{r['area_km2']:.0f} $km^2$", ha="center", va="center",
                fontsize=8.5, fontweight="bold", color="k", zorder=9,
                path_effects=[pe.withStroke(linewidth=2.6, foreground="white")])
    riv[riv["strahler"] >= 3].plot(ax=ax, color="#0d47a1", lw=0.55, alpha=0.8, zorder=7)
    basin.plot(ax=ax, facecolor="none", edgecolor="#d50000", lw=2.2, zorder=8)
    x, y = outlet_xy()
    ax.plot(x, y, marker="*", ms=18, mfc="#ffd400", mec="k", mew=1.2, zorder=12)
    ax.legend(handles=[Patch(facecolor="gray", alpha=0.45, edgecolor="k", label=f"子流域({len(subs)} 个)"),
                       Line2D([0], [0], color="#d50000", lw=2, label="流域界线"),
                       Line2D([0], [0], color="#0d47a1", lw=1, label="河网")],
              loc="upper left", fontsize=9, framealpha=0.9, edgecolor="k")
    maps.finish(fig, ax, "图2  玛纳斯河上游流域子流域划分", os.path.join(MDIR, "fig02_subbasin.png"), EXT, sb=20)


# ------------------------------------------------------------------ 图3
def fig_hillshade():
    """老师示范款：卫星影像 + 矩形晕渲块 + 子流域叠加"""
    fig, ax, ow = maps.new_fig(EXT)
    basemap(ax, ow)
    hs, e = clip_extent(HS)
    ax.imshow(np.ma.masked_invalid(hs), extent=e, cmap="gray", alpha=0.55, vmin=0,
              vmax=255, interpolation="bilinear", zorder=3)
    cmap = plt.get_cmap("tab20")
    for k, (_, r) in enumerate(subs.iterrows()):
        gpd.GeoSeries([r.geometry]).plot(ax=ax, facecolor=cmap(k % 20), alpha=0.32,
                                         edgecolor="k", lw=0.7, zorder=4)
        p = r.geometry.representative_point()
        ax.text(p.x, p.y, f"S{r['sub_id']}\n{r['area_km2']:.0f} $km^2$", ha="center",
                va="center", fontsize=8.5, fontweight="bold", zorder=9,
                path_effects=[pe.withStroke(linewidth=2.6, foreground="white")])
    d, e2 = clip_extent(DEM)
    d2, _k = thin(d, 1500)
    plot_contours(ax, contour_lines(d2, e2, 100), 100, 500, zorder=6, spacing=11000)
    riv[riv["strahler"] >= 3].plot(ax=ax, color="#0d47a1", lw=0.8, zorder=7)
    basin.plot(ax=ax, facecolor="none", edgecolor="#d50000", lw=2.0, zorder=8)
    x, y = outlet_xy()
    ax.plot(x, y, marker="*", ms=18, mfc="#ffd400", mec="k", mew=1.2, zorder=12)
    ax.legend(handles=[Patch(facecolor="gray", alpha=0.5, edgecolor="k", label="地形晕渲"),
                       Line2D([0], [0], color="#ffe082", lw=0.8, label="等高线 100 m"),
                       Line2D([0], [0], color="#ff8f00", lw=1.2, label="计曲线 500 m"),
                       Patch(facecolor="gray", alpha=0.35, edgecolor="k", label="子流域"),
                       Line2D([0], [0], color="#d50000", lw=2, label="流域界线"),
                       Line2D([0], [0], color="#0d47a1", lw=1, label="河网")],
              loc="upper left", fontsize=9, framealpha=0.9, edgecolor="k")
    maps.finish(fig, ax, "图3  流域地形晕渲、等高线与子流域叠加", os.path.join(MDIR, "fig03_hillshade.png"), EXT, sb=10)


# ------------------------------------------------------------------ 图4
def fig_contour():
    fig, ax, ow = maps.new_fig(EXT)
    basemap(ax, ow)
    d, e = clip_extent(DEM)
    d2, k = thin(d, 1500)
    ny, nx = d2.shape
    xs = np.linspace(e[0], e[1], nx); ys = np.linspace(e[3], e[2], ny)
    _lines = contour_lines(d2, e, 500)          # 流域尺度只画 500 m 计曲线
    ax.add_collection(LineCollection([np.column_stack(p[:2]) for p in _lines],
                                     colors="#ff8f00", linewidths=0.55, zorder=6))
    for xs, ys, z in _lines[::max(1, len(_lines) // 18)]:
        k = len(xs) // 2
        ax.text(xs[k], ys[k], f"{z:.0f}", fontsize=6.5, color="#4e2600",
                ha="center", va="center", zorder=8,
                path_effects=[pe.withStroke(linewidth=2.0, foreground="white")])
    riv[riv["strahler"] >= 3].plot(ax=ax, color="#0d47a1", lw=1.4, zorder=7)
    basin.plot(ax=ax, facecolor="none", edgecolor="#ff2d2d", lw=2.0, zorder=8)
    ax.legend(handles=[Line2D([0], [0], color="#ff8f00", lw=1.2, label="等高线 500 m")],
              loc="upper left", fontsize=9, framealpha=0.9, edgecolor="k")
    maps.finish(fig, ax, "图4  流域等高线图（500 m）", os.path.join(MDIR, "fig04_contour.png"), EXT, sb=20)


# ------------------------------------------------------------------ 图5
def fig_dem():
    fig, ax, ow = maps.new_fig(EXT)
    hs, e = clip_extent(HS)
    ax.imshow(hs, extent=e, cmap="gray", vmin=0, vmax=255, zorder=0)
    d, e2 = clip_extent(DEM)
    d2, k = thin(d, 1500)
    im = ax.imshow(np.ma.masked_invalid(d2), extent=e2, cmap="terrain", vmin=500,
                   vmax=5300, alpha=0.78, interpolation="bilinear", zorder=2)
    _cl = contour_lines(d2, e2, 500)
    ax.add_collection(LineCollection([np.column_stack(p[:2]) for p in _cl],
                                     colors="k", linewidths=0.5, zorder=5))
    basin.plot(ax=ax, facecolor="none", edgecolor="#d50000", lw=2.0, zorder=8)
    ax.set_position([0.02, 0.02, 0.845, 0.925])
    cax = fig.add_axes([0.885, 0.26, 0.020, 0.42])
    cb = fig.colorbar(im, cax=cax)
    cb.set_label("高程 / m", fontsize=10)
    cb.ax.tick_params(labelsize=8)
    maps.finish(fig, ax, "图5  流域数字高程模型（DEM）分级", os.path.join(MDIR, "fig05_dem.png"), EXT, sb=20)


# ------------------------------------------------------------------ 图6
def fig_slope():
    fig, ax, ow = maps.new_fig(EXT)
    basemap(ax, ow)
    s, e = clip_extent(SLP)
    s = np.where(s > 60, 60, s)
    bounds = [0, 5, 15, 25, 35, 45, 60]
    cols = ["#1a9850", "#91cf60", "#d9ef8b", "#fee08b", "#fc8d59", "#d73027"]
    cmap = ListedColormap(cols)
    norm = BoundaryNorm(bounds, cmap.N)
    s2, k = thin(s, 1500)
    ax.imshow(np.ma.masked_invalid(s2), extent=e, cmap=cmap, norm=norm, alpha=0.72,
              interpolation="nearest", zorder=3)
    basin.plot(ax=ax, facecolor="none", edgecolor="#d50000", lw=2.0, zorder=8)
    riv[riv["strahler"] >= 3].plot(ax=ax, color="#0d47a1", lw=1.3, zorder=7)
    labels = ["0-5", "5-15", "15-25", "25-35", "35-45", ">45"]
    ax.legend(handles=[Patch(facecolor=c, alpha=0.85, edgecolor="k", label=f"{l}°")
                       for c, l in zip(cols, labels)],
              loc="upper left", fontsize=9, title="坡度", title_fontsize=9, framealpha=0.9, edgecolor="k", ncol=2)
    maps.finish(fig, ax, "图6  流域坡度分级图", os.path.join(MDIR, "fig06_slope.png"), EXT, sb=20)


if __name__ == "__main__":
    which = sys.argv[1:] or ["all"]
    fns = dict(location=fig_location, subbasin=fig_subbasin, hillshade=fig_hillshade,
               contour=fig_contour, dem=fig_dem, slope=fig_slope)
    for k, f in fns.items():
        if "all" in which or k in which:
            print(">>>", k)
            f()
