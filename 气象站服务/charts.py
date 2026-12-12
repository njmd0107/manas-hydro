#!/usr/bin/env python3
"""极简 SVG 图表：折线、柱状，供 Web 页面直接内嵌。"""
import math
from datetime import datetime


def _parse(ts):
    return datetime.strptime(ts, "%Y-%m-%d %H:%M")


def _fmt(dt, span_h):
    return dt.strftime("%H:%M") if span_h <= 36 else dt.strftime("%m-%d %H:%M")


def _nice_max(v):
    """取一个"好看"的坐标上限，适用于任意量级"""
    if v <= 0:
        return 1
    exp = math.floor(math.log10(v))
    base = 10 ** exp
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if v <= m * base:
            return m * base
    return 10 * base


def _thin(pts, n=70):
    """等间隔抽稀，保留首尾，避免线过密"""
    if len(pts) <= n:
        return pts
    step = (len(pts) - 1) / (n - 1)
    idx = sorted({int(round(i * step)) for i in range(n)})
    return [pts[i] for i in idx]


def svg_line(series, width=960, height=320, ylabel="", unit="", min_zero=True):
    """series = [(name, [(ts, value), ...], color), ...]"""
    if not series or not any(s[1] for s in series):
        return '<div class="empty">暂无数据</div>'
    pad_l, pad_r, pad_t, pad_b = 64, 20, 18, 42
    iw, ih = width - pad_l - pad_r, height - pad_t - pad_b

    series = [(nm, _thin(pts, 70), c) for nm, pts, c in series]
    allpts = [p for _, pts, _ in series for p in pts]
    tmin = min(_parse(t) for t, _ in allpts)
    tmax = max(_parse(t) for t, _ in allpts)
    span = max(60, (tmax - tmin).total_seconds() / 60)
    vmax = max(v for _, v in allpts)
    vmin = min(v for _, v in allpts)
    top = _nice_max(vmax * 1.10) if vmax > 0 else 1
    if min_zero:
        bot = min(0, vmin * 1.05)
    else:
        bot = vmin * 0.92 if vmin < 0 else max(0, vmin * 0.92)
    if top - bot < 1e-9:
        top = bot + 1

    def X(dt):
        return pad_l + iw * ((dt - tmin).total_seconds() / 60) / span

    def Y(v):
        return pad_t + ih * (1 - (v - bot) / max(1e-9, top - bot))

    multi = len([s for s in series if s[1]]) > 1
    out = [f'<svg viewBox="0 0 {width} {height}" class="chart" '
           f'preserveAspectRatio="xMidYMid meet" role="img">',
           '<defs>'
           '<linearGradient id="area" x1="0" y1="0" x2="0" y2="1">'
           '<stop offset="0%" stop-color="#38bdf8" stop-opacity=".28"/>'
           '<stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>'
           '</linearGradient>'
           '<filter id="softglow" x="-20%" y="-20%" width="140%" height="140%">'
           '<feGaussianBlur stdDeviation="1.1" result="b"/>'
           '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>'
           '</filter></defs>']

    # 网格与纵轴
    for i in range(5):
        v = bot + (top - bot) * i / 4
        y = Y(v)
        out.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{pad_l+iw}" y2="{y:.1f}" '
                   f'stroke="#1e3a5f" stroke-width="1" stroke-dasharray="2 5" opacity=".8"/>')
        span_v = top - bot
        lab = f"{v:.0f}" if span_v >= 10 else (f"{v:.1f}" if span_v >= 1 else f"{v:.2f}")
        out.append(f'<text x="{pad_l-10}" y="{y+4:.1f}" class="ax" text-anchor="end">{lab}</text>')
    # 横轴
    out.append(f'<line x1="{pad_l}" y1="{pad_t+ih}" x2="{pad_l+iw}" y2="{pad_t+ih}" '
               f'stroke="#2b4165" stroke-width="1"/>')
    steps = 6
    for i in range(steps + 1):
        dt = tmin + (tmax - tmin) * (i / steps)
        x = X(dt)
        out.append(f'<line x1="{x:.1f}" y1="{pad_t+ih}" x2="{x:.1f}" y2="{pad_t+ih+4}" '
                   f'stroke="#2b4165" stroke-width="1"/>')
        out.append(f'<text x="{x:.1f}" y="{height-14}" class="ax" text-anchor="middle">'
                   f'{_fmt(dt, span/60)}</text>')

    # 曲线
    for name, pts, color in series:
        if not pts:
            continue
        d = " ".join(("M" if i == 0 else "L") + f"{X(_parse(t)):.1f},{Y(v):.1f}"
                     for i, (t, v) in enumerate(pts))
        if not multi:
            area = d + f" L{X(_parse(pts[-1][0])):.1f},{pad_t+ih:.1f}" \
                       f" L{X(_parse(pts[0][0])):.1f},{pad_t+ih:.1f} Z"
            out.append(f'<path d="{area}" fill="url(#area)" stroke="none"/>')
        out.append(f'<path d="{d}" fill="none" stroke="{color}" '
                   f'stroke-width="{2.2 if not multi else 1.6}" '
                   f'filter="url(#softglow)" stroke-linejoin="round" stroke-linecap="round"/>')
        lx, ly = X(_parse(pts[-1][0])), Y(pts[-1][1])
        out.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="3.2" fill="{color}" '
                   f'stroke="#04080f" stroke-width="1.2"/>')
        if not multi:
            out.append(f'<text x="{lx-6:.1f}" y="{ly-9:.1f}" class="ax" text-anchor="end">'
                       f'{pts[-1][1]:.2f}{unit}</text>')

    # 多站图例
    if multi:
        lx = pad_l
        for name, pts, color in series:
            if not pts:
                continue
            out.append(f'<rect x="{lx}" y="6" width="9" height="9" rx="2" fill="{color}"/>')
            out.append(f'<text x="{lx+13}" y="14" class="ax">{name}</text>')
            lx += 28 + len(str(name)) * 9
    else:
        out.append(f'<text x="{pad_l}" y="14" class="ax">{ylabel} {unit}</text>')
    out.append("</svg>")
    return "".join(out)


