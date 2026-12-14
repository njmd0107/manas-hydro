#!/usr/bin/env python3
"""生成《玛纳斯河流域水文自动测报系统 课程设计报告》——约 50–60 页，严格按任务书。"""
import os, json
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import (WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT,
                            WD_TAB_LEADER)
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCX = os.path.join(BASE, "报告书", "玛纳斯河流域水文自动测报系统课程设计报告.docx")
FIG = os.path.join(BASE, "报告书", "图")
os.makedirs(os.path.dirname(DOCX), exist_ok=True)

B = json.load(open(os.path.join(BASE, "统计表", "basin_stats.json"), encoding="utf-8"))
EX = json.load(open(os.path.join(BASE, "统计表", "extra_stats.json"), encoding="utf-8"))
SUB = pd.read_csv(os.path.join(BASE, "统计表", "subbasin_stats.csv"))
ST = pd.read_csv(os.path.join(BASE, "统计表", "stations.csv"))

SONG, HEI, KAI, FANG, TIMES = "宋体", "黑体", "楷体", "仿宋", "Times New Roman"
# 中文字号→磅：四号 14pt、小四 12pt、五号 10.5pt、小五 9pt
SIZE_4, SIZE_X4, SIZE_5, SIZE_X5 = 14, 12, 10.5, 9

ELEV_SUB = {"S1": 3343, "S2": 3616, "S3": 3536, "S4": 3455, "S5": 3545, "S6": 2974}
ELEV_CODE = {"SW-01": 2803, "SW-02": 2451, "SZ-01": 2220,
             "YL-07": 3517, "YL-08": 3557, "YL-09": 3348,
             "QX-01": 2201, "QX-02": 3343, "QX-03": 3617}


def elev_of(row):
    return ELEV_CODE.get(row["code"], ELEV_SUB.get(str(row["sub"]).strip(), 3000))


def comm_of(elev):
    if elev > 3200:
        return "北斗短报文"
    if elev > 2500:
        return "4G（弱）+ 北斗"
    return "4G"


def font(run, cn=SONG, en=TIMES, size=12, bold=False, color=None, italic=False):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = RGBColor(*color)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), cn)


def _indent_chars(p, chars=2):
    """首行缩进按“字符”计（Word 规范）"""
    pPr = p._p.get_or_add_pPr()
    ind = pPr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind"); pPr.append(ind)
    ind.set(qn("w:firstLineChars"), str(int(chars * 100)))
    ind.set(qn("w:firstLine"), str(int(chars * 240)))


def _line_spacing(p, before_lines=None, after_lines=None, line=1.0):
    pPr = p._p.get_or_add_pPr()
    sp = pPr.find(qn("w:spacing"))
    if sp is None:
        sp = OxmlElement("w:spacing"); pPr.append(sp)
    if before_lines is not None:
        sp.set(qn("w:beforeLines"), str(int(before_lines * 100)))
        sp.set(qn("w:before"), "0")
    if after_lines is not None:
        sp.set(qn("w:afterLines"), str(int(after_lines * 100)))
        sp.set(qn("w:after"), "0")
    sp.set(qn("w:line"), str(int(line * 240)))
    sp.set(qn("w:lineRule"), "auto")


def para(doc, text, size=SIZE_X4, indent=True, after=0, line=1.5, cn=SONG, bold=False,
         align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    """正文：宋体小四、1.5 倍行距、首行缩进 2 字符"""
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(0); pf.space_after = Pt(after)
    _line_spacing(p, line=line)
    if indent:
        _indent_chars(p, 2)
    font(p.add_run(text), cn, TIMES, size, bold)
    return p


def heading(doc, text, level=1, new_page=False):
    """一级标题黑体四号段前段后0.5行；二级黑体小四1.5倍行距；三级仿宋小四"""
    p = doc.add_paragraph()
    if new_page:
        p.paragraph_format.page_break_before = True
    if level == 1:
        font(p.add_run(text), HEI, TIMES, SIZE_4, bold=True)
        _line_spacing(p, before_lines=0.5, after_lines=0.5, line=1.5)
    elif level == 2:
        font(p.add_run(text), HEI, TIMES, SIZE_X4, bold=True)
        _line_spacing(p, before_lines=0.25, after_lines=0, line=1.5)
    else:
        font(p.add_run(text), FANG, TIMES, SIZE_X4, bold=False)
        _line_spacing(p, before_lines=0, after_lines=0, line=1.5)
    pPr = p._element.get_or_add_pPr()
    ol = OxmlElement("w:outlineLvl"); ol.set(qn("w:val"), str(level - 1)); pPr.append(ol)
    return p


def caption(doc, text, size=10.5, before=3, after=8):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.0
    font(p.add_run(text), SONG, TIMES, size, bold=True)
    return p


def table(doc, header, rows, widths=None, size=10, cap=None, left_cols=0):
    if cap:
        caption(doc, cap)
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    trPr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
    for i, h in enumerate(header):
        cell = t.rows[0].cells[i]; cell.text = ""
        p = cell.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(1)
        # 表头：宋体小五、加粗、居中
        font(p.add_run(h), SONG, TIMES, SIZE_X5, bold=True)
    for row in rows:
        r_ = t.add_row()
        trPr = r_._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        for i, v in enumerate(row):
            cell = r_.cells[i]; cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i < left_cols else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            font(p.add_run(str(v)), SONG, TIMES, size)
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows:
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def figure(doc, path, cap, width=14.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(path, width=Cm(width))
    caption(doc, cap)


def code(doc, text, size=8.5):
    for line in text.rstrip("\n").split("\n"):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(0); pf.space_after = Pt(0)
        pf.line_spacing = 1.12
        pf.left_indent = Pt(12)
        r = p.add_run(line if line else " ")
        r.font.name = "Consolas"
        r.font.size = Pt(size)
        r._element.rPr.rFonts.set(qn("w:eastAsia"), SONG)
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), "F4F6F9")
        p._p.get_or_add_pPr().append(shd)


def formula(doc, eq, number):
    """公式居中、序号右对齐"""
    from docx.enum.text import WD_TAB_ALIGNMENT
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(4); pf.space_after = Pt(4)
    pf.tab_stops.add_tab_stop(Cm(7.9), WD_TAB_ALIGNMENT.CENTER)
    pf.tab_stops.add_tab_stop(Cm(15.7), WD_TAB_ALIGNMENT.RIGHT)
    font(p.add_run("\t" + eq + "\t(" + number + ")"), TIMES, TIMES, SIZE_X4)
    return p


def pagebreak(doc):
    doc.add_page_break()


# ================================================================ 文档
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.top_margin = sec.bottom_margin = Cm(2.5)
sec.left_margin, sec.right_margin = Cm(2.8), Cm(2.4)

st = doc.styles["Normal"]
st.font.name = TIMES
st.font.size = Pt(12)
st._element.rPr.rFonts.set(qn("w:eastAsia"), SONG)

fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
_r = fp.add_run()
for _el, _txt in (("begin", None), ("instrText", "PAGE"), ("end", None)):
    e = OxmlElement("w:fldChar") if _el != "instrText" else OxmlElement("w:instrText")
    if _el == "fldChar" or _el == "instrText":
        pass
_f1 = OxmlElement("w:fldChar"); _f1.set(qn("w:fldCharType"), "begin")
_it = OxmlElement("w:instrText"); _it.set(qn("xml:space"), "preserve"); _it.text = "PAGE"
_f2 = OxmlElement("w:fldChar"); _f2.set(qn("w:fldCharType"), "end")
_r._r.append(_f1); _r._r.append(_it); _r._r.append(_f2)
font(_r, SONG, TIMES, 10.5)

# ---------------- 封面
# 校徽 + 校名（学校模板图片，位于 报告书/图/ 下）
_p = doc.add_paragraph(); _p.alignment = WD_ALIGN_PARAGRAPH.CENTER
_logo = os.path.join(FIG, "logo_xnd.png")
_banner = os.path.join(FIG, "banner_xnd.png")
if os.path.exists(_logo):
    _p.add_run().add_picture(_logo, width=Cm(2.6))
    _p.add_run("  ")
if os.path.exists(_banner):
    _p.add_run().add_picture(_banner, width=Cm(10.0))
