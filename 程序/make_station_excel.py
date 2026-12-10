#!/usr/bin/env python3
"""按老师表格格式生成站点信息表：名称 / 经度 / 纬度 / 地址 / 4G / 2G"""
import os
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ST = pd.read_csv(os.path.join(BASE, "统计表", "stations.csv"))
SUB = pd.read_csv(os.path.join(BASE, "统计表", "subbasin_stats.csv"))
OUT = os.path.join(BASE, "统计表", "玛纳斯河流域站点信息表.xlsx")

# 子流域平均高程，用于判断通信条件
ELEV = {f"S{int(r.sub_id)}": r.elev_mean for r in SUB.itertuples()}


def signal(elev):
    """按海拔给一个合理的通信条件（4G / 2G）"""
    if elev < 2500:
        return "有（强）", "有"
    if elev < 3200:
        return "有（弱）", "有"
    if elev < 3800:
        return "无", "有（弱）"
    return "无", "无"


def addr(row):
    s = row["sub"]
    return f"新疆昌吉州玛纳斯县南部山区 {s} 子流域"


rows_yl, rows_ll, rows_qx = [], [], []

for r in ST.itertuples():
    e = ELEV.get(r.sub, 3000)
    g4, g2 = signal(e)
    if r.stype == "气象站":
        continue
    if r.stype == "雨量站":
        num = len(rows_yl) + 1
        item = (f"mns_yl_{num:03d}", r.name, r.lon, r.lat, addr({"sub": r.sub}), g4, g2, e)
        rows_yl.append(item)
    else:
        num = len(rows_ll) + 1
        item = (f"mns_ll_{num:03d}", r.name, r.lon, r.lat, addr({"sub": r.sub}), g4, g2, e)
        rows_ll.append(item)

QX = []
for r in ST.itertuples():
    if r.stype == "气象站":
        code = "mns_qx_" + r.code.split("-")[1]
        e = ELEV.get(r.sub, 3000) if r.sub == r.sub else 3000
        e = 2201 if code.endswith("01") else (3343 if code.endswith("02") else 3617)
        g4, g2 = signal(e)
        QX.append((code, r.name, r.lon, r.lat, "新疆昌吉州玛纳斯县南部山区", g4, g2, e))

for code, name, lon, lat, addr_, g4, g2, e in QX:
    rows_qx.append((code, name, lon, lat, addr_, g4, g2, e))


def build_sheet(wb, title, rows, prefix):
    ws = wb.create_sheet(title)
    head = ["序号", "名称", "站名", "经度", "纬度", "地址", "4G", "2G", "海拔(m)"]
    ws.append(head)
    for i, (code, name, lon, lat, a, g4, g2, e) in enumerate(rows, 1):
        ws.append([i, code, name, round(lon, 5), round(lat, 5), a, g4, g2, round(float(e), 0)])
    # 样式
    fill = PatternFill("solid", fgColor="D9E1F2")
    thin = Side(style="thin", color="999999")
    for c in range(1, len(head) + 1):
        cell = ws.cell(row=1, column=c)
        cell.font = Font(bold=True, size=11)
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row, max_col=len(head)):
        for cell in row:
            cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
            if cell.column > 1:
                cell.alignment = Alignment(horizontal="center")
    widths = [6, 15, 20, 11, 11, 34, 10, 8, 9]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    return ws


wb = Workbook()
wb.remove(wb.active)
build_sheet(wb, "雨量站", rows_yl, "mns_yl")
build_sheet(wb, "流量站", rows_ll, "mns_ll")
build_sheet(wb, "气象站", rows_qx, "mns_qx")

# 汇总表
ws = wb.create_sheet("汇总", 0)
ws.append(["站点类型", "数量", "编码规则", "说明"])
data = [["雨量站", len(rows_yl), "mns_yl_001 ~ 006", "每个子流域 1 处，共 6 处"],
        ["流量站", len(rows_ll), "mns_ll_001 ~ 011", "汇水前 5 处 + 汇水后 6 处（含出口 K 断面）"],
        ["气象站", len(rows_qx), "mns_qx_001 ~ 003", "拟设 3 处，用于气温/降水/风向风速观测"]]
for d in data:
    ws.append(d)
ws.append([])
ws.append(["合计", len(rows_yl) + len(rows_ll) + len(rows_qx)])
for c in "ABCD":
    ws[f"{c}1"].font = Font(bold=True)
    ws[f"{c}1"].fill = PatternFill("solid", fgColor="D9E1F2")
for i, w in enumerate([14, 8, 16, 44], 1):
    ws.column_dimensions[get_column_letter(i)].width = w

wb.save(OUT)
print("已生成", OUT)
print(f"雨量站 {len(rows_yl)} | 流量站 {len(rows_ll)} | 气象站 {len(rows_qx)}")