def svg_bar(points, width=960, height=240, unit="mm"):
    """points = [(ts, value)]"""
    if not points:
        return '<div class="empty">暂无数据</div>'
    points = _thin(points, 55) if len(points) > 55 else points
    pad_l, pad_r, pad_t, pad_b = 60, 20, 18, 38
    iw, ih = width - pad_l - pad_r, height - pad_t - pad_b
    tmin, tmax = _parse(points[0][0]), _parse(points[-1][0])
    span = max(60, (tmax - tmin).total_seconds() / 60)
    top = _nice_max(max(v for _, v in points) * 1.15)

    def X(dt):
        return pad_l + iw * ((dt - tmin).total_seconds() / 60) / span

    def Y(v):
        return pad_t + ih * (1 - v / top)

    bw = max(2.0, iw / max(1, len(points)) * 0.7)
    out = [f'<svg viewBox="0 0 {width} {height}" class="chart" role="img">',
           '<defs><linearGradient id="barg" x1="0" y1="0" x2="0" y2="1">'
           '<stop offset="0%" stop-color="#67e8f9" stop-opacity="1"/>'
           '<stop offset="100%" stop-color="#0ea5e9" stop-opacity=".35"/>'
           '</linearGradient>'
           '<filter id="bglow" x="-40%" y="-40%" width="180%" height="180%">'
           '<feGaussianBlur stdDeviation="2" result="b"/>'
           '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>'
           '</filter></defs>']
    for i in range(5):
        v = top * i / 4
        y = Y(v)
        out.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{pad_l+iw}" y2="{y:.1f}" '
                   f'stroke="#1e3a5f" stroke-width="1" stroke-dasharray="3 4" opacity=".7"/>')
        out.append(f'<text x="{pad_l-8}" y="{y+4:.1f}" class="ax" text-anchor="end">'
                   f'{v:.0f}</text>')
    for t, v in points:
        if v <= 0:
            continue
        x = X(_parse(t)) - bw / 2
        out.append(f'<rect x="{x:.1f}" y="{Y(v):.1f}" width="{bw:.1f}" '
                   f'height="{pad_t+ih-Y(v):.1f}" fill="url(#barg)" rx="1.5" '
                   f'filter="url(#bglow)"/>')
    for i in range(6):
        dt = tmin + (tmax - tmin) * (i / 5)
        out.append(f'<text x="{X(dt):.1f}" y="{height-10}" class="ax" '
                   f'text-anchor="middle">{_fmt(dt, span/60)}</text>')
    out.append(f'<text x="{pad_l}" y="11" class="ax">时段雨量 {unit}</text>')
    out.append("</svg>")
    return "".join(out)


