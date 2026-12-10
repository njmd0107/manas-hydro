#!/usr/bin/env python3
"""补充报告插图（黑白版）：技术路线图、通信网络拓扑、典型站安装示意图。

输出 PNG（300 dpi）与 SVG（矢量可编辑）。
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import (FancyBboxPatch, FancyArrowPatch, Rectangle,
                                Circle, Polygon, Ellipse)

plt.rcParams["font.sans-serif"] = ["PingFang SC", "Arial Unicode MS", "SimHei",
                                   "STHeiti", "Heiti SC"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["svg.fonttype"] = "none"

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "报告书", "图")
os.makedirs(OUT, exist_ok=True)

BLACK = "#000000"
GRAY1 = "#f2f2f2"
GRAY2 = "#d9d9d9"
GRAY3 = "#a6a6a6"


def save(fig, name):
    fig.savefig(os.path.join(OUT, name + ".png"), dpi=300,
                facecolor="white", bbox_inches="tight", pad_inches=0.06)
    fig.savefig(os.path.join(OUT, name + ".svg"), facecolor="white",
                bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)
    print("[图]", name, "(png + svg)")


def bx(ax, x, y, w, h, t, fc="white", ec=BLACK, fs=10, bold=False, lw=0.9):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="square,pad=0", fc=fc, ec=ec, lw=lw))
    if t:
        ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=fs,
                fontweight="bold" if bold else "normal", color=BLACK)


def ar(ax, x1, y1, x2, y2, c=BLACK, lw=0.9, style="-|>"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style,
                                 mutation_scale=11, color=c, lw=lw))


# ============================================================ 图 1-1 技术路线
fig, ax = plt.subplots(figsize=(5.6, 9.2))
ax.set_xlim(0, 5.6); ax.set_ylim(0, 9.2); ax.axis("off")

steps = [
    ("数据准备", "Copernicus GLO-30 DEM（30 m）", 8.15, 8.85),
    ("流域分析", "填洼 → 流向 → 汇流累积 → 河道提取 → 子流域划分", 6.85, 7.55),
    ("站网规划", "按规范布设 26 处测站，确定类型 / 位置 / 仪器", 5.55, 6.25),
    ("采集与传输", "Modbus RTU 采集，4G/MQTT 与北斗双链路", 4.25, 4.95),
    ("数据存储", "SQLite 建表，增删改查 + 三级质控", 2.95, 3.65),
    ("Web 展示", "一张图 / 过程线 / 多站对比 / 预警 / 导出", 1.65, 2.35),
]
for t, d, y0, y1 in steps:
    ax.add_patch(FancyBboxPatch((0.45, y0), 4.7, y1 - y0, boxstyle="square,pad=0",
                                fc="white", ec=BLACK, lw=0.9))
    ax.text(2.8, y0 + (y1 - y0) * 0.66, t, ha="center", fontsize=10.5,
            fontweight="bold", color=BLACK)
    ax.text(2.8, y0 + (y1 - y0) * 0.28, d, ha="center", fontsize=8.2, color=BLACK)
for i in range(len(steps) - 1):
    y_top = steps[i][2]
    ar(ax, 2.8, y_top, 2.8, steps[i + 1][3], lw=1.0)
fig.tight_layout(pad=0.3)
save(fig, "图1-1_技术路线")


# ============================================================ 图 5-2 通信网络拓扑
fig, ax = plt.subplots(figsize=(10, 4.8))
ax.set_xlim(0, 10); ax.set_ylim(0, 4.8); ax.axis("off")

st = [("雨量站 ×9", 3.85), ("流量站 ×11", 3.10), ("水位站 ×2", 2.35),
      ("水质站 ×1", 1.60), ("气象站 ×3", 0.85)]
for name, y in st:
    bx(ax, 0.20, y, 2.2, 0.50, name, fc="white", fs=9.2)

bx(ax, 7.55, 2.05, 2.25, 0.90, "中心站\n数据库 + Web", fc=GRAY2, fs=9.6, bold=True)
bx(ax, 3.85, 3.05, 1.95, 0.50, "4G / NB-IoT 基站", fc=GRAY1, fs=9.0)
bx(ax, 3.85, 1.25, 1.95, 0.50, "北斗三号卫星", fc=GRAY1, fs=9.0)

for name, y in st:
    ar(ax, 2.45, y + 0.25, 3.85, 3.30, lw=0.7)
ar(ax, 2.45, 1.05, 3.85, 1.50, lw=0.7)
ar(ax, 2.45, 2.60, 3.85, 1.50, lw=0.7)
ar(ax, 5.80, 3.30, 7.55, 2.60, lw=0.9)
ar(ax, 5.80, 1.50, 7.55, 2.35, lw=0.9, style="-|>")

ax.text(5.0, 4.45, "有公网站点经 4G 上送，无公网站点经北斗上送，两路汇聚至中心站",
        fontsize=8.8, color=BLACK, ha="center")
fig.tight_layout(pad=0.3)
save(fig, "图5-2_通信网络拓扑")


# ============================================================ 图 3-3 雨量站安装示意
fig, ax = plt.subplots(figsize=(8.2, 5.0))
ax.set_xlim(0, 8.2); ax.set_ylim(0, 5.0); ax.axis("off")

# 地面
ax.add_patch(Rectangle((0.2, 0.35), 7.8, 0.42, fc=GRAY2, ec="none", hatch="///"))
ax.plot([0.2, 8.0], [0.77, 0.77], color=BLACK, lw=1.1)

# 主杆
ax.add_patch(Rectangle((3.30, 0.77), 0.12, 3.10, fc=GRAY1, ec=BLACK, lw=0.9))
# 避雷针
ax.plot([3.36, 3.36], [3.87, 4.30], color=BLACK, lw=1.3)
ax.plot([3.24, 3.36, 3.48], [4.28, 4.42, 4.28], color=BLACK, lw=0.9)

# 翻斗式雨量计
ax.add_patch(Polygon([[2.35, 3.05], [3.02, 3.05], [2.92, 2.62], [2.45, 2.62]],
                     closed=True, fc="white", ec=BLACK, lw=0.9))
ax.add_patch(Rectangle((2.45, 3.05), 0.47, 0.22, fc="white", ec=BLACK, lw=0.9))
ax.text(2.68, 2.82, "雨量计", ha="center", va="center", fontsize=7.6, color=BLACK)

# 太阳能板（斜置）
ax.add_patch(Polygon([[3.62, 3.12], [4.85, 3.52], [4.85, 3.20], [3.62, 2.80]],
                     closed=True, fc=GRAY1, ec=BLACK, lw=0.9))
ax.text(4.28, 3.16, "太阳能板", ha="center", va="center", fontsize=7.4, color=BLACK)

# RTU / 电池箱
ax.add_patch(Rectangle((3.05, 1.05), 0.65, 0.52, fc="white", ec=BLACK, lw=0.9))
ax.text(3.37, 1.31, "RTU", ha="center", va="center", fontsize=7.6, color=BLACK)
ax.add_patch(Rectangle((3.88, 0.95), 0.62, 0.44, fc=GRAY1, ec=BLACK, lw=0.9))
ax.text(4.19, 1.17, "蓄电池", ha="center", va="center", fontsize=7.2, color=BLACK)

# 北斗天线
ax.plot([4.35, 4.35], [3.35, 3.90], color=BLACK, lw=0.8, ls="--")
ax.add_patch(Ellipse((4.35, 3.98), 0.32, 0.14, fc="white", ec=BLACK, lw=0.9))
ax.annotate("北斗天线", (4.35, 3.98), (5.25, 4.15), fontsize=7.6, color=BLACK,
            arrowprops=dict(arrowstyle="-", color=BLACK, lw=0.6))
ax.annotate("避雷针", (3.36, 4.36), (2.55, 4.35), fontsize=7.6, color=BLACK,
            arrowprops=dict(arrowstyle="-", color=BLACK, lw=0.6))
ax.annotate("混凝土基础", (3.37, 0.70), (2.15, 0.55), fontsize=7.4, color=BLACK,
            arrowprops=dict(arrowstyle="-", color=BLACK, lw=0.6))

fig.tight_layout(pad=0.3)
save(fig, "图3-3_雨量站安装示意")


# ============================================================ 图 3-4 水位站安装示意
fig, ax = plt.subplots(figsize=(8.2, 5.0))
ax.set_xlim(0, 8.7); ax.set_ylim(0, 5.0); ax.axis("off")

# 河道断面（左岸坡—河底—右岸坡）
ax.plot([0.25, 1.45], [1.30, 0.72], color=BLACK, lw=1.1)
ax.plot([1.45, 7.15], [0.72, 0.72], color=BLACK, lw=1.1)
ax.plot([7.15, 8.00], [0.72, 1.30], color=BLACK, lw=1.1)
ax.plot([0.25, 8.00], [1.30, 1.30], color=BLACK, lw=0.8, ls="--")
# 水面
ax.add_patch(Rectangle((1.45, 0.72), 5.70, 0.48, fc=GRAY1, ec="none", hatch="..."))
ax.plot([1.45, 7.15], [1.20, 1.20], color=BLACK, lw=0.8)
ax.text(4.30, 0.94, "水  面", ha="center", va="center", fontsize=8.0, color=BLACK)

# 左岸立杆 + 雷达水位计
ax.add_patch(Rectangle((1.05, 1.30), 0.10, 1.95, fc=GRAY1, ec=BLACK, lw=0.9))
ax.add_patch(Rectangle((0.90, 3.12), 0.40, 0.24, fc="white", ec=BLACK, lw=0.9))
ax.text(1.10, 3.24, "雷达", ha="center", va="center", fontsize=6.6, color=BLACK)
ax.plot([1.10, 1.10], [3.12, 1.24], color=BLACK, lw=0.7, ls=":")
ax.annotate("雷达水位计", (1.10, 3.36), (0.35, 3.90), fontsize=8.0, color=BLACK,
            arrowprops=dict(arrowstyle="->", color=BLACK, lw=0.7))

# 右岸缆道 + ADCP
ax.add_patch(Rectangle((7.35, 1.30), 0.10, 1.95, fc=GRAY1, ec=BLACK, lw=0.9))
ax.plot([1.10, 7.40], [2.35, 2.35], color=BLACK, lw=1.0)
ax.plot([4.30, 4.30], [2.35, 1.30], color=BLACK, lw=0.9)
ax.add_patch(Circle((4.30, 1.16), 0.12, fc="white", ec=BLACK, lw=0.9))
ax.annotate("ADCP 流速仪", (4.30, 1.04), (3.30, 0.38), fontsize=8.0, color=BLACK,
            arrowprops=dict(arrowstyle="->", color=BLACK, lw=0.7))
ax.annotate("测流缆道", (7.40, 2.35), (7.75, 3.00), fontsize=8.0, color=BLACK,
            arrowprops=dict(arrowstyle="->", color=BLACK, lw=0.7))
ax.annotate("河底", (5.60, 0.72), (5.90, 0.30), fontsize=7.6, color=BLACK,
            arrowprops=dict(arrowstyle="-", color=BLACK, lw=0.6))

fig.tight_layout(pad=0.3)
save(fig, "图3-4_水位站安装示意")

print("完成 →", OUT)
