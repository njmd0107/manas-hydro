"""洪水预报模型：自回归（AR2）+ 降雨修正，纯标准库实现。

模型形式：
    H(t) = c + a1·H(t-1) + a2·H(t-2) + b·R(t-1)
其中 H 为水位（m），R 为前一时段的面雨量（mm/5min）。
参数用最小二乘在线拟合，预测时对未观测降雨按"当前雨强持续 1 小时后转无雨"处理。

输出：未来 1~6 小时逐 5 分钟的水位预测序列、95% 置信带、涨落趋势与峰值预估。
"""
import math
from datetime import datetime, timedelta


def _solve(mat, vec):
    """高斯消元解线性方程组（纯 Python，规模很小）"""
    n = len(vec)
    a = [row[:] + [vec[i]] for i, row in enumerate(mat)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[piv][col]) < 1e-12:
            return None
        a[col], a[piv] = a[piv], a[col]
        p = a[col][col]
        for j in range(col, n + 1):
            a[col][j] /= p
        for r in range(n):
            if r == col:
                continue
            f = a[r][col]
            if f:
                for j in range(col, n + 1):
                    a[r][j] -= f * a[col][j]
    return [a[i][n] for i in range(n)]


def _val(x):
    """兼容 (ts, value) 与纯数值两种输入"""
    return x[1] if isinstance(x, (tuple, list)) else x


def fit(hist_h, hist_r):
    """最小二乘拟合 AR2 + 降雨项。

    hist_h：按时间升序的水位序列 [(ts, value), ...]
    hist_r：与 hist_h 等长的面雨量序列（同时间戳，无雨填 0）
    返回 dict(params, r2, rmse, n)
    """
    if len(hist_h) < 30:
        return None
    ys, xs = [], []
    for i in range(2, len(hist_h)):
        y = hist_h[i][1]
        rv = _val(hist_r[i - 1]) if i < len(hist_r) else 0.0
        x = [1.0, hist_h[i - 1][1], hist_h[i - 2][1], rv]
        ys.append(y)
        xs.append(x)

    # 若降雨项全为 0（长期无雨），退化为纯 AR2，避免矩阵奇异
    rvals = [x[3] for x in xs]
    use_rain = (max(rvals) - min(rvals)) > 1e-9
    if not use_rain:
        xs = [x[:3] for x in xs]
    k = len(xs[0])
    ata = [[sum(x[i] * x[j] for x in xs) for j in range(k)] for i in range(k)]
    atb = [sum(x[i] * y for x, y in zip(xs, ys)) for i in range(k)]
    for i in range(k):                       # 轻微岭正则，防止共线导致奇异
        ata[i][i] += 1e-8
    coef = _solve(ata, atb)
    if coef is None:
        return None
    if not use_rain:
        coef = coef + [0.0]

    pred = [sum(c * v for c, v in zip(coef, x)) for x in xs]
    mean_y = sum(ys) / len(ys)
    ss_res = sum((y - p) ** 2 for y, p in zip(ys, pred))
    ss_tot = sum((y - mean_y) ** 2 for y in ys)
    r2 = 1 - ss_res / ss_tot if ss_tot > 1e-12 else 0.0
    rmse = math.sqrt(ss_res / len(ys))
    return {"params": coef, "r2": r2, "rmse": rmse, "n": len(ys)}


def predict(model, last_h, last_r, steps=72, rain_persist_steps=12):
    """向前预测。

    last_h：最近的 [(ts, value)]，至少 2 条，按时间升序
    last_r：最近雨量序列（与 last_h 对齐），无雨为 0
    steps：预测步数（5 min/步），默认 72 步 = 6 小时
    rain_persist_steps：未来降雨按当前雨强持续的步数（默认 12 步 = 1 小时）
    """
    if not model or len(last_h) < 2:
        return None
    c, a1, a2, b = model["params"]
    ts0 = datetime.strptime(last_h[-1][0], "%Y-%m-%d %H:%M")
    cur = _val(last_r[-1]) if last_r else 0.0

    h1, h2 = last_h[-1][1], last_h[-2][1]
    out = []
    sigma = model["rmse"]
    for i in range(1, steps + 1):
        r_in = cur if i <= rain_persist_steps else 0.0
        h = c + a1 * h1 + a2 * h2 + b * r_in
        h = max(0.0, min(20.0, h))          # 物理边界，防止发散
        t = (ts0 + timedelta(minutes=5 * i)).strftime("%Y-%m-%d %H:%M")
        band = 1.96 * sigma * math.sqrt(min(i, 24) / 24.0 + 0.15)   # 误差随时间放大
        out.append((t, round(h, 3), round(max(0.0, h - band), 3), round(h + band, 3)))
        h2, h1 = h1, h
    return out


def summary(hist_h, fc):
    """给出涨落趋势、峰值与到达时间"""
    if not fc:
        return {}
    h0 = hist_h[-1][1]
    peak_t, peak_v, _, _ = max(fc, key=lambda x: x[1])
    end_v = fc[-1][1]
    delta = end_v - h0
    trend = "上涨" if delta > 0.02 else ("回落" if delta < -0.02 else "平稳")
    rate = (fc[0][1] - h0) * 12          # 每小时变化量（12 个 5 分钟）
    return {"h0": h0, "peak": peak_v, "peak_ts": peak_t, "end": end_v,
            "trend": trend, "rate": rate, "delta": delta}
