#!/usr/bin/env python3
"""
玛纳斯河上游流域（红山嘴以上）水文分析主流程
用法：python3 run_pipeline.py [coarse|fine|vector|all]
"""
import os, sys, json, time
import numpy as np
from osgeo import gdal, ogr, osr
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro

gdal.UseExceptions()

COARSE_RES = 90.0
FINE_RES = 30.0
MARGIN_M = 3000.0
STREAM_MIN_KM2 = 1.0        # 河网最小起算面积
SUBSTREAM_MIN_KM2 = 60.0    # 子流域划分阈值

STATE = os.path.join(hydro.WORK, "state.json")


def load_state():
    return json.load(open(STATE)) if os.path.exists(STATE) else {}


def save_state(d):
    json.dump(d, open(STATE, "w"), indent=1, ensure_ascii=False)


# --------------------------------------------------------------- coarse
def stage_coarse(force=False):
    st = load_state()
    if "basin_bbox" in st and not force:
        print("[coarse] 已有结果:", st["basin_bbox"])
        return st
    t = time.time()
    p = hydro.build_mosaic_dem(COARSE_RES, (84.55, 42.70, 86.95, 44.95),
                               inset=0.03, out=os.path.join(hydro.WORK, "coarse90.tif"))
    dem, gt, proj = hydro.read_raster(p)
    dem = hydro.fill_nodata_nearest(dem, dem > -1000)
    print(f"[coarse] DEM {dem.shape}  {time.time()-t:.1f}s")

    W = hydro.fill_depressions(dem, verbose=False)
    _, down = hydro.d8_flow(W)
    acc, _ = hydro.flow_accumulation(down, W)
    acc2 = acc.reshape(dem.shape)

    # 出口：在测站 5 km 内找汇流量最大的主河道像元
    x, y = hydro.ll_to_xy(*hydro.OUTLET_LL)
    r, c = hydro.snap_to_channel(acc2, gt, x, y, radius_px=int(8000 / COARSE_RES), frac=0.3)
    oi = int(np.ravel_multi_index((r, c), dem.shape))
    lab = hydro.label_upstream(down, W.ravel(), [oi], [1])
    basin = (lab == 1).reshape(dem.shape)
    area = basin.sum() * COARSE_RES ** 2 / 1e6
    print(f"[coarse] 出口像元({r},{c}) 高程 {dem[r,c]:.0f} m  面积 {area:.1f} km²")

    rr, cc = np.nonzero(basin)
    x0 = gt[0] + cc.min() * gt[1]; x1 = gt[0] + (cc.max() + 1) * gt[1]
    y1 = gt[3] + rr.min() * gt[5]; y0 = gt[3] + (rr.max() + 1) * gt[5]
    bbox = [x0 - MARGIN_M, y0 - MARGIN_M, x1 + MARGIN_M, y1 + MARGIN_M]
    lon0, lat0 = hydro.xy_to_ll(bbox[0], bbox[1])
    lon1, lat1 = hydro.xy_to_ll(bbox[2], bbox[3])
    st.update(dict(basin_bbox=bbox, basin_bbox_ll=[lon0, lat0, lon1, lat1],
                   coarse_area_km2=float(area),
                   coarse_outlet_xy=[float(gt[0] + (c + .5) * gt[1]),
                                     float(gt[3] + (r + .5) * gt[5])]))
    save_state(st)
    print("[coarse] 流域经纬度范围", [round(v, 3) for v in st["basin_bbox_ll"]])
    return st


