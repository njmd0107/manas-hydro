#!/usr/bin/env python3
"""
玛纳斯河上游流域（红山嘴水文站以上）DEM 水文分析核心库
投影 EPSG:32645 (UTM 45N)，30 m 分辨率。

算法与 GIS 工具的对应（写报告时可直接引用）：
  fill_depressions  <-> GRASS r.fill.dir / ArcGIS Fill（Wang & Liu 2006 扫描法，等价 priority-flood）
  d8_flow           <-> ArcGIS Flow Direction (D8) / GRASS r.watershed
  flow_accumulation <-> ArcGIS Flow Accumulation
  label_upstream    <-> 流域与子流域划分
  strahler_order    <-> 河网 Strahler 分级
"""
import os
import numpy as np
from osgeo import gdal, ogr, osr

gdal.UseExceptions()

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
DATA = os.path.join(BASE, "data")
WORK = os.path.join(BASE, "work")
OUT = (BASE if os.path.isdir(os.path.join(BASE, "vector"))
       else os.path.join(BASE, "out"))   # 兼容两种目录结构
for d in (WORK, OUT):
    os.makedirs(d, exist_ok=True)

EPSG = 32645
RES = 30.0
NODATA = -9999.0

# 红山嘴水文站：86°09'E, 44°13'N
OUTLET_LL = (86.1500, 44.2167)

D8 = [(-1, -1), (-1, 0), (-1, 1),
      (0, -1),           (0, 1),
      (1, -1),  (1, 0),  (1, 1)]
D8_DIST = np.array([np.sqrt(2), 1.0, np.sqrt(2), 1.0, 1.0,
                    np.sqrt(2), 1.0, np.sqrt(2)], np.float32)


# ------------------------------------------------------------------ 栅格 I/O
def read_raster(path):
    ds = gdal.Open(path)
    a = ds.ReadAsArray().astype(np.float32)
    gt = ds.GetGeoTransform()
    proj = ds.GetProjection()
    ds = None
    return a, gt, proj


def write_raster(path, arr, gt, proj, gdt=gdal.GDT_Float32, nodata=None):
    arr = np.asarray(arr)
    if arr.ndim == 2:
        arr = arr[np.newaxis]
    b, h, w = arr.shape
    drv = gdal.GetDriverByName("GTiff")
    ds = drv.Create(path, w, h, b, gdt,
                    options=["TILED=YES", "COMPRESS=DEFLATE", "BIGTIFF=IF_SAFER"])
    ds.SetGeoTransform(gt)
    ds.SetProjection(proj)
    for i in range(b):
        band = ds.GetRasterBand(i + 1)
        band.WriteArray(arr[i])
        if nodata is not None:
            band.SetNoDataValue(nodata)
    ds.FlushCache()
    ds = None


def ll_to_xy(lon, lat, epsg=EPSG):
    s_src = osr.SpatialReference(); s_src.ImportFromEPSG(4326)
    s_src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    s_dst = osr.SpatialReference(); s_dst.ImportFromEPSG(epsg)
    s_dst.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return osr.CoordinateTransformation(s_src, s_dst).TransformPoint(lon, lat)[:2]


def xy_to_ll(x, y, epsg=EPSG):
    s_src = osr.SpatialReference(); s_src.ImportFromEPSG(epsg)
    s_src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    s_dst = osr.SpatialReference(); s_dst.ImportFromEPSG(4326)
    s_dst.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return osr.CoordinateTransformation(s_src, s_dst).TransformPoint(x, y)[:2]


# ------------------------------------------------------------------ 1. 填洼
def fill_nodata_nearest(dem, valid):
    """用最近有效像元值填补 nodata（仅用于边缘零星空洞）。"""
    if valid.all():
        return dem
    from scipy.ndimage import distance_transform_edt
    idx = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    return dem[tuple(idx)].astype(np.float32)