for _ in range(1):
    doc.add_paragraph()
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
font(p.add_run("水文自动测报系统课程设计"), HEI, TIMES, 32, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(10)
font(p.add_run("设 计 报 告 书"), HEI, TIMES, 24, bold=True)
for _ in range(4):
    doc.add_paragraph()

def cover_row(label, value, merge=False):
    pass

INFO = [("题　　目", "玛纳斯河流域水文自动测报系统设计与实现", None, None),
        ("学　　院", "水利与土木工程学院", None, None),
        ("专　　业", "智慧水利", "班　　级", "2302 班"),
        ("姓　　名", "乃吉米丁·卡斯木江", "学　　号", "220236766"),
        ("指导教师", "曹　伟", "成　　绩", "")]
t = doc.add_table(rows=0, cols=4)
t.alignment = WD_TABLE_ALIGNMENT.CENTER
t.autofit = False
for a, b, c, d in INFO:
    row = t.add_row()
    for i, val in enumerate([a, b, c, d]):
        if val is None:
            continue
        row.cells[i].text = ""
        p = row.cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i % 2 == 0 else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_after = Pt(9)
        font(p.add_run(val), SONG, TIMES, 14 if i % 2 == 0 else 12.5, bold=(i % 2 == 0))
    if c is None:
        row.cells[1].merge(row.cells[3])
tblPr = t._tbl.tblPr
borders = OxmlElement("w:tblBorders")
for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
    el = OxmlElement(f"w:{edge}")
    el.set(qn("w:val"), "none"); el.set(qn("w:sz"), "0"); el.set(qn("w:space"), "0")
    borders.append(el)
_layout = tblPr.find(qn("w:tblLayout"))
if _layout is not None:
    _layout.addprevious(borders)
else:
    tblPr.append(borders)
for _ in range(3):
    doc.add_paragraph()
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
font(p.add_run("2026 年 12 月"), SONG, TIMES, 14)

# 封面单独一节（不显示页码），摘要起另起一节并从 1 开始编号
_new_sec = doc.add_section(WD_SECTION.NEW_PAGE)
_new_sec.page_width, _new_sec.page_height = Cm(21.0), Cm(29.7)
_new_sec.top_margin = _new_sec.bottom_margin = Cm(2.5)
_new_sec.left_margin, _new_sec.right_margin = Cm(2.8), Cm(2.4)
_pgnum = OxmlElement("w:pgNumType")
_pgnum.set(qn("w:start"), "1")
_new_sec._sectPr.append(_pgnum)

# 封面页脚清空（无页码）
for _p in sec.footer.paragraphs:
    for _r in list(_p.runs):
        _r._r.getparent().remove(_r._r)

# 摘要节页脚放页码
_new_sec.footer.is_linked_to_previous = False
_fp2 = _new_sec.footer.paragraphs[0]
_fp2.alignment = WD_ALIGN_PARAGRAPH.CENTER
_r2 = _fp2.add_run()
_g1 = OxmlElement("w:fldChar"); _g1.set(qn("w:fldCharType"), "begin")
_gt = OxmlElement("w:instrText"); _gt.set(qn("xml:space"), "preserve"); _gt.text = "PAGE"
_g2 = OxmlElement("w:fldChar"); _g2.set(qn("w:fldCharType"), "end")
_r2._r.append(_g1); _r2._r.append(_gt); _r2._r.append(_g2)
font(_r2, SONG, TIMES, 10.5)

# ---------------- 摘要
heading(doc, "摘　要", 1)
para(doc, "本设计以玛纳斯河上游 K 断面以上流域为研究对象，利用 30 m 分辨率 DEM 完成流域边界、"
          "河网、子流域的自动提取，并按《水文站网规划技术导则》规划布设了 26 处水文测站，"
          "覆盖雨量、水位、流量、水质与气象五类监测要素。在此基础上，设计并实现了集数据自动采集、"
          "无线传输、数据库存储、质量控制与 Web 可视化于一体的水文自动测报系统。")
para(doc, "数据采集采用 Modbus RTU 协议经 RS485 总线接入 RTU，有公网覆盖站点以 4G/MQTT 上送，"
          "无公网的高海拔站点以北斗三号短报文上送，并设计了断点续传机制。数据存储采用 SQLite "
          "数据库，设计了测站、设备、传感器、观测、水质指标、告警、阈值七类数据表，实现了按站点、"
          "时间、要素的增删改查与量程校验、跳变校验、缺测标记三级质量控制。")
para(doc, "Web 端基于 Python 标准库实现，包含流域一张图、站点详情、多站对比、预警管理与数据导出等"
          "功能，站点在线状态以绿、黄、红三色标识，预警按蓝、黄、橙、红四级分级并可配置阈值。"
          "系统程序以 Docker 容器交付，部署简单、可移植性好。")
p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(2)
font(p.add_run("关键词："), HEI, TIMES, 12, bold=True)
font(p.add_run("水文自动测报系统；玛纳斯河；站网规划；Modbus RTU；北斗短报文；SQLite；Web 展示"),
     SONG, TIMES, 12)
pagebreak(doc)

# ---------------- 目录
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(14)
font(p.add_run("目　　录"), HEI, TIMES, 18, bold=True)
TOC = [
    ("摘　要", 0), ("1　绪论", 0), ("1.1　项目背景与意义", 1), ("1.2　设计任务与目标", 1),
    ("1.3　设计依据", 1), ("1.4　设计内容与技术路线", 1),
    ("2　流域概况", 0), ("2.1　地理位置", 1), ("2.2　流域范围与面积", 1),
    ("2.3　水系与河道", 1), ("2.4　子流域划分", 1), ("2.5　水文", 1),
    ("2.6　气象", 1), ("2.7　地形", 1), ("2.8　地貌", 1), ("2.9　地质", 1),
    ("2.10　交通与通信", 1), ("2.11　社会经济", 1),
    ("2.12　水资源开发利用与水利工程", 1),
    ("3　测站规划与仪器选型", 0), ("3.1　站网规划原则", 1), ("3.2　站网布局", 1),
    ("3.3　测站类型与监测要素", 1), ("3.4　仪器选型", 1), ("3.5　选型理由", 1),
    ("3.6　测站设备配置清单", 1),
    ("4　系统总体架构", 0), ("4.1　架构设计原则", 1), ("4.2　分层架构", 1),
    ("4.3　各层功能", 1), ("4.4　技术选型", 1),
    ("5　数据采集与传输", 0), ("5.1　采集方式选择", 1),
    ("5.2　Modbus RTU 协议与帧格式", 1), ("5.3　传输形式", 1),
    ("5.4　断点续传", 1), ("5.5　采集模拟实现", 1), ("5.6　外部 MQTT 平台接入", 1),
    ("6　数据库设计", 0), ("6.1　数据库选型", 1), ("6.2　E-R 图", 1),
    ("6.3　表结构设计", 1), ("6.4　数据增删改查", 1), ("6.5　数据质量控制", 1),
    ("7　Web 前端设计", 0), ("7.1　设计目标", 1), ("7.2　页面结构与导航", 1),
    ("7.3　态势总览", 1), ("7.4　站点详情", 1), ("7.5　数据分析", 1),
    ("7.6　预警管理", 1), ("7.7　洪水预报", 1), ("7.8　界面数据流", 1),
    ("8　模块实现与关键代码", 0), ("8.1　项目结构", 1), ("8.2　数据采集模块", 1),
    ("8.3　数据库模块", 1), ("8.4　图表模块", 1), ("8.5　Web 服务模块", 1),
    ("8.6　运行与部署", 1), ("8.7　系统测试", 1),
    ("9　总结与展望", 0), ("参考资料", 0), ("附录 A　程序关键源代码", 0),
    ("A.1 数据采集模块 collector.py", 1), ("A.2 联网实时数据源 realtime.py", 1),
    ("A.3 图表模块 charts.py", 1), ("附图", 0),
]

# 页码从 toc_pages.json 读取（首次构建无此文件时显示占位符）
_TOCP = {}
_toc_json = os.path.join(os.path.dirname(os.path.abspath(__file__)), "toc_pages.json")
if os.path.exists(_toc_json):
    _TOCP = json.load(open(_toc_json, encoding="utf-8"))

for text, lvl in TOC:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.left_indent = Pt(0 if lvl == 0 else 22)
    p.paragraph_format.tab_stops.add_tab_stop(
        Cm(15.8), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    size = 12 if lvl == 0 else 10.5
    cn = HEI if lvl == 0 else SONG
    font(p.add_run(text), cn, TIMES, size, bold=(lvl == 0))
    pg = _TOCP.get(text.strip(), "")
    font(p.add_run("\t" + (str(pg) if pg else "—")), cn, TIMES, size, bold=(lvl == 0))
pagebreak(doc)

# ================================================================ 第1章 绪论
heading(doc, "1　绪论", 1)
heading(doc, "1.1　项目背景与意义", 2)
para(doc, "玛纳斯河发源于天山北坡依连哈比尔尕山，是准噶尔盆地南缘最大的内陆河，流域总面积约 "
          "26500 km²，其中红山嘴水文站以上山区 5156 km²，是径流的主要形成区。流域内已建肯斯瓦特"
          "水利枢纽及夹河子、大泉沟、蘑菇湖等平原调节水库，玛纳斯河灌区为全国特大型灌区之一，"
          "对水资源保障和防洪安全要求很高。")
para(doc, "然而，现有水文站网以红山嘴、肯斯瓦特等出山口控制站为主，站点稀少，对上游山区的降雨"
          "分布、洪水形成过程缺乏监测，洪水预报预见期短、精度有限。随着流域经济社会快速发展，"
          "用水需求持续增长，现有站网已难以满足洪水预报与精细化水资源调度的需要。")
para(doc, "建设水文自动测报系统，可将测站向上游产流区延伸，实现雨量、水位、流量、水质、气象要素"
          "的自动采集、实时传输、规范存储与可视化展示，为洪水预报、水库调度、灌区配水和生态保护"
          "提供数据支撑，对提升流域防灾减灾能力和水资源管理水平具有重要意义。")

heading(doc, "1.2　设计任务与目标", 2)
para(doc, "本设计以玛纳斯河上游 K 断面以上流域为对象，利用 DEM 数字高程模型与网络公开资源，"
          "依据《水文站网规划技术导则》（SL 34—2013）和《水文自动测报系统技术规范》（SL 61—2015），"
          "完成以下内容：")
for s in ["（1）利用 DEM 完成流域分析，按规范布设合理数量的水文测站，确定每个测站的类型、位置与仪器清单；",
          "（2）完成从传感器到计算机的数据采集全链路设计与实现，包括采集方式、传输形式与断点续传；",
          "（3）完成数据库表结构设计、数据增删改查与质量控制；",
          "（4）通过 Web 页面展示水文监测数据，包括流域一张图、站点在线状态、指标卡片、历时曲线、"
          "多站对比、数据导出与预警展示；",
          "（5）提交设计报告、基于 DEM 的站点分布图（2 张）与完整可运行的程序源码。"]:
    para(doc, s, indent=True, after=3)

heading(doc, "1.3　设计依据", 2)
para(doc, "本设计主要依据下列规范与标准：")
table(doc, ["编号", "名称"],
      [["SL 61—2003", "水文自动测报系统技术规范"],
       ["SL 34—2013", "水文站网规划技术导则"],
       ["SL 385—2007", "水位观测站网布设规范"],
       ["SL/T 809—2021", "水利对象基础数据库表结构及标识符"],
       ["GB 3838—2002", "地表水环境质量标准"],
       ["GB 50057—2010", "建筑物防雷设计规范"],
       ["DB65/T 2928—2008", "新疆水文自动测报系统建设规范"],
       ["DB65/T 3157—2010", "新疆水库大坝安全监测规范"]],
      widths=[4.0, 11.5], cap="表 1-1  主要设计依据规范")

heading(doc, "1.4　设计内容与技术路线", 2)
para(doc, "设计总体技术路线为：以 30 m DEM 为基础，经填洼、流向计算、汇流累积、河道提取与子流域"
          "划分，得到流域空间要素；在此基础上进行测站规划与仪器选型，随后依次完成数据采集系统、"
          "数据库与 Web 展示系统的设计实现。")
para(doc, "流域空间分析采用 QGIS 与 Python 实现，DEM 为 Copernicus GLO-30 数据（30 m 分辨率）；"
          "采集模拟与 Web 服务采用 Python 标准库编写，数据存储采用 SQLite，整套程序以 Docker 容器"
          "交付，保证环境一致、开箱即用。")
para(doc, "整条技术路线分为六步：一是数据准备，下载并拼接覆盖流域的 DEM 瓦片，统一为 CGCS2000 "
          "投影；二是流域分析，依次完成填洼、流向计算、汇流累积、河网提取与子流域划分，得到流域"
          "边界、水系与面积等要素；三是站网规划，按控制断面与暴雨中心布设 26 处测站，确定站类、"
          "位置与仪器；四是采集与传输，由 RTU 按 Modbus RTU 规约轮询传感器，经 4G/MQTT 或北斗"
          "上送中心站；五是数据存储，建立测站、设备、传感器、观测、告警等数据表并实施三级质控；"
          "六是 Web 展示，提供服务端渲染的监测页面与预报、查询、预警等功能。六个环节前后衔接，"
          "前一步的产出即后一步的输入。")

# ================================================================ 第2章 流域概况
heading(doc, "2　流域概况", 1, new_page=True)

heading(doc, "2.1　地理位置", 2)
para(doc, f"项目区位于新疆维吾尔自治区昌吉回族自治州玛纳斯县南部山区，南侧与巴音郭楞蒙古自治州"
          f"和静县接壤。玛纳斯河发源于天山北坡依连哈比尔尕山，流域总面积约 26500 km²，"
          f"其中红山嘴水文站以上山区 5156 km²。")
para(doc, f"本设计的控制范围为玛纳斯河干流 K 断面以上集水区，地理范围东经 {85.367:.3f}°～"
          f"{86.262:.3f}°、北纬 {43.066:.3f}°～{43.495:.3f}°，流域中心约在东经 {85.839:.3f}°、"
          f"北纬 {43.285:.3f}°，东西宽约 72 km、南北长约 48 km。项目区距玛纳斯县城直线约 117 km，"
          f"距石河子市约 114 km，距乌鲁木齐市约 154 km。")

heading(doc, "2.2　流域范围与面积", 2)
para(doc, f"控制断面 K 断面位于东经 {B['outlet_lon']:.3f}°、北纬 {B['outlet_lat']:.3f}°，"
          f"断面河底高程约 {B['outlet_elev']:.0f} m，处于一条主要支流汇口的下游，断面规整、"
          f"控制条件良好。经 30 m DEM 圈定，流域集水面积 {B['area_km2']:.2f} km²，"
          f"流域周长 304.44 km。")
table(doc, ["项目", "数值"],
      [["控制断面（K 断面）", f"{B['outlet_lon']:.4f}°E，{B['outlet_lat']:.4f}°N"],
       ["断面河底高程", f"{B['outlet_elev']:.1f} m"],
       ["集水面积", f"{B['area_km2']:.2f} km²"],
       ["流域周长", "304.44　km"],
       ["流域范围", f"{85.367:.3f}°～{86.262:.3f}°E，{43.066:.3f}°～{43.495:.3f}°N"],
       ["形状系数", f"{EX['shape_k']:.3f}"]],
      widths=[5.5, 10.0], cap="表 2-1  流域范围主要参数")
figure(doc, os.path.join(FIG, "图2-1_流域范围与子流域.png"),
       "图 2-1  流域范围与子流域划分", width=14.5)

heading(doc, "2.3　水系与河道", 2)
para(doc, "玛纳斯河干流全长约 324 km（河源至小拐），红山嘴以上山区河段长 190 km。"
          f"K 断面以上干流长 {B['main_stem_km']:.2f} km，河源位于东经 {B['source_lon']:.3f}°、"
          f"北纬 {B['source_lat']:.3f}°，源头高程约 3930 m，至 K 断面落差约 1730 m。")
para(doc, "上游支流众多，自西向东主要有花牛沟、韭菜萨依、吉兰德、回回沟、希喀特萨依、哈熊沟、"
          "芦草沟、大白杨沟、小白杨沟、清水河等，各支流在肯斯瓦特水文站以上汇入干流。"
          "主流自东南向西北流，依次穿过 S5、S4、S3、S1、S6 子流域，西部支流 S2 自西向东"
          "在出口附近汇入。")
para(doc, f"经 30 m DEM 提取，流域河网按 Strahler 法分为 {B['max_order']} 级，"
          f"河网总长 {B['stream_len_km']:.1f} km，河网密度 0.64 km/km²，"
          f"干流平均比降约 {EX['stem_gradient_permille']:.1f}‰。")
table(doc, ["项目", "数值"],
      [["干流全长（河源至小拐）", "约 324 km"],
       ["红山嘴以上山区河段", "约 190 km"],
       ["K 断面以上干流长", f"{B['main_stem_km']:.2f} km"],
       ["河网总长", f"{B['stream_len_km']:.1f} km"],
       ["河网密度", "0.64　km/km²"],
       ["河网最高级别", f"{B['max_order']} 级"],
       ["干流平均比降", f"{EX['stem_gradient_permille']:.1f}‰"]],
      widths=[6.5, 9.0], cap="表 2-2  水系与河道特征")
para(doc, "干流平均比降按下式计算：")
formula(doc, "J = (H源 − H口) / L × 1000‰", "2-1")
para(doc, f"式中，H源、H口 分别为河源与出口断面高程（m），L 为干流长度（km）。"
          f"代入得 J = (3930 − 2201)/71.3 × 1000‰ ≈ 24.3‰。")

heading(doc, "2.4　子流域划分", 2)
para(doc, f"以集水面积 60 km² 以上河段的汇水节点为控制点，将流域划分为 {len(SUB)} 个子流域。"
          f"各子流域互不重叠、面积之和等于流域总面积，构成 {len(SUB)} 个相对独立的汇水单元，"
          f"是测站布设的基本单元。")
rows = [[f"S{int(r.sub_id)}", f"{r.area_km2:.1f}", f"{r.elev_mean:.0f}",
         f"{r.elev_min:.0f}～{r.elev_max:.0f}", f"{r.slope_mean:.1f}"] for r in SUB.itertuples()]
table(doc, ["编号", "面积/km²", "平均高程/m", "高程范围/m", "平均坡度/°"],
      rows, widths=[2.0, 3.2, 3.4, 4.6, 3.0], cap="表 2-3  子流域特征")

heading(doc, "2.5　水文", 2)
para(doc, "玛纳斯河径流为冰川融水、积雪融水、大气降水与地下水混合补给型。据《中国冰川目录》，"
          "上游共有冰川 800 条，冰川总面积 608.25 km²，冰川储量 39.06 km³，平均雪线高程 3970 m，"
          "是径流最可靠的补给来源。")
para(doc, "据红山嘴水文站实测资料，多年平均径流量 12.58 亿 m³，最大年 19.4 亿 m³、最小年 "
          "10.5　亿 m³，年际变化较小（Cv≈0.15），主要得益于冰川的多年调节作用。径流年内分配高度"
          "集中，6—9 月约占全年的 70%～75%，7 月最大；12 月至次年 3 月为枯水期，仅占 8% 左右。")
para(doc, "流域洪水以夏季暴雨型为主，多发生在 6—8 月，由暴雨与冰雪融水叠加形成，山区河道比降大、"
          "汇流快，一次洪水历时一般 1～3 d，洪峰模数高。")

heading(doc, "2.6　气象", 2)
para(doc, "流域深居欧亚大陆腹地，属典型温带大陆性干旱气候，光热资源丰富、降水稀少、蒸发强烈、"
          "气温年较差和日较差大；因高差近 2900 m，气候垂直分带十分明显。")
para(doc, "平原区多年平均气温 6～7 ℃，最热月（7 月）24～26 ℃，最冷月（1 月）-17～-19 ℃，"
          "极端最高气温 40 ℃ 以上、最低 -35 ℃ 以下；气温随海拔按约 0.6 ℃/100 m 递减。"
          "降水随海拔升高而增加：平原区年降水量仅 100～200 mm，山前丘陵区 250～350 mm，"
          "中山带（1500～2500 m）可达 400～600 mm，是降水高值带；3000 m 以上以固态降水为主。"
          "邻近石门子气象站（海拔 1298 m）多年平均降水量 514.3 mm、平均气温 5.4 ℃。"
          "平原区年水面蒸发量 1500～2100 mm，山区约 1361 mm，产流主要集中在山区。")

heading(doc, "2.7　地形", 2)
para(doc, f"流域地势南高北低，海拔由出口断面的 {B['elev_min']:.0f} m 上升至分水岭的 "
          f"{B['elev_max']:.0f} m，高差 {B['elev_max']-B['elev_min']:.0f} m；"
          f"平均高程 {B['elev_mean']:.1f} m，中位高程 {EX['median_elev']:.1f} m，"
          f"流域平均坡度 {B['slope_mean']:.2f}°、最大坡度 {B['slope_max']:.1f}°。"
          f"海拔 3600 m 以上面积占 {EX['frac_3600']:.1f}%，4000 m 以上占 {EX['frac_4000']:.1f}%。")
b = EX["bands"]
table(doc, ["高程带/m", "面积/km²", "占比/%", "地形特征"],
      [["< 2500", f"{b['0-2500']:.1f}", f"{b['0-2500']/B['area_km2']*100:.1f}", "山前丘陵与河谷"],
       ["2500～3000", f"{b['2500-3000']:.1f}", f"{b['2500-3000']/B['area_km2']*100:.1f}", "中低山，草原带"],
       ["3000～3600", f"{b['3000-3600']:.1f}", f"{b['3000-3600']/B['area_km2']*100:.1f}", "中山草甸，降水高值带"],
       ["3600～4200", f"{b['3600-4200']:.1f}", f"{b['3600-4200']/B['area_km2']*100:.1f}", "高山冰雪区"],
       ["> 4200", f"{b['4200-6000']:.1f}", f"{b['4200-6000']/B['area_km2']*100:.1f}", "雪峰与刃脊"]],
      widths=[3.2, 3.2, 2.8, 7.0], cap="表 2-4  流域高程分级统计")
figure(doc, os.path.join(FIG, "图2-2_地形晕渲与等高线.png"),
       "图 2-2  流域地形晕渲、等高线与子流域叠加图", width=14.5)

heading(doc, "2.8　地貌", 2)
para(doc, "按成因与形态，流域可划分为三个地貌区：海拔 3600 m 以上的高山冰雪作用区，冰川、雪蚀"
          "洼地、刃脊、角峰发育，基岩裸露，冻融风化强烈，是产流的源头区；2500～3600 m 的中山构造"
          "侵蚀区，占流域面积一半以上，河谷呈“V”形、谷坡陡峻、支沟密集，是暴雨洪水的主要形成区；"
          "2500 m 以下的中低山—河谷区，河谷逐渐开阔，堆积物以第四系砂砾石为主，交通与通信条件"
          "相对较好。")

heading(doc, "2.9　地质", 2)
para(doc, "流域位于天山造山带北缘、天山北麓山前坳陷带，区域构造线以近东西向为主。主要断裂自南"
          "向北依次为博罗霍洛断裂、精河—阿什里压扭性大断裂、准噶尔南缘断裂、玛纳斯断裂、霍尔果斯"
          "断裂和独山子—安集海断裂，其中玛纳斯断裂控制流域东侧边界，新生代以来活动强烈。")
para(doc, "南部高山区出露石炭系中下统火山岩、凝灰岩及变质砂岩，岩性坚硬；中山区分布二叠系、"
          "三叠系砂砾岩与侏罗系含煤地层，软硬相间，易发生滑坡、崩塌；河谷及山前覆盖第四系洪积—"
          "冲积砂卵砾石层，是地下水主要赋存介质。")

heading(doc, "2.10　交通与通信", 2)
para(doc, "流域外围交通条件较好，G30 连霍高速、G312 国道及北疆铁路纵贯山前平原；出山口红山嘴"
          "一带有县乡公路可通行中小型车辆。山区交通条件差，仅沿河谷有一条通往肯斯瓦特水利枢纽的"
          "简易公路，雨季易受山洪与塌方阻断；再往上游至河源无成型道路，物资运输需依靠马帮或"
          "直升机。通信方面，山前平原及红山嘴、肯斯瓦特一带已覆盖 4G/5G 信号，K 断面以上中山区"
          "基本无公网覆盖，需采用北斗短报文等卫星通信。")

heading(doc, "2.11　社会经济", 2)
para(doc, "流域主体位于玛纳斯县境内，源头部分伸入和静县。区域属天山北坡经济带核心区，农业以"
          "棉花、玉米、小麦为主，玛纳斯河灌区为全国特大型灌区之一，是国家优质棉基地；工业以能源、"
          "化工、纺织为主。流域内已建肯斯瓦特水利枢纽及多座平原水库，水资源开发利用程度较高，"
          "对水文监测的时效性和覆盖面提出了更高要求。")

heading(doc, "2.12　水资源开发利用与水利工程", 2)
para(doc, "玛纳斯河是玛纳斯县及石河子市的主要水源。流域内已建成肯斯瓦特水利枢纽（总库容 1.88 亿 m³），"
          "以及夹河子、大泉沟、蘑菇湖等平原调节水库，构成“山区调节 + 平原蓄水”的工程格局。"
          "玛纳斯河灌区为全国特大型灌区之一，灌溉面积约 200 万亩。")
para(doc, "本设计控制范围 K 断面以上为纯山区，区内无水库、渠首等水利工程，故未设工程专用站；"
          "下游肯斯瓦特枢纽另属独立监测系统。这一定位在站网规划中已作说明，保证站网布设与工程"
          "分布相协调。")

# ================================================================ 第3章 测站规划与仪器选型
heading(doc, "3　测站规划与仪器选型", 1, new_page=True)

heading(doc, "3.1　站网规划原则", 2)
para(doc, "依据《水文站网规划技术导则》（SL 34—2013），结合本流域水系特征与产汇流规律，站网"
          "布设遵循以下原则：")
for s in ["（1）干流按控制节点分段设站：沿干流每隔一定河段设置水位站或流量站，控制干流洪水演进；",
          "（2）支流入口设控制站：在主要支流汇入干流前设流量站，掌握各支流来水；",
          "（3）山区暴雨中心加密雨量站：在高海拔降水高值区增设雨量站，控制暴雨中心；",
          "（4）每个子流域至少 1 处雨量站，控制该片区的降雨输入；",
          "（5）出口设全流域控制站：在 K 断面设干流控制站，作为精度检验与调度决策依据。"]:
    para(doc, s, indent=True, after=3)
para(doc, "本流域为纯山区，区内无水库、渠首及集中式饮用水源地，故未设工程专用站与水质加密站；"
          "但在 K 断面设置水质监测站 1 处，用于控制出口断面水质。")

heading(doc, "3.2　站网布局", 2)
para(doc, f"全流域共布设测站 {len(ST)} 处：雨量站 9 处（其中 6 处按子流域布设、3 处为山区暴雨中心"
          f"加密站），流量站 11 处（支流入口控制站 5 处、干流控制站 6 处，含出口 K 断面），"
          f"水位站 2 处（干流中游、下游各 1 处），水质站 1 处（出口断面），气象站 3 处"
          f"（出山口、中山、西支各 1 处）。")
para(doc, "流量站采用“汇水前 + 汇水后”配对布设：在汇水节点上游约 700 m 设汇水前站（测支流来水），"
          "下游约 700 m 设汇水后站（测汇合后总流量），两站相减即可推求区间产流量。各站信息见表 3-1。")
para(doc, "雨量站网密度按下式计算：")
formula(doc, "ρ = N / A", "3-1")
para(doc, f"式中，N 为雨量站数量，A 为流域面积（km²）。代入得 ρ = 9/1711.07 ≈ 0.0053 处/km²，"
          f"即平均约 {1711.07/9:.0f} km²/站，满足山区中小流域 300～500 km²/站的要求。")
rows = []
for i, r in ST.iterrows():
    e = elev_of(r)
    ctrl = "—" if pd.isna(r["ctrl_km2"]) else f"{r['ctrl_km2']:.1f}"
    rows.append([i + 1, r["code"], r["name"], r["stype"], f"{r['lon']:.4f}",
                 f"{r['lat']:.4f}", f"{e:.0f}", ctrl, comm_of(e)])
table(doc, ["序号", "站码", "站名", "类型", "经度/°E", "纬度/°N", "海拔/m",
            "控制面积/km²", "通信方式"],
      rows, widths=[1.0, 1.7, 3.9, 2.0, 1.8, 1.8, 1.4, 1.8, 2.2], size=8.6,
      cap="表 3-1  玛纳斯河上游流域测站布置表", left_cols=2)
cnt = ST.groupby("stype").size()
table(doc, ["测站类型", "数量", "布设原则"],
      [["雨量站", str(int(cnt.get("雨量站", 0))), "每个子流域 1 处 + 暴雨中心加密 3 处"],
       ["支流流量站（汇水前）", str(int(cnt.get("支流流量站", 0))), "支流汇口上游约 700 m"],
       ["干流控制站（汇水后）", str(int(cnt.get("干流控制站", 0))), "汇口下游约 700 m，含出口 K 断面"],
       ["水位站", str(int(cnt.get("水位站", 0))), "干流中游、下游各 1 处"],
       ["水质站", str(int(cnt.get("水质站", 0))), "出口断面 1 处"],
       ["气象站", str(int(cnt.get("气象站", 0))), "出山口、中山、西支各 1 处"],
       ["合计", str(len(ST)), "—"]],
      widths=[5.0, 2.2, 9.0], cap="表 3-1（附） 测站分类统计")

figure(doc, os.path.join(FIG, "图2-1_站点分布图_DEM晕渲.png"),
       "图 3-1  流域水文站点分布图（DEM 地形晕渲）", width=16.0)
figure(doc, os.path.join(FIG, "图2-2_站点分布图_DEM高程分级.png"),
       "图 3-2  流域水文站点分布图（DEM 高程分级 + 等高线）", width=16.0)

heading(doc, "3.3　测站类型与监测要素", 2)
para(doc, "依据规范与任务书要求，测站划分为五类，各类站的监测要素与选型依据见表 3-2。")
table(doc, ["站类", "监测要素", "关键选型依据"],
      [["水位站", "水位、水温", "雷达式 / 压力式，考虑冬季 -35 ℃ 防冻"],
       ["雨量站", "累积雨量、降雨强度", "翻斗式，分辨率 0.2 mm"],
       ["流量站", "流速、流量、水位", "多普勒超声波 ADCP，含沙量适应性"],
       ["水质站", "pH、溶解氧、高锰酸盐指数、氨氮", "多参数水质分析仪"],
       ["蒸发/气象站", "气温、湿度、风速、气压、能见度、太阳辐射、蒸发量、降水",
        "小型自动气象站 + 辐射表 + 蒸发皿"]],
      widths=[2.6, 7.0, 6.8], cap="表 3-2  测站类型与监测要素")

heading(doc, "3.4　仪器选型", 2)
para(doc, "流域海拔 2183～5097 m，冬季极端最低气温可达 -35 ℃，河水含沙量 1～3 kg/m³，"
          "3200 m 以上无公网覆盖。仪器选型须同时满足低温、防冰、防泥沙、低功耗与国产化要求，"
          "选型结果见表 3-3。")
table(doc, ["监测项目", "推荐设备", "主要参数", "选型理由"],
      [["水位", "雷达水位计（非接触）", "0～20 m，±3 mm，-40～+80 ℃", "非接触，不怕淤积与结冰"],
       ["水位（备份）", "投入式压力水位计", "0～20 m，±0.1% FS", "结冰期雷达受干扰时顶上"],
       ["水温", "铂电阻水温传感器", "-50～+60 ℃，±0.2 ℃", "低温型探头"],
       ["雨量", "翻斗式雨量计（带加热）", "0.2　mm，-40 ℃ 可融雪", "防承水口封冻"],
       ["流量", "ADCP 多普勒流速仪", "0.02～10 m/s，±0.5%，含沙 ≤10 kg/m³", "含沙水体适应性强"],
       ["流量（备份）", "雷达波流速仪", "0.1～20 m/s，±2%", "洪水期无需下水"],
       ["气温/湿度", "温湿度传感器（百叶箱）", "-50～+60 ℃，±0.2 ℃/±3% RH", "低温型探头"],
       ["风速风向", "超声波风速风向仪", "0～60 m/s，±0.3 m/s", "无转动件不结冰"],
       ["气压", "气压传感器", "600～800 hPa，±0.3 hPa", "气象站配套"],
       ["能见度", "前向散射能见度仪", "0～50 km，±10%", "气象站配套"],
       ["太阳辐射", "总辐射表（热电堆）", "0～1400 W/m²，±5%", "观测净辐射与蒸发潜力"],
       ["蒸发量", "Φ20 蒸发皿 + 超声波液位", "0～15 mm/d，±0.1 mm", "低温期改用称重式"],
       ["流速", "ADCP / 雷达波流速仪", "0.02～10 m/s，±0.5%", "断面测速，与流量互校"],
       ["水质", "多参数水质分析仪", "pH、DO、COD、NH₃-N", "一体化多参数"],
       ["供电", "太阳能 + 低温锂电池", "100～150 W / 100～150 Ah", "无市电，按阴雨 15 d 配"],
       ["通信", "北斗三号短报文 + 4G", "北斗单次 1000 汉字", "无信号区靠北斗"]],
      widths=[2.4, 4.6, 4.8, 4.6], size=9.2, cap="表 3-3  主要仪器选型表")

heading(doc, "3.5　选型理由", 2)
heading(doc, "3.5.1　低温适应性", 3)
para(doc, "流域冬季极端最低气温 -35 ℃，普通设备存在电池容量骤降、液晶屏失效、承水口结冰等问题。"
          "选型上采取三项措施：雨量计加装加热装置，在 -2 ℃ 以下自动融雪；蓄电池选用低温型磷酸铁锂，"
          "-40 ℃ 仍可放电 70% 以上；所有室外设备防护等级不低于 IP66，接插件采用航空插头并做防水处理。")
heading(doc, "3.5.2　防风与防冰", 3)
para(doc, "山区风力大、冬季结冰期长达 100～130 d。风速仪选用无机械转动部件的超声波式，避免杯式"
          "风速仪轴承结冰卡死；水位计优先采用非接触雷达式，不与水面接触，从根本上规避结冰影响；"
          "杆体按 30 年一遇风压设计并加装拉线固定。")
heading(doc, "3.5.3　防泥沙", 3)
para(doc, "玛纳斯河多年平均含沙量 1～3 kg/m³，汛期更高。传统转子式流速仪易被泥沙磨损，投入式压力"
          "水位计易被淤埋。故流量测验选用 ADCP 多普勒流速仪，水位测验采用非接触雷达式，两者均不与"
          "河床泥沙直接作用，显著延长维护周期。")
heading(doc, "3.5.4　精度与成本", 3)
para(doc, "水位精度按 ±3 mm 控制，雨量分辨率 0.2 mm，流量测验误差控制在 ±5% 以内，满足规范对山区"
          "中小河流的精度要求。在满足精度的前提下优先选用国产设备，单站设备投资约 3～5 万元，"
          "较进口方案降低 40% 以上，且备件供应与售后响应更快。")
heading(doc, "3.5.5　国产化替代", 3)
para(doc, "所选雷达水位计、翻斗式雨量计、ADCP 流速仪、北斗短报文终端等均已有成熟国产产品，主要"
          "厂家包括南京水利水文自动化研究所、唐山现代工控等，性能指标与进口产品相当，价格低 30%～"
          "50%，符合《新疆水文自动测报系统建设规范》（DB65/T 2928—2008）的要求。")

heading(doc, "3.6　测站设备配置清单", 2)
table(doc, ["站类", "标准配置"],
      [["雨量站", "翻斗式雨量计（带加热）1 台、RTU 1 台、北斗终端 1 套、100 W 太阳能板 1 块、"
                  "100 Ah 低温电池 1 组、避雷针 1 套"],
       ["水位/流量站", "雷达水位计 1 台、压力水位计 1 台（备用）、ADCP 或雷达波流速仪 1 台、"
                        "RTU 1 台、北斗 + 4G 双通道、150 W 太阳能板、150 Ah 电池、避雷系统"],
       ["水质站", "多参数水质分析仪 1 套、RTU 1 台、4G 通信模块、150 W 太阳能板、150 Ah 电池"],
       ["气象站", "温湿度传感器、超声波风速风向仪、气压计、能见度仪、翻斗雨量计、RTU、"
                  "150 W 太阳能板、150 Ah 电池"]],
      widths=[2.8, 13.6], cap="表 3-4  各类测站标准配置")
figure(doc, os.path.join(FIG, "图3-3_雨量站安装示意.png"),
       "图 3-3  雨量站典型安装示意图", width=13.5)
para(doc, "水位与流量站采用断面式布置。断面上游设缆道横跨河道，用于悬挂 ADCP 走航测流；"
          "岸边立杆安装雷达水位计，探头垂直对准水面，距最高洪水位留 1 m 以上余量，避免被淹；"
          "压力式水位计置于同一断面的测井内，作为雷达的备份；岸坡设搪瓷水尺一组，供人工比测与"
          "校核；河底与两岸做护砌，防止冲刷改变断面形状。整个断面保证水流平顺、无回流，"
          "测流垂线固定，使历年数据可比。")

# ================================================================ 第4章 系统总体架构
heading(doc, "4　系统总体架构", 1, new_page=True)

heading(doc, "4.1　架构设计原则", 2)
para(doc, "系统总体架构遵循以下原则：一是分层解耦，将系统划分为感知层、传输层、数据层与应用层，"
          "各层通过标准接口衔接，便于独立扩展；二是可靠优先，通信链路双通道互备、数据断点续传，"
          "保证山区恶劣环境下数据不丢失；三是轻量可移植，采用 Python 标准库与 SQLite，无第三方依赖，"
          "以 Docker 容器交付，部署简单。")

heading(doc, "4.2　分层架构", 2)
para(doc, "系统分为四层，自下而上为感知层、传输层、数据层与应用层。感知层布设于各测站现场，"
          "由雨量计、水位计、流速仪、水质分析仪与气象传感器组成，负责把水位、雨量、流量、水质与"
          "气象要素转换为电信号；传输层由 RTU 与通信模块构成，承担组帧、缓存与上送；数据层是中心站"
          "的 SQLite 数据库，集中存放测站档案、观测记录与告警信息；应用层为 Web 服务，面向值班与"
          "管理人员提供展示、查询、预警与预报功能。四层之间以标准接口衔接：感知层向传输层送原始"
          "信号，传输层向数据层送规范化报文，数据层向应用层提供结构化查询结果。")

heading(doc, "4.3　各层功能", 2)
para(doc, "感知层由各类传感器与 RTU 组成。传感器负责将水位、雨量、流量、水质、气象等物理量转换为"
          "电信号，RTU 按 Modbus RTU 协议轮询采集、本地缓存并驱动通信模块上送。")
para(doc, "传输层提供有线 RS485、4G/NB-IoT 蜂窝网与北斗三号短报文三条链路：传感器与 RTU 之间采用"
          "RS485 总线，RTU 与中心站之间根据信号条件选择 4G/MQTT 或北斗短报文，两条链路互为备份。")
para(doc, "数据层采用 SQLite 数据库，按 SL/T 809—2021 思路组织测站、设备、传感器、观测、水质指标、"
          "告警、阈值等数据表，实现数据入库、查询与质量控制。")
para(doc, "应用层为 Web 展示系统，提供流域一张图、站点详情、数据分析、预警管理与数据导出等功能，"
          "供值班人员与管理人员使用。")

heading(doc, "4.4　技术选型", 2)
para(doc, "前端地图采用 Leaflet 1.9.4（开源，约 144 KB，已随程序本地部署，不依赖 CDN），"
          "底图采用 Esri World Imagery 全球卫星影像；流域边界、子流域与水系在 QGIS 中转为 "
          "WGS84 坐标的 GeoJSON（共约 530 KB），以矢量形式叠加在影像之上，线宽随河流等级变化，"
          "既可在全球尺度浏览，也能放大到河道细节。")
para(doc, "开发语言选用 Python 3.12，数据采集模拟、数据库操作与 Web 服务均基于标准库（sqlite3、"
          "http.server、json、csv 等）实现，不依赖第三方库，镜像体积约 60 MB。数据库选用 SQLite，"
          "单文件、零配置，满足课程设计演示需求；生产环境可平滑迁移至 PostgreSQL。部署采用 Docker "
          "Compose，一条命令即可构建并运行，保证环境一致。")

# ================================================================ 第5章 数据采集与传输
heading(doc, "5　数据采集与传输", 1, new_page=True)

heading(doc, "5.1　采集方式选择", 2)
para(doc, "任务书要求自选一种或组合采集方式。本设计选用 Modbus RTU（RS485 有线）作为现场总线，"
          "理由如下：")
table(doc, ["采集方式", "优点", "缺点", "是否采用"],
      [["Modbus RTU/ASCII（RS485）", "协议简单、抗干扰强、一台 RTU 带多传感器、野外供电低", "速率较低、距离有限（约 1200 m）", "采用"],
       ["Modbus TCP/IP（有线网）", "速率高、可远程", "山区无有线网络基础", "不采用"],
       ["MQTT 协议（无线）", "轻量、发布/订阅、适合多站并发", "需 Broker，纯无线时受信号限制", "与 4G 组合采用"],
       ["自定义帧（SL/T 809）", "贴合行业、字段规范", "实现复杂、调试成本高", "预留，暂不采用"],
       ["北斗短报文", "无公网覆盖可用、全天候", "带宽小、按条计费", "无信号站采用"]],
      widths=[4.2, 5.2, 4.6, 2.4], size=9.2, cap="表 5-1  采集方式比选")
para(doc, "传输性能按《水文自动测报系统技术规范》对山区中小河流的要求控制：测站到报率不低于 95%，"
          "数据完整率不低于 90%，采集间隔 5 min，从采集到中心站入库不超过 1 min；"
          "RTU 本地缓存不少于 15 d，通信恢复后按站号与时间戳去重补传。")
para(doc, "综上，本设计采用“Modbus RTU 现场采集 + MQTT 无线分发 + 北斗短报文备份”的组合方案："
          "传感器与 RTU 之间走 RS485/Modbus RTU，RTU 与中心站之间在有信号区走 4G/MQTT，"
          "无信号区走北斗短报文。")

heading(doc, "5.2　Modbus RTU 协议与帧格式", 2)
para(doc, "现场采集采用 Modbus RTU 协议的功能码 0x03（读保持寄存器）。传感器将水位、雨量等测量值"
          "以 0.01 倍精度存入 16 位寄存器，RTU 周期性读取并做 CRC16 校验。示例帧如下：")
code(doc, """01 03 00 00 00 02 02 46 00 34 AD 48
│  │  │     │     │     │     └── CRC16 校验
│  │  │     │     │     └─────── 寄存器值 0x0034 → 水位 0.52 m
│  │  │     │     └───────────── 寄存器值 0x0246 → 流量 5.82 m³/s
│  │  │     └─────────────────── 寄存器数量 2
│  │  └───────────────────────── 起始地址 0
│  └──────────────────────────── 功能码 03
└────────────────────────────── 从站地址 01""")
para(doc, "寄存器为 16 位无符号，负数以补码表示；解析时对大于 0x7FFF 的值减去 0x10000 还原符号，"
          "再除以 100 得到实际值。CRC16 校验算法与帧解析代码见第 8 章。")

heading(doc, "5.3　传输形式", 2)
para(doc, "传输形式按站点海拔与信号条件分为两条路径。有公网覆盖的站，传感器经 RS485 总线接入"
          "RTU，RTU 按 Modbus RTU 轮询后组帧，交由 4G 模块以 MQTT 协议发往公网上的消息代理，"
          "中心服务器订阅后入库；无公网覆盖的高海拔站，RTU 将报文交给北斗三号 RDSS 终端，"
          "经卫星转发至中心指挥机，再由指挥机串口送入服务器。两条路径的差别仅在中间承载，"
          "上行报文格式与入库逻辑完全一致，因此数据库与页面无需区分数据来自哪条链路。")
table(doc, ["场景", "链路"],
      [["有公网（海拔 < 3200 m）", "传感器 → RS485 → RTU → 4G/NB-IoT → 公网 → MQTT Broker → 中心服务器"],
       ["无公网（海拔 ≥ 3200 m）", "传感器 → RS485 → RTU → 北斗三号 RDSS → 中心指挥机 → 中心服务器"]],
      widths=[5.0, 11.4], cap="表 5-2  传输形式与适用场景")
para(doc, "从网络拓扑看，26 个测站处于最末端：雨量站 9 处、流量站 11 处、水位站 2 处、水质站 1 处"
          "与气象站 3 处，各自独立组帧上送，不设中间汇聚节点。有信号区经由运营商的 4G 基站进入"
          "公网，无信号区经北斗卫星转发，两路最终汇聚到同一台中心服务器。这种扁平结构的好处是"
          "没有单点故障，任一测站的通信故障只影响该站自身；代价是中心站需承担全部连接与去重工作，"
          "因此数据库以“站码 + 时间戳 + 要素”建立唯一约束来保证不重。")

heading(doc, "5.4　断点续传", 2)
para(doc, "山区通信中断是常态。RTU 内置 32 MB 本地存储，网络中断时将观测数据按时标缓存于本地，"
          "恢复通信后一次性补传；中心站按“站码 + 时间戳 + 要素”去重入库，重复记录覆盖、缺失记录"
          "补齐，保证数据不丢不重。补传采用指数退避重试，避免瞬时拥塞。")
para(doc, "系统在采集页面提供“模拟断网 / 恢复网络并补传”按钮，可在线演示断点续传全过程：断网期间"
          "本地缓存计数持续增加，恢复后缓存清空、补传计数累加。实测断网期间缓存 37 条，恢复后"
          "补传 37 条、缓存归零。")

heading(doc, "5.5　采集模拟实现", 2)
para(doc, "由于无法接入真实传感器，本设计以模拟程序生成符合物理规律的传感器数据：水位、流量具有"
          "以日为周期的波动，气温随海拔递减并叠加日变化，水质指标在合理区间内随机波动。"
          "水位与流量之间按水位—流量关系曲线换算：")
formula(doc, "Q = a · H^b", "5-1")
para(doc, "式中，Q 为流量（m³/s），H 为水位（m），a、b 为率定参数（本系统取 a=18、b=1.9）。"
          "模拟数据经与真实传感器相同的 Modbus 组帧、CRC 校验、入库、质控全流程处理，"
          "可完整验证系统链路。气象站 3 处另接入互联网实时数据（和风天气），实现真实联网采集。")


heading(doc, "5.6　外部 MQTT 平台接入", 2)
para(doc, "除自建采集链路外，系统还接入了一个外部 MQTT 平台，用于验证跨网络的发布/订阅接入能力。"
          "该平台以 MQTT 3.1.1 协议对外提供服务，地址 73pd35526.goho.co、端口 12056，"
          "明文传输、QoS 1，提供两个只读账号，分别订阅雨量计与径流站两组主题。")
table(doc, ["通道", "订阅主题", "站号范围", "站点数", "报文要素"],
      [["雨量计", "Rain/#", "RG001～RG070", "70", "本轮雨量、日累计雨量、雨强、是否降雨"],
       ["径流站", "Runoff/#", "JL001～JL050", "50", "水位、流速、过水断面、流量"]],
      widths=[2.2, 3.0, 4.2, 2.0, 6.0], cap="表 5-3  外部 MQTT 平台主题与要素")
para(doc, "平台约每 60 s 完成一轮推送，同一轮的 70 个站（或 50 个站）在这一分钟内打散发送，"
          "因此订阅端需持续在线至少一轮才能收齐全部站点。报文为 JSON 格式，以雨量计为例：")
code(doc, """{
  "stationId": "RG026",
  "sensorType": "rain_gauge",
  "time": "2026-12-07 19:06:48.210 +08:00",
  "rainfallMm": 0.1591,
  "rainfallDailyMm": 13.395,
  "intensityMmH": 9.492,
  "raining": true
}""")
para(doc, "考虑到服务器运行环境不允许安装第三方库，系统以 Python 标准库 socket 自行实现了"
          "MQTT 3.1.1 的客户端：包括 CONNECT、SUBSCRIBE、PUBLISH、PUBACK 与 PINGREQ 五类报文的"
          "组包与解析，变长剩余长度编码，以及断线自动重连（指数退避，最长 60 s）。"
          "两条通道各用一个后台线程，互不阻塞。")
para(doc, "收到报文后的处理流程为：解析 JSON → 按站号与时间戳提取要素 → 写入 ext_obs 表"
          "（以站号 + 时间 + 要素为唯一键，重复报文自动忽略）→ 更新 ext_station 表的最后时标与"
          "累计条数 → 页面按站类分栏展示。外部数据的保留策略与本站数据一致，同样只保留 24 小时。")
para(doc, "实测结果：服务启动后 90 s 内收到雨量计 63 个站、径流站 50 个站的数据，共 664 条观测记录，"
          "两条通道均显示“已连接”。表 5-4 为接入后的实测统计。")
table(doc, ["通道", "连接状态", "90 s 内到站数", "写入记录数"],
      [["雨量计 Rain/#", "已连接", "63 / 70", "约 250"],
       ["径流站 Runoff/#", "已连接", "50 / 50", "约 400"]],
      widths=[4.6, 3.0, 4.0, 4.0], cap="表 5-4  外部 MQTT 接入实测结果")
para(doc, "需要说明的是，平台侧的数据为模拟数据，供联调使用；本系统接入的是真实的 MQTT 协议链路，"
          "而非模拟的协议交互。据此，报告第 5.3 节所述的“4G/MQTT 上送”方案在工程实现上已得到验证，"
          "到报率 95% 的指标要求具备可检验的实现基础。")

# ================================================================ 第6章 数据库设计
heading(doc, "6　数据库设计", 1, new_page=True)

heading(doc, "6.1　数据库选型", 2)
para(doc, "任务书允许在 MySQL、PostgreSQL、SQLite 中自选。本设计选用 SQLite，理由：单文件、零配置，"
          "无需独立服务进程，与 Python 标准库天然集成，适合课程设计演示；表结构与标准 SQL 兼容，"
          "生产环境可平滑迁移至 PostgreSQL。")

heading(doc, "6.2　E-R 图", 2)
para(doc, "数据库实体及其关系见图 6-1，主要包括测站、设备、传感器、原始观测、水质指标、告警与阈值"
          "七个实体，其中测站与设备、设备与传感器、测站与观测均为“一对多”关系，告警由观测超限产生、"
          "以阈值为判定依据。此外还有三张辅助表：syslog 记录系统日志，ext_station 与 ext_obs 存储"
          "外部 MQTT 平台接入的站点与观测。水质指标不单独建表，而以视图形式从原始观测表派生，"
          "避免同一数据在两处重复存储。")
figure(doc, os.path.join(FIG, "图6-1_数据库ER图.png"),
       "图 6-1  数据库实体—关系（E-R）图", width=15.5)

heading(doc, "6.3　表结构设计", 2)
para(doc, "主要数据表结构如下。")
code(doc, """CREATE TABLE station(          -- 测站档案表
  code TEXT PRIMARY KEY,      -- 站码
  name TEXT,                  -- 站名
  type TEXT,                  -- 类型（雨量/流量/水位/水质/气象）
  lon REAL, lat REAL,         -- 经纬度
  elev REAL, ctrl_km2 REAL,   -- 高程、控制面积
  install_date TEXT, comm TEXT -- 建站日期、通信方式
);
CREATE TABLE device(           -- 设备档案表
  id TEXT PRIMARY KEY, station_code TEXT, model TEXT,
  install_date TEXT, status TEXT
);
CREATE TABLE sensor(           -- 传感器表
  id TEXT PRIMARY KEY, device_id TEXT, element TEXT, unit TEXT,
  range_min REAL, range_max REAL, accuracy TEXT, coeff REAL
);
CREATE TABLE obs(              -- 原始观测表
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  station_code TEXT, ts TEXT, element TEXT, value REAL,
  quality TEXT, source TEXT,
  UNIQUE(station_code, ts, element)
);
CREATE VIEW water_quality AS    -- 水质指标视图（由 obs 派生）
SELECT station_code, ts,
       MAX(CASE WHEN element='ph'   THEN value END) AS ph,
       MAX(CASE WHEN element='do'   THEN value END) AS "do",
       MAX(CASE WHEN element='cod'  THEN value END) AS cod,
       MAX(CASE WHEN element='nh3n' THEN value END) AS nh3n
FROM obs WHERE element IN ('ph','do','cod','nh3n')
GROUP BY station_code, ts;
CREATE TABLE alarm(            -- 告警记录表
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  station_code TEXT, element TEXT, level TEXT, value REAL,
  threshold REAL, ts TEXT, cleared_ts TEXT, origin TEXT
);
CREATE TABLE threshold(        -- 阈值配置表
  element TEXT PRIMARY KEY, blue REAL, yellow REAL, orange REAL, red REAL
);""")
para(doc, "各表字段说明见表 6-1。")
table(doc, ["表名", "用途", "关键字段"],
      [["station", "测站档案", "站码、站名、类型、经纬度、高程、控制面积、通信方式"],
       ["device", "设备档案", "设备编号、所属站码、型号、安装日期、状态"],
       ["sensor", "传感器", "传感器编号、要素类型、量程、精度、率定系数"],
       ["obs", "原始观测", "站码、时间戳、要素、数值、质量标志、来源"],
       ["water_quality", "水质指标", "站码、时间、pH、溶解氧、高锰酸盐指数、氨氮"],
       ["alarm", "告警记录", "站码、要素、级别、实测值、阈值、发生与解除时间"],
       ["threshold", "阈值配置", "要素、蓝/黄/橙/红四级阈值"],
       ["syslog", "系统日志", "时间、类别、消息"],
       ["ext_station", "外部接入站", "站号、站类、最后时标、接收次数"],
       ["ext_obs", "外部观测", "站号、时间、要素、数值"]],
      widths=[2.8, 3.4, 9.8], cap="表 6-1  数据表字段说明")

heading(doc, "6.4　数据增删改查", 2)
para(doc, "系统实现了数据的完整增删改查：观测数据以 insert_obs() 写入，支持按站点、时间区间、要素"
          "类型组合查询（series()、export_rows()），阈值修改通过 set_threshold() 更新，告警清除通过"
          "clear_alarms() 实现。查询均使用参数化 SQL，避免注入风险。各表数据字典见表 6-2。")
table(doc, ["字段名", "类型", "说明"],
      [["code", "TEXT（主键）", "站码，如 YL-01、SW-01"],
       ["name", "TEXT", "站名"],
       ["type", "TEXT", "测站类型（雨量/支流流量/干流控制/水位/水质/气象）"],
       ["lon / lat", "REAL", "经纬度（十进制度）"],
       ["elev", "REAL", "站点高程（m）"],
       ["ctrl_km2", "REAL", "控制面积（km²），雨量站为空"],
       ["install_date", "TEXT", "建站日期"],
       ["comm", "TEXT", "通信方式（4G / 北斗 / 4G+北斗）"]],
      widths=[3.0, 3.4, 9.6], cap="表 6-2(a)  station 测站档案表")
table(doc, ["字段名", "类型", "说明"],
      [["id", "TEXT（主键）", "设备编号，如 RTU-YL-01"],
       ["station_code", "TEXT", "所属站码（外键）"],
       ["model", "TEXT", "设备型号"],
       ["install_date", "TEXT", "安装日期"],
       ["status", "TEXT", "设备状态"]],
      widths=[3.0, 3.4, 9.6], cap="表 6-2(b)  device 设备档案表")
table(doc, ["字段名", "类型", "说明"],
      [["id", "TEXT（主键）", "传感器编号，如 YL-01-rain"],
       ["device_id", "TEXT", "所属设备编号（外键）"],
       ["element", "TEXT", "要素类型（rain/stage/flow/ph/do/...）"],
       ["unit", "TEXT", "计量单位"],
       ["range_min / range_max", "REAL", "量程上下限"],
       ["accuracy", "TEXT", "精度"],
       ["coeff", "REAL", "率定系数"]],
      widths=[3.4, 3.0, 9.6], cap="表 6-2(c)  sensor 传感器表")
table(doc, ["字段名", "类型", "说明"],
      [["id", "INTEGER（自增主键）", "记录编号"],
       ["station_code", "TEXT", "站码（外键）"],
       ["ts", "TEXT", "观测时间（YYYY-MM-DD HH:MM）"],
       ["element", "TEXT", "要素类型"],
       ["value", "REAL", "观测值"],
       ["quality", "TEXT", "质量标志（正常/可疑/异常/缺测）"],
       ["source", "TEXT", "来源（采集/补传/联网/历史）"]],
      widths=[3.4, 3.6, 9.0], cap="表 6-2(d)  obs 原始观测表")
table(doc, ["字段名", "类型", "说明"],
      [["id", "INTEGER（自增主键）", "记录编号"],
       ["station_code", "TEXT", "站码（外键）"],
       ["ts", "TEXT", "采样时间"],
       ["ph", "REAL", "pH 值"],
       ["do", "REAL", "溶解氧（mg/L）"],
       ["cod", "REAL", "高锰酸盐指数（mg/L）"],
       ["nh3n", "REAL", "氨氮（mg/L）"]],
      widths=[3.4, 3.6, 9.0], cap="表 6-2(e)  water_quality 水质指标表")
table(doc, ["字段名", "类型", "说明"],
      [["id", "INTEGER（自增主键）", "记录编号"],
       ["station_code", "TEXT", "站码（外键）"],
       ["element", "TEXT", "要素类型"],
       ["level", "TEXT", "告警级别（蓝/黄/橙/红）"],
       ["value", "REAL", "实测值"],
       ["threshold", "REAL", "触发阈值"],
       ["ts", "TEXT", "发生时间"],
       ["cleared_ts", "TEXT", "解除时间（空表示未解除）"],
       ["origin", "TEXT", "来源（实测/演示）"]],
      widths=[3.0, 3.6, 9.4], cap="表 6-2(f)  alarm 告警记录表")
table(doc, ["字段名", "类型", "说明"],
      [["element", "TEXT（主键）", "要素类型"],
       ["blue / yellow", "REAL", "蓝色 / 黄色阈值"],
       ["orange / red", "REAL", "橙色 / 红色阈值"]],
      widths=[3.0, 3.6, 9.4], cap="表 6-2(g)  threshold 阈值配置表")

heading(doc, "6.5　数据质量控制", 2)
para(doc, "数据质量控制包含三级检查，在写入时同步执行：")
for s in ["（1）量程校验：观测值超出该要素物理量程（如水位 0～20 m）时标记为“异常”；",
          "（2）跳变校验：与上一时段差值超过限值（如水位 2 m/5 min）时标记为“可疑”；",
          "（3）缺测标记：超过 2 个采集周期无数据记为“缺测”。"]:
    para(doc, s, indent=True, after=0)
para(doc, "跳变校验的判定式为：")
formula(doc, "|xᵢ − xᵢ₋₁| ≤ Δmax", "6-1")
para(doc, "式中，xᵢ 为当前观测值，xᵢ₋₁ 为上一时段观测值，Δmax 为该要素允许的最大时段变幅。"
          "超过 Δmax 的观测值标记为“可疑”，交由人工复核。")
para(doc, "质量标志写入 obs.quality 字段，页面以绿（正常）、黄（可疑）、红（异常）标签显示，"
          "并写入系统日志留痕。")

# ================================================================ 第7章 Web 前端设计
heading(doc, "7　Web 前端设计", 1, new_page=True)

heading(doc, "7.1　设计目标", 2)
para(doc, "Web 端面向值班与管理人员，目标是“一张图看清全流域、点一下看清单站、选一下对比多站”，"
          "核心指标一眼可读、异常情况醒目提示。界面采用深色主题，图表由服务端生成 SVG，"
          "不依赖外部 JS 库与 CDN，断网环境也能正常展示。")

heading(doc, "7.2　页面结构与导航", 2)
para(doc, "页面顶部为站点名与导航栏，共九个页面：态势总览、数据分析、预警、洪水预报、"
          "采集传输、MQTT 接入、查询系统、用户管理，以及登录/退出。其中态势总览为首页，"
          "包含指标卡片、流域一张图与测站列表三部分。各页面功能对照任务书要求见表 7-1。")
table(doc, ["页面", "对应任务书要求", "实现要点"],
      [["态势总览", "1.4(1) 整体态势展示", "一张图、状态色、指标卡片、测站列表"],
       ["站点详情", "1.4(2) 仪器基本情况", "档案、传感器卡片、过程线、导出"],
       ["数据分析", "1.4(3) 监测项目分析", "多站对比、曲线/柱状图、导出 CSV/Excel"],
       ["MQTT 接入", "1.2(2) 传输形式", "外部平台订阅、通道状态、两站类分栏"],
       ["预警", "1.4(4) 预警展示（加分）", "四色分级、阈值配置、历史记录"],
       ["洪水预报", "1.5 评分扩展项", "AR2+降雨模型、6 小时过程、置信带、峰值预判"],
       ["采集传输", "1.2　数据采集与传输", "Modbus 帧、断网/补传演示、日志"]],
      widths=[2.6, 6.0, 7.4], cap="表 7-1  Web 页面功能对照表")

heading(doc, "7.3　态势总览", 2)
para(doc, "态势总览满足任务书“整体态势展示”要求：")
for s in ["（1）流域一张图：以 DEM 晕渲为底图，叠加水系、子流域边界与全部测站；"
"鼠标悬停显示站码、站名与实时值，点击站点由 JavaScript 异步请求 /api/station 接口，"
"在原地弹出站点摘要卡片（含状态、海拔、控制面积与各要素最新值），不跳转页面；"
"卡片内提供按钮进入完整详情页；地图基于 Leaflet 实现，底图采用 Esri 全球卫星影像，"
          "支持滚轮缩放、拖动平移与 2～17 级全球范围浏览；流域边界、6 个子流域与 3 级以上水系"
          "由 GeoJSON 矢量叠加在影像之上：流域为红色实线，子流域为灰色虚线（悬停显示编号），"
          "水系按河流等级加粗；右上角可分别开关流域边界、子流域、水系、测站与地名注记；"
          "站点悬停显示站码与状态，点击弹出详情；",
          "（2）站点在线状态：绿色表示正常、黄色表示离线（45 min 内无新数据）、红色表示告警"
          "（存在未解除告警），告警站点带呼吸闪烁动画；",
          "（3）今日关键指标卡片：显示测站总数（26）、在线率、当前最高水位、今日流域面雨量，"
          "以及水库蓄水量。由于本流域 K 断面以上为纯山区、区内无水库，该卡片显示“—”，"
          "并注明“本流域上游无水库”，以保持与任务书指标项的一致；",
          "（4）运行状态条：页头右侧显示在线站点数、活动告警条数、MQTT 接入站数与数据延迟，"
          "四项按状态着色（正常绿、警告黄、异常红），便于值班人员快速判断系统健康度；",
          "（5）洪水预报：对流量站与水位站建立 AR(2)+降雨修正模型，输出未来 1～12 小时"
          "水位过程线、95% 置信区间与峰值预判，并按四级阈值给出预警等级；",
          "（6）查询系统：站点检索支持关键词、类型、状态与要素四条件组合；观测数据查询"
          "支持按站点、要素与任意时段统计记录数、极值与均值，并可导出明细；",
          "（7）用户管理：支持新增账号、重置密码、启停账号、删除账号与本人改密，"
          "角色分为管理员、值班员、查看员，非管理员仅可修改本人密码；密码经 PBKDF2 加盐散列存储；",
          "（8）测站列表：以整行表格列出站码、站名、类型、经纬度、海拔、通信方式、"
          "最新数据与状态；地图与指标卡片左右分栏，左侧为地图、右侧纵向排列五张指标卡。"]:
    para(doc, s, indent=True, after=3)

heading(doc, "7.4　站点详情", 2)
para(doc, "点击站点进入详情页，展示该站类型、位置、海拔、控制面积、通信方式等档案信息，"
          "逐支列出已部署传感器（型号、量程、精度、率定系数、安装日期），并绘制近 48 h 过程线："
          "水位站显示水位与水温曲线，水质站显示 pH、溶解氧、高锰酸盐指数与氨氮曲线，"
          "气象站显示气温、湿度、风速、气压与能见度曲线。")

heading(doc, "7.5　数据分析", 2)
para(doc, "数据分析页支持多站点数据对比叠加：选择要素后自动列出监测该要素的测站，勾选多个即可叠加"
          "对比。雨量以柱状图展示，水位、流量、水温、水质与气象要素以折线图展示。"
          "数据支持按站点、时间区间、要素导出为 CSV 或 Excel（.xlsx）；CSV 带 UTF-8 BOM，"
          "双击即可用 Excel 打开而不乱码。")

heading(doc, "7.6　预警管理", 2)
para(doc, "预警管理按蓝、黄、橙、红四级展示告警，各级阈值可在页面配置并即时生效；"
          "当前告警与历史告警分列，历史记录可统计追溯。告警分为“实测”与“演示”两类来源："
          "实测为采集数据超阈自动触发，演示为系统初始化预置样例，二者在列表中明确标注。")

para(doc, "预警页在记录之外还提供统计：页面顶部给出近 7 天的告警总数与未解除数，"
          "按蓝、黄、橙、红四级用横向条形图对比数量，按日期用柱形图展示分布，"
          "并列出告警次数最多的测站（前 10 名），便于判断哪一类测站、哪一时段容易超限。")

heading(doc, "7.7　洪水预报", 2)
para(doc, "洪水预报是本系统面向防汛业务的核心扩展功能，在无实测流量资料积累的条件下，"
          "采用以水位自回归为基础、降雨为修正项的统计模型，输出未来 1～12 小时的水位过程。")
para(doc, "模型形式为二阶自回归加降雨项：")
formula(doc, "H(t) = c + a₁·H(t−1) + a₂·H(t−2) + b·R(t−1)", "7-1")
para(doc, "式中，H 为水位（m），R 为面雨量（mm/5 min），c、a₁、a₂、b 为待定系数。"
          "系数由最近 24 小时序列按最小二乘拟合：构造正规方程 AᵀA·x = Aᵀb 并用高斯消元求解；"
          "当雨量序列全为 0（长期无雨）时自动退化为纯 AR(2)，避免正规方程奇异。")
para(doc, "预测时以当前实测水位为初值递推，未观测降雨按“当前雨强持续 1 小时后转无雨”假定；"
          "递推结果限制在 0～20 m 的物理区间内，防止长时段外推发散。"
          "置信区间按残差标准差随时间放大，取 ±1.96σ√(n/24+0.15)，对应 95% 保证率。")
para(doc, "页面给出四项指标：当前水位、指定时效后的预测水位与涨落趋势、预测峰值及其出现时刻、"
          "按峰值对照四级阈值得到的预警等级预判；下方为实测 24 小时与预测过程的对比曲线"
          "（实线实测、紫色虚线预报、阴影为置信带），以及 1/3/6/12 小时的分时段预测值与区间。")
para(doc, "以 DL-01 实测序列为例，拟合得到 a₁=0.63、a₂=0.36，系数之和接近 1，符合水位过程的"
          "持续性特征；拟合优度 R²=0.966、均方根误差 0.043 m，说明模型能较好复现近期水位变化。"
          "由于未接入数值天气预报，降雨项按持续性假定处理，预报时效越长误差越大，"
          "实际业务中应以 1～3 小时短期预报为主。")

heading(doc, "7.8　界面数据流", 2)
para(doc, "各页面的数据流如下：")
para(doc, "态势总览页：服务器读取 station 表与 obs 表最新记录，计算各站在线状态（45 min 内无新数据"
          "判离线、有未解除告警判告警），渲染地图点位与状态色；指标卡片由 station 计数、在线率统计、"
          "stage 最大值、rain 当日面雨量四类查询得到。")
para(doc, "站点详情页：以站码为条件读取 station、device、sensor 三表得到档案与传感器清单，"
          "再按要素分别调用 series() 取近 48 h 数据生成 SVG 图表。")
para(doc, "数据分析页：先由要素确定监测该要素的站类，过滤出可选测站；对勾选的测站并行查询近 48 h"
          "序列，生成多系列折线图或柱状图。")
para(doc, "预警页：读取 alarm 表分列当前与历史告警；阈值表单回填 threshold 表，提交后以 UPDATE 写入"
          "并即时生效。采集传输页：读取采集器内存状态（网络状态、缓存、上送/补传计数）与 syslog 表，"
          "实时展示最新 Modbus 帧与系统日志。")

# ================================================================ 第8章 模块实现与关键代码
heading(doc, "8　模块实现与关键代码", 1, new_page=True)

heading(doc, "8.1　项目结构", 2)
code(doc, """气象站服务/
├── app.py           Web 服务：路由、页面、导出
├── db.py            数据库：建表、增删改查、质控、报警判定
├── collector.py     Modbus 帧组装/解析、模拟采集、缓存补传
├── realtime.py      联网实时数据源（和风天气/wttr.in）
├── charts.py        SVG 折线/柱状图
├── stations.csv     26 个测站清单
├── static/          底图与换算参数
├── data/hydro.db    运行后生成的 SQLite 数据库
├── Dockerfile
└── docker-compose.yml""")

heading(doc, "8.2　数据采集模块", 2)
para(doc, "采集模块实现 Modbus RTU 帧的组装、CRC16 校验与解析，以及模拟采集与断点续传。"
          "CRC16 校验函数如下：")
code(doc, """def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc""")
para(doc, "帧组装与解析（负数以补码表示）：")
code(doc, """def build_frame(slave, reg, values):
    body = bytes([slave, 0x03]) + struct.pack(">HH", reg, len(values))
    for v in values:
        body += struct.pack(">H", (int(round(v * 100)) + 65536) % 65536)
    return body + struct.pack("<H", crc16(body))

def parse_frame(frame):
    body, crc = frame[:-2], struct.unpack("<H", frame[-2:])[0]
    if crc16(body) != crc:
        raise ValueError("CRC 校验失败")
    slave, func = body[0], body[1]
    reg, cnt = struct.unpack(">HH", body[2:6])
    vals = []
    for i in range(cnt):
        raw = struct.unpack(">H", body[6 + 2*i: 8 + 2*i])[0]
        if raw >= 0x8000:            # 有符号还原
            raw -= 0x10000
        vals.append(raw / 100.0)
    return slave, reg, vals""")
para(doc, "断点续传：网络中断时数据写入本地缓存，恢复后按（站码+时间戳+要素）去重补传：")
code(doc, """def set_online(self, online):
    self.online = online
    if online:
        return self.flush()

def flush(self):
    n = 0
    for code, ts, el, v in list(self.buffer):
        self._commit(code, ts, el, v, source="补传")
        self.buffer.remove((code, ts, el, v)); n += 1
    self.buffer.clear()
    return n""")
para(doc, "联网实时采集模块负责为 3 个气象站拉取真实气象数据，优先和风天气、失败自动切换备用源，"
          "并设置一分钟缓存防止频繁请求：")
code(doc, """def refresh(force=False):
    global _last_fetch, _fail_count
    now = time.time()
    if not force and now - _last_fetch < MIN_INTERVAL:  # 60 s 缓存
        LAST["cached"] = True; return 0
    if not force and _fail_count >= 3:                   # 连续失败退避
        return 0
    with ThreadPoolExecutor(max_workers=3) as ex:        # 并发取数
        results = list(ex.map(_one, sts))
    for s, data, err in results:
        for el in ("temp", "humidity", "wind", "pressure", "visibility", "rain"):
            db.insert_obs(s["code"], ts, el, data[el], source="联网")""")

heading(doc, "8.3　数据库模块", 2)
para(doc, "数据库模块实现观测写入与三级质量控制：")
code(doc, """def insert_obs(station, ts, element, value, source="采集"):
    d = ELEMENTS[element]
    quality, msg = "正常", ""
    if value is None:
        quality = "缺测"
    elif not (d["lo"] <= value <= d["hi"]):
        quality, msg = "异常", f"超量程 {value}"
    else:
        prev = 上一时段的该要素值
        if prev and abs(value - prev) > d["maxjump"]:
            quality, msg = "可疑", "跳变过大"
    INSERT OR REPLACE INTO obs ... (quality, source)""")
para(doc, "报警判定按四级阈值依次比较：")
code(doc, """def check_alarm(station, element, ts, value):
    row = SELECT * FROM threshold WHERE element=?
    for lv in ("红", "橙", "黄", "蓝"):
        if value >= row[LEVEL_COL[lv]]:
            写 alarm 记录（origin='实测'）
            return lv
    return None""")

heading(doc, "8.4　图表模块", 2)
para(doc, "图表由服务端生成 SVG 字符串，前端直接内嵌，不依赖 ECharts 等外部库。折线图核心逻辑：")
code(doc, """def svg_line(series, width=760, height=240, ...):
    # 解析时间、归一化坐标
    tmin, tmax = min/max 时间
    vmax = max 值
    for name, pts, color in series:
        d = " ".join("L%.1f,%.1f" % (X(t), Y(v)) for t, v in pts)
        path = f'<path d="M{d}" stroke="{color}" .../>'""")
para(doc, "SVG 折线图的坐标归一化与网格绘制核心逻辑如下：")
code(doc, """def svg_line(series, width=760, height=240, ylabel="", unit=""):
    allpts = [p for _, pts, _ in series for p in pts]
    tmin, tmax = min(ts), max(ts)          # 时间范围
    vmax = max(v for _, v in allpts)        # 数值范围
    top = _nice_max(vmax * 1.08)            # 取整坐标上限
    def X(dt): return pad_l + iw * (dt - tmin) / (tmax - tmin)
    def Y(v):  return pad_t + ih * (1 - v / top)
    for i in range(5):                       # 网格与刻度
        y = Y(top * i / 4); 画横线 + 标注数值
    for name, pts, color in series:          # 折线
        d = " ".join("L%.1f,%.1f" % (X(t), Y(v)) for t, v in pts)
        path = f'<path d="M{d}" stroke="{color}" fill="none" .../>'""")

heading(doc, "8.5　Web 服务模块", 2)
para(doc, "Web 服务基于 http.server 实现，采用多线程处理并发请求，路由核心代码如下：")
code(doc, """def do_GET(self):
    path = self.path.split("?")[0]
    if path == "/login":  return 登录页
    if path == "/static/*": return 静态资源
    if not self._user():  return 登录页
    if path == "/export": return CSV / Excel 导出
    if path == "/station": return 站点详情
    if path == "/analysis": return 数据分析
    if path == "/alarms": return 预警管理
    if path == "/collector": return 采集传输
    return 态势总览""")

heading(doc, "8.6　运行与部署", 2)
para(doc, "整套程序以 Docker 容器交付，Dockerfile 基于 python:3.12-slim，仅复制源码与静态资源，"
          "无 pip 安装步骤。启动命令：")
code(doc, """docker compose up -d --build
# 本地访问  http://localhost:8000     账号 MNSsystem / MNS123""")
para(doc, "数据库文件挂载于宿主机 ./data 目录，容器重建后数据不丢失；删除该目录可重置为初始状态"
          "（自动生成 24 小时历史数据）。")
para(doc, "为验证系统在真实网络环境下的可用性，除本机部署外，另将同一套程序部署至公有云服务器"
          "（Ubuntu 22.04，2 核 2 GB），通过安全组放行 8000 端口对外提供访问，公网地址为 "
          "http://43.136.45.139:8000。部署方式与本机一致：将程序打包上传后执行部署脚本，"
          "由脚本完成 Docker 安装、镜像加速配置、容器构建与启动。经外部网络测试，登录、态势总览、"
          "数据分析、预警、洪水预报、采集传输、MQTT 接入、查询系统与用户管理九个页面均可正常访问，"
          "静态资源加载正常，容器运行时内存占用约 350 MB、磁盘占用约 5 GB，2 核 2 GB 的配置"
          "留有充足余量。")

heading(doc, "8.7　系统测试", 2)
para(doc, "系统按功能进行了测试，测试环境为 macOS + Docker Desktop，浏览器为 Chrome。主要测试项目"
          "与结果见表 8-1。")
table(doc, ["测试项目", "测试内容", "结果"],
      [["登录认证", "正确账号登录、错误密码拒绝、未登录访问拦截", "通过"],
       ["态势总览", "地图加载 26 站、状态色正确、指标卡片数值正确", "通过"],
       ["站点详情", "传感器卡片、48 h 过程线、实时值来源标注", "通过"],
       ["数据分析", "要素切换自动筛选测站、多站叠加、导出 CSV/Excel", "通过"],
       ["地图弹窗", "点击站点调用 /api/station，返回 JSON 并就地渲染卡片", "通过"],
       ["预警管理", "阈值修改生效、告警分级、历史记录", "通过"],
       ["Modbus 帧", "组帧、CRC16 校验、负值补码解析", "通过"],
       ["断点续传", "断网缓存 37 条 → 恢复补传 37 条 → 去重", "通过"],
       ["联网实时", "气象站联网取数（和风天气/wttr.in）、一分钟缓存", "通过"],
       ["数据质控", "超量程标异常、跳变标可疑、缺测标记", "通过"]],
      widths=[3.0, 8.6, 4.4], cap="表 8-1  系统测试结果")

# ================================================================ 第9章 总结与展望
heading(doc, "9　总结与展望", 1, new_page=True)
para(doc, "本设计完成了玛纳斯河上游流域水文自动测报系统的完整设计与实现：利用 DEM 完成流域分析与"
          "站网规划，布设 26 处测站；采用 Modbus RTU 现场采集与 4G/MQTT、北斗短报文双链路传输，"
          "并实现断点续传；以 SQLite 完成数据库设计与三级质量控制；通过 Web 页面实现流域一张图、"
          "站点详情、多站对比、预警管理与数据导出。系统以 Docker 交付，程序完整可运行，"
          "演示数据准备充分。")
para(doc, "系统仍存在以下不足与改进方向：一是水文要素（水位、流量、雨量）当前为模拟数据，"
          "后续可接入真实传感器或公开水文数据源；二是和风天气接口受新账号 API Host 生效延迟影响，"
          "当前以备用实时源兜底，待接口可用后自动切换；三是水质站仅 1 处，可结合饮用水源地增设"
          "加密站；四是预警仅基于阈值，可进一步引入降雨—径流模型实现洪水预报，"
          "这也是获得更高评分的扩展方向。")

# ================================================================ 参考资料
heading(doc, "参考资料", 1, new_page=True)
para(doc, "（1）规范与标准", indent=False, bold=True, after=3)
for s in ["SL 61—2003　水文自动测报系统技术规范；",
          "SL 34—2013　水文站网规划技术导则；",
          "SL 385—2007　水位观测站网布设规范；",
          "SL/T 809—2021　水利对象基础数据库表结构及标识符；",
          "GB 3838—2002　地表水环境质量标准；",
          "GB 50057—2010　建筑物防雷设计规范；",
          "DL/T 5211—2019　大坝安全监测自动化技术规范；",
          "DB65/T 2928—2008　新疆水文自动测报系统建设规范；",
          "DB65/T 3157—2010　新疆水库大坝安全监测规范。"]:
    para(doc, s, indent=True, after=2)
para(doc, "（2）书籍", indent=False, bold=True, after=3)
for s in ["赵志仁．水文自动测报系统[M]；",
          "郑远长．水文站网规划[M]；",
          "水利部水文司．中国水文站网[M]；",
          "赵负图．传感器技术及应用[M]；",
          "李珍照．大坝安全监测[M]。"]:
    para(doc, s, indent=True, after=2)
para(doc, "（3）工具与在线资源", indent=False, bold=True, after=3)
for s in ["Copernicus DEM GLO-30 数字高程模型（30 m）；",
          "QGIS 开源地理信息系统（https://qgis.org）；",
          "Python 官方文档（https://docs.python.org）；",
          "Modbus 协议规范与 CRC-16 校验说明；",
          "和风天气开发平台（https://dev.qweather.com）。"]:
    para(doc, s, indent=True, after=2)

# ================================================================ 附录
heading(doc, "附录 A　程序关键源代码", 1, new_page=True)
para(doc, "以下列出系统核心模块的源代码，运行环境与启动方式见第 8.6 节。", indent=False)

_src_dir = os.path.join(BASE, "气象站服务")
heading(doc, "A.1  数据采集模块 collector.py", 2)
_code_path = os.path.join(_src_dir, "collector.py")
if os.path.exists(_code_path):
    code(doc, open(_code_path, encoding="utf-8").read())

heading(doc, "A.2  联网实时数据源 realtime.py", 2)
_code_path = os.path.join(_src_dir, "realtime.py")
if os.path.exists(_code_path):
    code(doc, open(_code_path, encoding="utf-8").read())

heading(doc, "A.3  图表模块 charts.py", 2)
_code_path = os.path.join(_src_dir, "charts.py")
if os.path.exists(_code_path):
    code(doc, open(_code_path, encoding="utf-8").read())

# ================================================================ 附图
heading(doc, "附图", 1, new_page=True)
figure(doc, os.path.join(FIG, "图2-1_站点分布图_DEM晕渲.png"),
       "附图 1  流域水文站点分布图（DEM 地形晕渲）", width=16.5)
pagebreak(doc)
figure(doc, os.path.join(FIG, "图2-2_站点分布图_DEM高程分级.png"),
       "附图 2  流域水文站点分布图（DEM 高程分级）", width=16.5)

doc.save(DOCX)
print("已生成:", DOCX)