# --------------------------------------------------------------- fine
def stage_fine(force=False):
    st = load_state()
    if "fine_area_km2" in st and not force:
        print("[fine] 已有结果:", round(st["fine_area_km2"], 1), "km²")
        return st
    t = time.time()
    b = st["basin_bbox"]
    p = hydro.build_mosaic_dem(FINE_RES, out=os.path.join(hydro.WORK, "fine30.tif"),
                               bounds_xy=b)
    dem, gt, proj = hydro.read_raster(p)
    dem = hydro.fill_nodata_nearest(dem, dem > -1000)
    np.save(os.path.join(hydro.WORK, "dem30.npy"), dem)
    np.save(os.path.join(hydro.WORK, "gt.npy"), np.array(gt))
    print(f"[fine] DEM {dem.shape}  {time.time()-t:.1f}s")

    t = time.time()
    W = hydro.fill_depressions(dem, verbose=True)
    print(f"[fine] 填洼 {time.time()-t:.1f}s")
    np.save(os.path.join(hydro.WORK, "fill30.npy"), W)

    t = time.time()
    dirn, down = hydro.d8_flow(W)
    np.save(os.path.join(hydro.WORK, "dir30.npy"), dirn)
    np.save(os.path.join(hydro.WORK, "down30.npy"), down)
    acc, _ = hydro.flow_accumulation(down, W)
    np.save(os.path.join(hydro.WORK, "acc30.npy"), acc.reshape(dem.shape))
    print(f"[fine] 流向+累积 {time.time()-t:.1f}s")

    acc2 = acc.reshape(dem.shape)
    x, y = hydro.ll_to_xy(*hydro.OUTLET_LL)
    r, c = hydro.snap_to_channel(acc2, gt, x, y, radius_px=int(8000 / FINE_RES), frac=0.3)
    oi = int(np.ravel_multi_index((r, c), dem.shape))
    basin = (hydro.label_upstream(down, W.ravel(), [oi], [1]) == 1).reshape(dem.shape)
    area = basin.sum() * FINE_RES ** 2 / 1e6
    print(f"[fine] 出口像元({r},{c}) 高程 {dem[r,c]:.0f} m 汇流像元 {acc[oi]} 面积 {area:.1f} km²")
    st.update(dict(fine_outlet_rc=[int(r), int(c)], fine_outlet_idx=oi,
                   fine_area_km2=float(area),
                   fine_outlet_xy=[float(gt[0] + (c + .5) * gt[1]),
                                   float(gt[3] + (r + .5) * gt[5])]))
    save_state(st)
    return st


# --------------------------------------------------------------- vector
def main_stem(down, acc_f, gt, outlet_idx, shape):
    """从出口沿汇流量最大的上游支流回溯，得干流长度与河源位置。"""
    h, w = shape
    cur = int(outlet_idx); L = 0.0
    while True:
        r, c = divmod(cur, w)
        best, bj = -1, -1
        for dr, dc in hydro.D8:
            r2, c2 = r + dr, c + dc
            if 0 <= r2 < h and 0 <= c2 < w:
                j = r2 * w + c2
                if down[j] == cur and acc_f[j] > best:
                    best, bj = acc_f[j], j
        if bj < 0:
            break
        rr, cc = divmod(bj, w)
        L += float(np.hypot((cc - c) * gt[1], (rr - r) * abs(gt[5])))
        cur = bj
        if L > 2e6:
            break
    return L, divmod(cur, w)


def load_fine():
    Wk = hydro.WORK
    dem = np.load(os.path.join(Wk, "dem30.npy"))
    W = np.load(os.path.join(Wk, "fill30.npy"))
    down = np.load(os.path.join(Wk, "down30.npy"))
    acc2 = np.load(os.path.join(Wk, "acc30.npy"))
    gt = tuple(np.load(os.path.join(Wk, "gt.npy")))
    _, _, proj = hydro.read_raster(os.path.join(Wk, "fine30.tif"))
    return dem, W, down, acc2, gt, proj


def get_slope():
    p = os.path.join(hydro.WORK, "slope30.tif")
    if not os.path.exists(p):
        gdal.DEMProcessing(p, os.path.join(hydro.WORK, "fine30.tif"), "slope",
                           slopeFormat="degree", computeEdges=True)
    a, _, _ = hydro.read_raster(p)
    return a


