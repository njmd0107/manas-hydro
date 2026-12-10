#!/usr/bin/env python3
"""生成报告插图（黑白版）：系统总体架构、采集通信链路、数据库 E-R 图。

输出每张图同时提供 PNG（300 dpi）与 SVG（矢量可编辑）。
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

# 黑白风格：字体保持文字可编辑（SVG 里是文本而非路径）
plt.rcParams["font.sans-serif"] = ["PingFang SC", "Arial Unicode MS", "SimHei",
                                   "STHeiti", "Heiti SC"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["svg.fonttype"] = "none"

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "报告书", "图")
os.makedirs(OUT, exist_ok=True)

BLACK = "#000000"
GRAY1 = "#f2f2f2"   # 浅灰填充
GRAY2 = "#dcdcdc"   # 稍深灰填充
GRAY3 = "#8c8c8c"   # 灰线


def save(fig, name):
    fig.savefig(os.path.join(OUT, name + ".png"), dpi=300,
                facecolor="white", bbox_inches="tight", pad_inches=0.06)
    fig.savefig(os.path.join(OUT, name + ".svg"), facecolor="white",
                bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)
    print("[图]", name, "(png + svg)")


def box(ax, x, y, w, h, text, fc="white", ec=BLACK, fs=10, bold=False, lw=0.9,
        ls="-", ha="center"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="square,pad=0",
                                fc=fc, ec=ec, lw=lw, ls=ls, zorder=3))
    if text:
        ax.text(x + w / 2, y + h / 2, text, ha=ha, va="center", fontsize=fs,
                fontweight="bold" if bold else "normal", color=BLACK, zorder=4)


def arrow(ax, x1, y1, x2, y2, color=BLACK, lw=0.9, style="-|>", ls="-"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style,
                                 mutation_scale=11, color=color, lw=lw, ls=ls, zorder=2))


# ============================================================ 图 4-1 系统总体架构
fig, ax = plt.subplots(figsize=(10, 6.6))
ax.set_xlim(0, 10); ax.set_ylim(-0.25, 6.6); ax.axis("off")

layers = [
    ("应用层（Web 展示）", ["态势总览", "站点详情", "数据分析", "预警管理", "数据导出"], 4.95, 5.95),
    ("数据层（SQLite 数据库）", ["测站表", "设备表", "传感器表", "观测表", "水质指标表", "告警表"], 3.30, 4.30),
    ("传输层", ["4G / NB-IoT", "MQTT Broker", "北斗短报文", "RS485 总线"], 1.65, 2.65),
    ("感知层（传感器）", ["雷达水位计", "翻斗雨量计", "ADCP 流速仪", "温湿 / 风速", "水质分析仪"], 0.00, 1.00),
]

for title, items, y0, y1 in layers:
    h = y1 - y0
    ax.add_patch(FancyBboxPatch((0.15, y0), 9.7, h, boxstyle="square,pad=0",
                                fc="white", ec=BLACK, lw=1.0, zorder=1))
    ax.text(0.32, y0 + h - 0.16, title, fontsize=10.5, fontweight="bold",
            va="center", color=BLACK, zorder=5)
    n = len(items)
    w = 9.2 / n
    for i, it in enumerate(items):
        x = 0.40 + i * w
        box(ax, x, y0 + 0.12, w - 0.14, h - 0.52, it, fc=GRAY1, fs=9)

for y in (1.00, 2.65, 4.30):
    arrow(ax, 5.0, y + 0.03, 5.0, y + 0.52, style="<|-|>", lw=1.1)
ax.text(5.15, 1.22, "采集上传", fontsize=8.5, color=BLACK)
ax.text(5.15, 2.87, "数据入库", fontsize=8.5, color=BLACK)
ax.text(5.15, 4.52, "查询展示", fontsize=8.5, color=BLACK)

fig.tight_layout(pad=0.3)
save(fig, "图4-1_系统总体架构")


# ============================================================ 图 5-1 采集通信链路
fig, ax = plt.subplots(figsize=(10, 5.6))
ax.set_xlim(0, 10); ax.set_ylim(0, 5.6); ax.axis("off")

rows = [
    ("路径 A：有公网站点（4G / MQTT）",
     ["传感器", "RS485 总线", "RTU（Modbus 主机）", "4G 模块", "MQTT Broker", "中心服务器"], 3.35),
    ("路径 B：无公网站点（北斗短报文）",
     ["传感器", "RS485 总线", "RTU（Modbus 主机）", "北斗终端", "北斗卫星", "中心指挥机"], 1.15),
]

for title, nodes, y in rows:
    ax.text(0.15, y + 0.62, title, fontsize=10.5, fontweight="bold", color=BLACK)
    n = len(nodes)
    w = 9.7 / n
    for i, nd in enumerate(nodes):
        x = 0.15 + i * w
        box(ax, x, y, w - 0.16, 0.46, nd, fc="white", fs=8.6)
        if i:
            arrow(ax, x, y + 0.23, x - 0.16, y + 0.23, lw=1.0)

ax.text(0.15, 4.75, "说明：传感器经 RS485 接入 RTU，RTU 按 Modbus RTU 轮询采集；"
        "有信号站经 4G 以 MQTT 上送，无信号站经北斗短报文上送，两条链路互备。",
        fontsize=9, color=BLACK)
ax.text(0.15, 4.45, "断点续传：网络中断时数据在 RTU 本地缓存，恢复后按（站码 + 时间戳 + 要素）去重补传。",
        fontsize=9, color=BLACK)

fig.tight_layout(pad=0.3)
save(fig, "图5-1_采集通信链路")


# ============================================================ 图 6-1 数据库 E-R 图
fig, ax = plt.subplots(figsize=(10.6, 6.6))
XL, YL = 11.3, 7.0
ax.set_xlim(0, XL); ax.set_ylim(-0.95, YL); ax.axis("off")

BW = 2.30


def entity(cx, cy, title, attrs):
    h = 0.44 + 0.28 * len(attrs)
    x0, y0 = cx - BW / 2, cy - h / 2
    ax.add_patch(FancyBboxPatch((x0, y0), BW, h, boxstyle="square,pad=0",
                                fc="white", ec=BLACK, lw=1.0, zorder=3))
    ax.plot([x0, x0 + BW], [y0 + h - 0.32, y0 + h - 0.32], color=BLACK, lw=0.8, zorder=4)
    ax.text(cx, y0 + h - 0.16, title, ha="center", va="center", fontsize=9.2,
            fontweight="bold", color=BLACK, zorder=5)
    for i, a in enumerate(attrs):
        ax.text(cx, y0 + h - 0.48 - 0.28 * i, a, ha="center", va="center",
                fontsize=7.9, color=BLACK, zorder=5)
    return (x0, y0, BW, h)


RECTS = {}


def center(r):
    return r[0] + r[2] / 2, r[1] + r[3] / 2


def border_point(r, toward):
    x0, y0, w, h = r
    cx, cy = center(r)
    dx, dy = toward[0] - cx, toward[1] - cy
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return cx, cy
    tx = (w / 2) / abs(dx) if abs(dx) > 1e-9 else 1e9
    ty = (h / 2) / abs(dy) if abs(dy) > 1e-9 else 1e9
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t


def inside_any(x, y, pad=0.10):
    for k, r in RECTS.items():
        if (r[0] - pad) < x < (r[0] + r[2] + pad) and (r[1] - pad) < y < (r[1] + r[3] + pad):
            return k
    return None


def free_spot(cands):
    """在候选位置中挑一个不落在任何实体框内的"""
    for (x, y) in cands:
        if not inside_any(x, y) and 0.15 < x < XL - 0.15 and 0.15 < y < YL - 0.15:
            return x, y
    return cands[0]


def rel(a, b, label="", card=True, lw=1.0):
    r1, r2 = RECTS[a], RECTS[b]
    c1, c2 = center(r1), center(r2)
    p1 = border_point(r1, c2)
    p2 = border_point(r2, c1)
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=10,
                                 color=GRAY3, lw=lw, zorder=2))
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    L = (dx * dx + dy * dy) ** 0.5
    ux, uy = (dx / L, dy / L) if L > 1e-9 else (0, 1)
    nx, ny = -uy, ux
    if card:
        if L > 1.35:
            # 长连线：沿连线 22% / 78% 处
            posn = [(p1[0] + dx * 0.22 + nx * 0.14, p1[1] + dy * 0.22 + ny * 0.14, "1"),
                    (p1[0] + dx * 0.78 + nx * 0.14, p1[1] + dy * 0.78 + ny * 0.14, "N")]
        elif L > 0.9:
            # 中等长度：两端各自向一侧平移，错开
            posn = [(p1[0] + nx * 0.30, p1[1] + ny * 0.30, "1"),
                    (p2[0] + nx * 0.30, p2[1] + ny * 0.30, "N")]
        elif L > 0.42:
            # 很短的连线：框间空隙里只写一个 “1 : N”
            posn = [((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2, "1 : N")]
        else:
            posn = []
        for x, y, txt in posn:
            ax.text(x, y, txt, fontsize=8.0, color=BLACK, ha="center", va="center",
                    zorder=6, bbox=dict(boxstyle="round,pad=0.10", fc="white", ec="none"))
    if label:
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        cands = [(mx, my + 0.30), (mx, my - 0.30), (mx + 0.55, my),
                 (mx - 0.55, my), (mx, my)]
        x, y = free_spot(cands)
        ax.text(x, y, label, fontsize=8.0, color=BLACK, ha="center", va="center",
                zorder=6, bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none"))


def rel_elbow(a, b, via_y, lw=1.0, label=""):
    r1, r2 = RECTS[a], RECTS[b]
    x1, x2 = center(r1)[0], center(r2)[0]
    y1, y2 = r1[1], r2[1]
    pts = [(x1, y1), (x1, via_y), (x2, via_y), (x2, y2)]
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=GRAY3, lw=lw, zorder=2)
    ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="-|>", mutation_scale=10,
                                 color=GRAY3, lw=lw, zorder=2))
    ax.text(x1, y1 - 0.16, "1", fontsize=8.2, color=BLACK, ha="center", va="center",
            zorder=6, bbox=dict(boxstyle="round,pad=0.10", fc="white", ec="none"))
    ax.text(x2, y2 - 0.16, "N", fontsize=8.2, color=BLACK, ha="center", va="center",
            zorder=6, bbox=dict(boxstyle="round,pad=0.10", fc="white", ec="none"))
    if label:
        x, y = free_spot([((x1 + x2) / 2, via_y + 0.22), ((x1 + x2) / 2, via_y - 0.22)])
        ax.text(x, y, label, fontsize=8.0, color=BLACK, ha="center", va="center",
                zorder=6, bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none"))


# ---------------- 实体（x 方向 4 列、y 方向 3 排，互不重叠）
RECTS["station"] = entity(1.50, 3.35, "测站 station",
                          ["站码 PK", "站名", "类型", "经纬度", "高程", "通信方式"])
RECTS["threshold"] = entity(9.90, 1.10, "阈值 threshold",
                            ["要素 PK", "蓝色", "黄色", "橙色", "红色"])
RECTS["device"] = entity(4.30, 5.70, "设备 device",
                         ["设备编号 PK", "所属站码 FK", "型号", "安装日期", "状态"])
RECTS["sensor"] = entity(4.30, 1.45, "传感器 sensor",
                         ["传感器编号 PK", "设备编号 FK", "要素类型", "量程", "精度", "率定系数"])
RECTS["obs"] = entity(7.10, 5.70, "原始观测 obs",
                      ["编号 PK", "站码 FK", "时间", "要素", "数值", "质量标志"])
RECTS["wq"] = entity(7.10, 1.45, "水质指标 wq",
                     ["编号 PK", "站码 FK", "时间", "pH", "溶解氧", "氨氮"])
RECTS["alarm"] = entity(9.90, 3.35, "告警 alarm",
                        ["编号 PK", "站码 FK", "要素", "级别", "阈值", "时间"])

# ---------------- 关系
rel("station", "device")
rel("device", "sensor")
rel("device", "obs")
rel_elbow("station", "wq", 0.18)
rel("obs", "alarm", "超限产生", card=False)
rel("threshold", "alarm", "判定依据", card=False)

# 图注（放在所有实体框下方，独立成行）
ax.plot([0.6, XL - 0.6], [-0.42, -0.42], color=BLACK, lw=0.6, ls="-")
ax.text(0.6, -0.62, "PK：主键　　FK：外键　　1 : N：一对多", fontsize=8.6,
        color=BLACK, ha="left", va="center")

fig.tight_layout(pad=0.25)
save(fig, "图6-1_数据库ER图")

print("完成 →", OUT)