def svg_forecast(hist, fc, unit="m", label="水位", width=960, height=340):
    """实测过程线 + 预测过程线（虚线）+ 95% 置信带"""
    if not hist and not fc:
        return '<div class="empty">暂无可预报的数据</div>'
    hist = _thin(hist, 70) if len(hist) > 70 else hist
    pad_l, pad_r, pad_t, pad_b = 64, 20, 22, 42
    iw, ih = width - pad_l - pad_r, height - pad_t - pad_b

    pts = [(t, v) for t, v in hist] + [(t, v) for t, v, _, _ in fc]
    tmin = min(_parse(t) for t, _ in pts)
    tmax = max(_parse(t) for t, _ in pts)
    span = max(60, (tmax - tmin).total_seconds() / 60)
    lo = min([v for _, v in hist] + [l for _, _, l, _ in fc])
    hi = max([v for _, v in hist] + [h for _, _, _, h in fc])
    rng = max(0.2, hi - lo)
    bot = max(0.0, lo - rng * 0.18)
    top = hi + rng * 0.18

    def X(dt): return pad_l + iw * ((dt - tmin).total_seconds() / 60) / span
    def Y(v): return pad_t + ih * (1 - (v - bot) / max(1e-9, top - bot))

    out = [f'<svg viewBox="0 0 {width} {height}" class="chart" '
           f'preserveAspectRatio="xMidYMid meet" role="img">',
           '<defs><linearGradient id="fcband" x1="0" y1="0" x2="0" y2="1">'
           '<stop offset="0%" stop-color="#a78bfa" stop-opacity=".28"/>'
           '<stop offset="100%" stop-color="#a78bfa" stop-opacity=".10"/>'
           '</linearGradient></defs>']

    for i in range(5):
        v = bot + (top - bot) * i / 4
        y = Y(v)
        out.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{pad_l+iw}" y2="{y:.1f}" '
                   f'stroke="#1e3a5f" stroke-width="1" stroke-dasharray="2 5" opacity=".8"/>')
        out.append(f'<text x="{pad_l-10}" y="{y+4:.1f}" class="ax" text-anchor="end">'
                   f'{v:.2f}</text>')

    if fc:
        band = " ".join(f"{X(_parse(t)):.1f},{Y(h):.1f}" for t, _, _, h in fc)
        band += " " + " ".join(f"{X(_parse(t)):.1f},{Y(l):.1f}" for t, _, l, _ in reversed(fc))
        out.append(f'<polygon points="{band}" fill="url(#fcband)" stroke="none"/>')

        x0 = X(_parse(fc[0][0]))
        out.append(f'<line x1="{x0:.1f}" y1="{pad_t}" x2="{x0:.1f}" y2="{pad_t+ih}" '
                   f'stroke="#a78bfa" stroke-width="1" stroke-dasharray="4 4" opacity=".55"/>')
        out.append(f'<text x="{x0+6:.1f}" y="{pad_t+12}" class="ax" fill="#a78bfa">预报起点</text>')

    if hist:
        d = " ".join(("M" if i == 0 else "L") + f"{X(_parse(t)):.1f},{Y(v):.1f}"
                     for i, (t, v) in enumerate(hist))
        out.append(f'<path d="{d}" fill="none" stroke="#38bdf8" stroke-width="2.2" '
                   f'stroke-linejoin="round" stroke-linecap="round"/>')

    if fc:
        d = " ".join(("M" if i == 0 else "L") + f"{X(_parse(t)):.1f},{Y(v):.1f}"
                     for i, (t, v, _, _) in enumerate(fc))
        out.append(f'<path d="{d}" fill="none" stroke="#a78bfa" stroke-width="2.2" '
                   f'stroke-dasharray="7 5" stroke-linejoin="round"/>')
        pt, pv, _, _ = max(fc, key=lambda x: x[1])
        out.append(f'<circle cx="{X(_parse(pt)):.1f}" cy="{Y(pv):.1f}" r="4" fill="#a78bfa" '
                   f'stroke="#04080f" stroke-width="1.4"/>')
        out.append(f'<text x="{X(_parse(pt)):.1f}" y="{Y(pv)-10:.1f}" class="ax" '
                   f'text-anchor="middle" fill="#c4b5fd">峰值 {pv:.2f}{unit}</text>')

    out.append(f'<line x1="{pad_l}" y1="{pad_t+ih}" x2="{pad_l+iw}" y2="{pad_t+ih}" '
               f'stroke="#2b4165" stroke-width="1"/>')
    for i in range(7):
        dt = tmin + (tmax - tmin) * (i / 6)
        x = X(dt)
        out.append(f'<text x="{x:.1f}" y="{height-14}" class="ax" text-anchor="middle">'
                   f'{_fmt(dt, span/60)}</text>')

    out.append(f'<text x="{pad_l}" y="15" class="ax">{label} / {unit}　'
               f'<tspan fill="#38bdf8">—— 实测</tspan>　'
               f'<tspan fill="#a78bfa">┄┄ 预报</tspan></text>')
    out.append("</svg>")
    return "".join(out)