def stage_vector(force=False):
    import pandas as pd
    st = load_state()
    if st.get("vector_done") and not force:
        print("[vector] 已完成")
        return st
    dem, W, down, acc2, gt, proj = load_fine()
    h, w = dem.shape; n = h * w
    res = gt[1]; cell_km2 = res * res / 1e6
    accf = acc2.ravel()
    oi = st["fine_outlet_idx"]
    print(f"[vector] 网格 {dem.shape}  出口 {oi}")

    basin_f = (hydro.label_upstream(down, W.ravel(), [oi], [1]) == 1)
    print(f"[vector] 流域 {basin_f.sum()} 像元 {basin_f.sum()*cell_km2:.1f} km²")
    slope = get_slope()

    thr = STREAM_MIN_KM2 * 1e6 / (res * res)
    stream_f = basin_f & (accf >= thr)
    stream_f[oi] = True
    st_order = hydro.strahler_order(down, W, stream_f)
    print(f"[vector] 河网 {stream_f.sum()} 像元  最大级 {st_order.max()}")

    major_f = basin_f & (accf >= SUBSTREAM_MIN_KM2 * 1e6 / (res * res))
    sel = np.nonzero(major_f & (down >= 0))[0]
    nxt = down[sel]; ok = major_f[nxt]
    upc = np.bincount(nxt[ok], minlength=n)
    junc_f = major_f & (upc >= 2) & (st_order >= 3)
    junc_f[oi] = False
    seeds = np.nonzero(junc_f)[0]
    seed_idx = np.append(seeds, oi)
    seed_ids = np.arange(1, len(seed_idx) + 1, dtype=np.int32)
    lab_f = hydro.label_upstream(down, W, seed_idx, seed_ids)
    lab_f = np.where(basin_f, lab_f, 0)
    lab2 = lab_f.reshape(h, w)
    np.save(os.path.join(hydro.WORK, "subbasin_lab.npy"), lab2)
    print(f"[vector] 控制节点 {len(seeds)} -> 子流域 {int(lab2.max())}")

    est = hydro.zonal_stats(lab2, dem, res=res)
    sst = hydro.zonal_stats(lab2, slope, res=res)
    rows = []
    for sid, s in est.items():
        cells = np.nonzero(lab_f == sid)[0]
        k = int(cells[np.argmax(accf[cells])])
        r0, c0 = divmod(k, w)
        lon, lat = hydro.xy_to_ll(gt[0] + (c0 + .5) * gt[1], gt[3] + (r0 + .5) * gt[5])
        rows.append(dict(sub_id=sid, area_km2=round(s["area_km2"], 2),
                         elev_mean=round(s["mean"], 1), elev_min=round(s["min"], 1),
                         elev_max=round(s["max"], 1), elev_std=round(s["std"], 1),
                         slope_mean=round(sst[sid]["mean"], 2),
                         slope_max=round(sst[sid]["max"], 2),
                         outlet_lon=round(lon, 5), outlet_lat=round(lat, 5)))
    df = pd.DataFrame(rows).sort_values("sub_id")
    os.makedirs(os.path.join(hydro.OUT, "tables"), exist_ok=True)
    df.to_csv(os.path.join(hydro.OUT, "tables", "subbasin_stats.csv"),
              index=False, encoding="utf-8-sig")
    print(df.to_string(index=False))

    _segs = hydro.trace_streams(down, stream_f, st_order, gt, (h, w))
    _len_km = sum(L for _, _, L, _ in _segs) / 1000
    print(f"[vector] 河段 {len(_segs)} 条  实际总长 {_len_km:.1f} km")

    Lmain, src = main_stem(down, accf, gt, oi, (h, w))
    orow, ocol = divmod(oi, w)
    olon, olat = hydro.xy_to_ll(gt[0] + (ocol + .5) * gt[1], gt[3] + (orow + .5) * gt[5])
    slon, slat = hydro.xy_to_ll(gt[0] + (src[1] + .5) * gt[1], gt[3] + (src[0] + .5) * gt[5])
    bstat = dict(area_km2=round(float(basin_f.sum() * cell_km2), 2),
                 n_cells=int(basin_f.sum()),
                 elev_mean=round(float(dem[basin_f.reshape(h,w)].mean()), 1),
                 elev_min=round(float(dem[basin_f.reshape(h,w)].min()), 1),
                 elev_max=round(float(dem[basin_f.reshape(h,w)].max()), 1),
                 elev_std=round(float(dem[basin_f.reshape(h,w)].std()), 1),
                 slope_mean=round(float(slope[basin_f.reshape(h,w)].mean()), 2),
                 slope_max=round(float(slope[basin_f.reshape(h,w)].max()), 2),
                 main_stem_km=round(Lmain / 1000, 2),
                 stream_cells=int(stream_f.sum()),
                 stream_len_km=round(_len_km, 2),
                 max_order=int(st_order.max()),
                 outlet_lon=round(olon, 5), outlet_lat=round(olat, 5),
                 source_lon=round(slon, 5), source_lat=round(slat, 5),
                 outlet_elev=round(float(dem[orow, ocol]), 1),
                 cell_km2=round(cell_km2, 5))
    json.dump(bstat, open(os.path.join(hydro.OUT, "tables", "basin_stats.json"), "w"),
              indent=1, ensure_ascii=False)
    print("[vector] 流域统计:", json.dumps(bstat, ensure_ascii=False))
    st.update(vector_done=True, basin_stats=bstat)
    save_state(st)
    return st