def fill_depressions(dem, valid=None, eps=1e-3, verbose=True):
    """Priority-Flood + ε (Barnes et al. 2014)，等价 GRASS r.fill.dir / ArcGIS Fill。

    从边界出发按高程由低到高淹没：洼地抬高到溢出高程，并保留 eps 微坡度，
    保证填洼后每个像元都有严格更低的下游邻居（无平区死循环）。
    """
    import heapq
    h, w = dem.shape
    n = h * w
    W = dem.astype(np.float32).copy()
    flat = W.ravel()
    visited = np.zeros(n, bool)

    border = np.zeros((h, w), bool)
    border[0, :] = border[-1, :] = True
    border[:, 0] = border[:, -1] = True
    visited[border.ravel()] = True

    heap = [(float(flat[i]), int(i)) for i in np.nonzero(border.ravel())[0]]
    heapq.heapify(heap)

    push, pop = heapq.heappush, heapq.heappop
    offs = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))
    raised = 0
    while heap:
        z, i = pop(heap)
        r, c = divmod(i, w)
        for dr, dc in offs:
            rr = r + dr; cc = c + dc
            if 0 <= rr < h and 0 <= cc < w:
                j = rr * w + cc
                if not visited[j]:
                    visited[j] = True
                    v = flat[j]
                    if z + eps > v:
                        v = z + eps
                        flat[j] = v
                        raised += 1
                    push(heap, (float(v), j))
    if verbose:
        print(f"[fill] Priority-Flood 完成，抬高像元 {raised}")
    return flat.reshape(h, w)


# ------------------------------------------------------------------ 2. D8 流向
def d8_flow(filled):
    """返回 dir(int8, 0..7, -1=无下游) 与 down(int32 一维下游像元号)。"""
    h, w = filled.shape
    best = np.full((h, w), -np.inf, np.float32)
    dirn = np.full((h, w), -1, np.int8)
    for k, (dr, dc) in enumerate(D8):
        r0, r1 = max(0, -dr), min(h, h - dr)
        c0, c1 = max(0, -dc), min(w, w - dc)
        slope = np.full((h, w), -np.inf, np.float32)
        slope[r0:r1, c0:c1] = ((filled[r0:r1, c0:c1]
                                - filled[r0 + dr:r1 + dr, c0 + dc:c1 + dc])
                               / D8_DIST[k])
        better = slope > best
        best = np.where(better, slope, best)
        dirn = np.where(better, np.int8(k), dirn)
    dirn[best <= 0] = -1

    idx = np.arange(h * w, dtype=np.int32).reshape(h, w)
    down = np.full((h, w), -1, np.int32)
    for k, (dr, dc) in enumerate(D8):
        r0, r1 = max(0, -dr), min(h, h - dr)
        c0, c1 = max(0, -dc), min(w, w - dc)
        nb = np.full((h, w), -1, np.int32)
        nb[r0:r1, c0:c1] = idx[r0 + dr:r1 + dr, c0 + dc:c1 + dc]
        down = np.where(dirn == k, nb, down)
    return dirn, down.ravel()


# ------------------------------------------------------------------ 3. 汇流/流域
def flow_accumulation(down, filled):
    """每像元上游汇水像元数（含自身）。按填洼高程降序推进即天然拓扑序。"""
    n = down.size
    order = np.argsort(filled.ravel())[::-1]
    acc = np.ones(n, np.int32)
    d = down
    for i in order:
        j = d[i]
        if j >= 0:
            acc[j] += acc[i]
    return acc, order


def label_upstream(down, filled, seed_idx, seed_ids):
    """像元归属：沿流路向下游遇到的第一个控制点 id；-1 表示不属任一控制点。"""
    n = down.size
    order = np.argsort(filled.ravel())      # 低 -> 高：下游 -> 上游
    lab = np.full(n, -1, np.int32)
    lab[np.asarray(seed_idx, dtype=np.int64)] = np.asarray(seed_ids, dtype=np.int32)
    d = down
    for i in order:
        if lab[i] < 0:
            j = d[i]
            if j >= 0:
                lab[i] = lab[j]
    return lab