# --------------------------------------------------------------- layers
def stage_layers(force=False):
    import geopandas as gpd
    import pandas as pd
    from shapely.geometry import LineString, Point
    st = load_state()
    if st.get("layers_done") and not force:
        print("[layers] 已完成")
        return st
    dem, W, down, acc2, gt, proj = load_fine()
    lab2 = np.load(os.path.join(hydro.WORK, "subbasin_lab.npy"))
    h, w = dem.shape
    oi = st["fine_outlet_idx"]
    accf = acc2.ravel()
    basin_f = (hydro.label_upstream(down, W.ravel(), [oi], [1]) == 1)
    basin2 = basin_f.reshape(h, w)
    bstat = st["basin_stats"]
    res = gt[1]

    vdir = os.path.join(hydro.OUT, "vector")
    os.makedirs(os.path.join(vdir, "shp"), exist_ok=True)
    gpkg = os.path.join(vdir, "manas_hydro.gpkg")
    crs = f"EPSG:{hydro.EPSG}"

    # 流域面
    tmp = os.path.join(hydro.WORK, "basin_poly.gpkg")
    hydro.polygonize(basin2.astype(np.int32), gt, proj, tmp, layer="b")
    g = gpd.read_file(tmp)
    geom = g.geometry.union_all()
    basin_gdf = gpd.GeoDataFrame([dict(
        name="玛纳斯河上游流域(K断面以上)", area_km2=bstat["area_km2"],
        perim_km=round(geom.length / 1000, 2), elev_mean=bstat["elev_mean"],
        elev_min=bstat["elev_min"], elev_max=bstat["elev_max"],
        slope_mean=bstat["slope_mean"], main_stem_km=bstat["main_stem_km"],
        max_order=bstat["max_order"], outlet_lon=bstat["outlet_lon"],
        outlet_lat=bstat["outlet_lat"], geometry=geom)], crs=crs)
    print("[layers] 流域面 面积", round(geom.area / 1e6, 2), "km² 周长", round(geom.length / 1000, 2), "km")

    # 子流域面
    tmp2 = os.path.join(hydro.WORK, "sub_poly.gpkg")
    hydro.polygonize(lab2, gt, proj, tmp2, layer="s")
    gs = gpd.read_file(tmp2)
    gs = gs.dissolve(by="value").reset_index().rename(columns={"value": "sub_id"})
    df = pd.read_csv(os.path.join(hydro.OUT, "tables", "subbasin_stats.csv"))
    sub_gdf = gs.merge(df, on="sub_id", how="left")
    sub_gdf["perim_km"] = (sub_gdf.geometry.length / 1000).round(2)
    sub_gdf["name"] = "S" + sub_gdf["sub_id"].astype(str)

    # 河网
    thr = STREAM_MIN_KM2 * 1e6 / (res * res)
    stream_f = basin_f & (accf >= thr); stream_f[oi] = True
    st_order = hydro.strahler_order(down, W, stream_f)
    segs = hydro.trace_streams(down, stream_f, st_order, gt, (h, w))
    riv = gpd.GeoDataFrame([dict(strahler=int(s), length_m=round(L, 1),
                                 geometry=LineString(coords)) for coords, s, L, _ in segs], crs=crs)
    riv["length_km"] = (riv["length_m"] / 1000).round(3)
    print("[layers] 河段", len(riv), " 总长", round(riv["length_km"].sum(), 1), "km")

    pts = [dict(name="K断面(上游控制断面)", kind="outlet", lon=bstat["outlet_lon"],
                lat=bstat["outlet_lat"], elev=bstat["outlet_elev"],
                geometry=Point(st["fine_outlet_xy"]))]
    for _, r in sub_gdf.iterrows():
        x, y = hydro.ll_to_xy(r["outlet_lon"], r["outlet_lat"])
        pts.append(dict(name=r["name"], kind="pourpoint", lon=r["outlet_lon"],
                        lat=r["outlet_lat"], elev=np.nan, geometry=Point(x, y)))
    pt_gdf = gpd.GeoDataFrame(pts, crs=crs)

    for name, gdf in [("basin", basin_gdf), ("subbasins", sub_gdf),
                      ("streams", riv), ("points", pt_gdf)]:
        gdf.to_file(gpkg, layer=name, driver="GPKG")
        gdf.to_file(os.path.join(vdir, "shp", name + ".shp"), encoding="utf-8")
    print(f"[layers] 已写出 {gpkg}")
    st["layers_done"] = True
    save_state(st)
    return st