def snap_to_channel(acc2d, gt, x, y, radius_px=100, frac=0.5):
    """把测站坐标吸附到最近的主河道像元：先取邻域最大汇流量，再在汇流量
    不低于 frac*max 的河段像元中选距离测站最近者。这样得到的是测站断面，
    而不是下游任意更远的断面。"""
    h, w = acc2d.shape
    col = int((x - gt[0]) / gt[1])
    row = int((y - gt[3]) / gt[5])
    r0, r1 = max(0, row - radius_px), min(h, row + radius_px + 1)
    c0, c1 = max(0, col - radius_px), min(w, col + radius_px + 1)
    sub = acc2d[r0:r1, c0:c1]
    if sub.size == 0 or sub.max() <= 0:
        return row, col
    thr = sub.max() * frac
    rr, cc = np.nonzero(sub >= thr)
    xs = gt[0] + (c0 + cc + 0.5) * gt[1]
    ys = gt[3] + (r0 + rr + 0.5) * gt[5]
    k = int(np.argmin((xs - x) ** 2 + (ys - y) ** 2))
    return int(r0 + rr[k]), int(c0 + cc[k])


def snap_outlet(acc2d, gt, x, y, radius_px=100):
    """在给定点附近取汇流累积最大的像元作为出口。"""
    h, w = acc2d.shape
    col = int((x - gt[0]) / gt[1])
    row = int((y - gt[3]) / gt[5])
    r0, r1 = max(0, row - radius_px), min(h, row + radius_px + 1)
    c0, c1 = max(0, col - radius_px), min(w, col + radius_px + 1)
    sub = acc2d[r0:r1, c0:c1]
    k = int(np.argmax(sub))
    rr, cc = divmod(k, sub.shape[1])
    return r0 + rr, c0 + cc


# ------------------------------------------------------------------ 4. Strahler
def strahler_order(down, filled, stream):
    """Strahler 分级：必须由上游向下游推进（级数取决于上游子节点）。"""
    n = down.size
    order = np.argsort(filled.ravel())[::-1]
    st = np.zeros(n, np.int16)
    child = {}
    for i in np.nonzero(stream & (down >= 0))[0]:
        j = int(down[i])
        if stream[j]:
            child.setdefault(j, []).append(int(i))
    for i in order:
        if not stream[i]:
            continue
        ch = child.get(int(i))
        if not ch:
            st[i] = 1
        else:
            mx = max(st[c] for c in ch)
            st[i] = mx + 1 if sum(st[c] == mx for c in ch) >= 2 else mx
    return st


# ------------------------------------------------------------------ 5. 矢量化
def polygonize(mask_or_lab, gt, proj, out_path, layer="layer", field="value",
               label_array=None):
    """整型栅格 -> 面矢量（GPKG），0 视为无效。"""
    a = np.asarray(mask_or_lab).astype(np.int32)
    tmp = out_path + ".tmp.tif"
    write_raster(tmp, a, gt, proj, gdt=gdal.GDT_Int32, nodata=0)
    src = gdal.Open(tmp)
    band = src.GetRasterBand(1)
    drv = ogr.GetDriverByName("GPKG")
    if os.path.exists(out_path):
        drv.DeleteDataSource(out_path)
    dst = drv.CreateDataSource(out_path)
    srs = osr.SpatialReference(); srs.ImportFromWkt(proj)
    lyr = dst.CreateLayer(layer, srs, ogr.wkbPolygon)
    lyr.CreateField(ogr.FieldDefn(field, ogr.OFTInteger))
    gdal.Polygonize(band, band.GetMaskBand(), lyr, 0, [], callback=None)
    dst = None; src = None
    os.remove(tmp)
    return out_path


def trace_streams(down, stream, order, gt, shape):
    """河网栅格 -> 线段。返回 [(coords, strahler, length_m)]"""
    h, w = shape
    n = down.size
    sel = np.nonzero(stream & (down >= 0))[0]
    nxt = down[sel]
    ok = stream[nxt]
    up = np.bincount(nxt[ok], minlength=n).astype(np.int32)
    node = np.zeros(n, bool)
    node[sel] = (up[sel] == 0) | (up[sel] >= 2)

    def xy(i):
        r, c = divmod(int(i), w)
        return (gt[0] + (c + 0.5) * gt[1], gt[3] + (r + 0.5) * gt[5])

    segs = []
    for s in np.nonzero(node)[0]:
        coords = [xy(s)]
        cur = int(s)
        guard = 0
        while True:
            j = int(down[cur])
            if j < 0 or not stream[j]:
                break
            coords.append(xy(j))
            cur = j
            guard += 1
            if node[cur] or guard > 300000:
                break
        if len(coords) >= 2:
            L = 0.0
            for (x1, y1), (x2, y2) in zip(coords[:-1], coords[1:]):
                L += ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
            segs.append((coords, int(order[cur]), L, int(up[cur])))
    return segs