# --------------------------------------------------------------- export
def stage_export(force=False):
    """输出栅格成果：DEM、汇流累积、坡度、晕渲、等高线。"""
    st = load_state()
    dem, W, down, acc2, gt, proj = load_fine()
    rdir = os.path.join(hydro.OUT, "raster")
    os.makedirs(rdir, exist_ok=True)
    sq = f"EPSG:{hydro.EPSG}"
    outs = {}
    outs["dem30"] = os.path.join(rdir, "dem_30m.tif")
    hydro.write_raster(outs["dem30"], dem, gt, proj, nodata=-9999)
    outs["acc30"] = os.path.join(rdir, "flowacc_30m.tif")
    hydro.write_raster(outs["acc30"], acc2.astype(np.int32), gt, proj, gdt=gdal.GDT_Int32)
    slope = get_slope()
    outs["slope30"] = os.path.join(rdir, "slope_30m.tif")
    hydro.write_raster(outs["slope30"], slope, gt, proj)

    hs = os.path.join(rdir, "hillshade_30m.tif")
    if not os.path.exists(hs):
        gdal.DEMProcessing(hs, os.path.join(hydro.WORK, "fine30.tif"), "hillshade",
                           azimuth=315, altitude=45, zFactor=1.0, computeEdges=True)
    outs["hillshade"] = hs

    # 等高线 40 m
    cpath = os.path.join(hydro.OUT, "vector", "contours.gpkg")
    if not os.path.exists(cpath) or force:
        drv = ogr.GetDriverByName("GPKG")
        if os.path.exists(cpath):
            drv.DeleteDataSource(cpath)
        ds = drv.CreateDataSource(cpath)
        srs = osr.SpatialReference(); srs.ImportFromEPSG(hydro.EPSG)
        lyr = ds.CreateLayer("contours", srs, ogr.wkbLineString)
        lyr.CreateField(ogr.FieldDefn("elev", ogr.OFTReal))
        src = gdal.Open(os.path.join(hydro.WORK, "fine30.tif"))
        gdal.ContourGenerate(src.GetRasterBand(1), 40.0, 0.0, [], 0, 0, lyr, -1, 0)
        ds = None; src = None
        print("[export] 等高线(40m) ->", cpath)
    print("[export] 栅格成果:", {k: os.path.basename(v) for k, v in outs.items()})
    return outs


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    force = "--force" in sys.argv
    if cmd in ("coarse", "all"):
        stage_coarse(force)
    if cmd in ("fine", "all"):
        stage_fine(force)
    if cmd in ("vector", "all"):
        stage_vector(force)
    if cmd in ("layers", "all"):
        stage_layers(force)
    if cmd in ("export", "all"):
        stage_export(force)