def write_lines(segs, gt, proj, out_path, layer="river"):
    drv = ogr.GetDriverByName("GPKG")
    if os.path.exists(out_path):
        drv.DeleteDataSource(out_path)
    dst = drv.CreateDataSource(out_path)
    srs = osr.SpatialReference(); srs.ImportFromWkt(proj)
    lyr = dst.CreateLayer(layer, srs, ogr.wkbLineString)
    for name, typ in [("strahler", ogr.OFTInteger), ("length_m", ogr.OFTReal)]:
        lyr.CreateField(ogr.FieldDefn(name, typ))
    for coords, st, L, _ in segs:
        f = ogr.Feature(lyr.GetLayerDefn())
        f.SetField("strahler", int(st))
        f.SetField("length_m", float(L))
        g = ogr.Geometry(ogr.wkbLineString)
        for x, y in coords:
            g.AddPoint_2D(float(x), float(y))
        f.SetGeometry(g)
        lyr.CreateFeature(f)
    dst = None


def zonal_stats(lab, values, res=RES, valid=None):
    """按标签统计面积、均值、极值。返回 {id: {...}}"""
    out = {}
    m = lab > 0
    if valid is not None:
        m &= valid
    ids = np.unique(lab[m])
    for i in ids:
        sel = lab == i
        v = values[sel]
        out[int(i)] = dict(
            cells=int(sel.sum()),
            area_km2=float(sel.sum() * res * res / 1e6),
            mean=float(np.mean(v)), min=float(np.min(v)), max=float(np.max(v)),
            std=float(np.std(v)),
        )
    return out


# ------------------------------------------------------------------ 拼接建库
def build_mosaic_dem(res=RES, ll_bbox=(84.6, 43.05, 86.9, 44.95), inset=0.02,
                     out=None, verbose=True, bounds_xy=None):
    """把 data/dem 下的瓦片拼接重投影为 UTM 栅格；保证范围内无 nodata。"""
    tiles = [os.path.join(DATA, "dem", f) for f in sorted(os.listdir(os.path.join(DATA, "dem")))
             if f.endswith(".tif")]
    if not tiles:
        raise RuntimeError("没有 DEM 瓦片")
    out = out or os.path.join(WORK, f"dem_utm_{int(res)}.tif")
    if bounds_xy is not None:
        bounds = tuple(bounds_xy)
    else:
        lon0, lat0, lon1, lat1 = ll_bbox
        lon0 += inset; lat0 += inset; lon1 -= inset; lat1 -= inset
        xs, ys = [], []
        for lon in (lon0, lon1):
            for lat in (lat0, lat1):
                x, y = ll_to_xy(lon, lat)
                xs.append(x); ys.append(y)
        bounds = (min(xs), min(ys), max(xs), max(ys))
    if verbose:
        print(f"[dem] warp {len(tiles)} 块 -> {res:.0f} m, bounds={tuple(round(b) for b in bounds)}")
    gdal.Warp(out, tiles, dstSRS=f"EPSG:{EPSG}", xRes=res, yRes=res,
              outputBounds=bounds, resampleAlg="bilinear",
              dstNodata=NODATA, targetAlignedPixels=True, multithread=True,
              creationOptions=["TILED=YES", "COMPRESS=DEFLATE", "BIGTIFF=IF_SAFER"])
    a, gt, proj = read_raster(out)
    bad = int((a < -1000).sum())
    if verbose:
        print(f"[dem] 网格 {a.shape}  nodata 像元 = {bad} ({bad/a.size*100:.3f}%)")
    return out
