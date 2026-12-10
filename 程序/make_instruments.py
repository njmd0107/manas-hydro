#!/usr/bin/env python3
"""生成《测站类型与仪器选型》章节（任务书 1.1(2)(3)）。"""
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "项目概况")
DOCX = os.path.join(OUT, "测站类型与仪器选型.docx")

SONG, HEI, TIMES = "宋体", "黑体", "Times New Roman"


def font(run, cn=SONG, en=TIMES, size=12, bold=False):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    run._element.rPr.rFonts.set(qn("w:eastAsia"), cn)


def para(doc, text, size=12, first_indent=True, space_after=5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.space_before = Pt(0); pf.space_after = Pt(space_after); pf.line_spacing = 1.4
    if first_indent:
        pf.first_line_indent = Pt(size * 2)
    font(p.add_run(text), SONG, TIMES, size)
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10 if level == 1 else 7)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.35
    font(p.add_run(text), HEI, TIMES, 15 if level == 1 else 12.5, bold=True)
    pPr = p._element.get_or_add_pPr()
    ol = OxmlElement("w:outlineLvl"); ol.set(qn("w:val"), str(level - 1)); pPr.append(ol)


def table(doc, header, rows, widths=None, size=10, cap=None):
    if cap:
        c = doc.add_paragraph(); c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.paragraph_format.space_after = Pt(3)
        font(c.add_run(cap), SONG, TIMES, 10.5)
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        cell = t.rows[0].cells[i]; cell.text = ""
        p = cell.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        font(p.add_run(h), HEI, TIMES, size, bold=True)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            font(p.add_run(str(v)), SONG, TIMES, size)
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows:
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.top_margin = sec.bottom_margin = Cm(2.2)
sec.left_margin, sec.right_margin = Cm(2.6), Cm(2.2)

style = doc.styles["Normal"]
style.font.name = TIMES
style.font.size = Pt(12)
style._element.rPr.rFonts.set(qn("w:eastAsia"), SONG)

p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(10)
font(p.add_run("测站类型与仪器选型"), HEI, TIMES, 18, bold=True)

# ------------------------------------------------------------------
heading(doc, "1  测站类型与监测要素", 1)
para(doc, "依据《水文站网规划技术导则》（SL 34—2013）与《水文自动测报系统技术规范》"
          "（SL 61—2015），结合本流域高寒、多泥沙、无公网覆盖的特点，将测站划分为四类，"
          "各类站的监测要素与选型依据见表 1。")
table(doc, ["站类", "监测要素", "关键选型依据"],
      [["水位站", "水位、水温", "雷达式 / 压力式，考虑冬季 -35 ℃ 防冻"],
       ["雨量站", "累积雨量、降雨强度", "翻斗式，分辨率 0.2 mm"],
       ["流量站", "流速、流量、水位", "多普勒超声波 ADCP，含沙量适应性"],
       ["气象站", "气温、湿度、风速、太阳辐射、蒸发量", "小型自动气象站"]],
      widths=[2.6, 7.0, 7.0], cap="表 1  测站类型与监测要素")

para(doc, "本流域共布设测站 17 处：雨量站 6 处（每个子流域 1 处）、"
          "流量站 11 处（汇水前 5 处、汇水后 6 处，含出口 K 断面控制站）。"
          "其中出口 K 断面同时兼作水位站与流量站，并增设 1 处小型气象站；"
          "由于本区为纯山区、无水库与集中式饮用水源地，故未设工程专用站与水质加密站。")

# ------------------------------------------------------------------
heading(doc, "2  仪器选型", 1)
para(doc, "流域海拔 2183～5097 m，冬季极端最低气温可达 -35 ℃，河水含沙量 1～3 kg/m³，"
          "且 3200 m 以上无公网覆盖。仪器选型须同时满足低温、防冰、防泥沙、低功耗与"
          "国产化要求，具体见表 2。")

table(doc, ["监测项目", "推荐设备", "主要参数", "选型理由"],
      [["水位", "雷达水位计（非接触）",
        "量程 0～20 m，精度 ±3 mm，IP67，-40～+80 ℃",
        "非接触测量，不受泥沙淤积、漂浮物与结冰影响；无机械磨损，适合高寒山区长期无人值守"],
       ["水位（备用）", "投入式压力水位计",
        "量程 0～20 m，精度 ±0.1% FS，钛合金膜片",
        "与雷达式互为备份；冬季结冰期雷达受冰面干扰时改用压力式，避免单点失效"],
       ["雨量", "翻斗式雨量计（带加热）",
        "分辨率 0.2 mm，承水口径 200 mm，-40 ℃ 可加热融雪",
        "0.2 mm 分辨率满足山区暴雨监测；加热装置防止承水口结冰封堵，解决固态降水观测"],
       ["流速/流量", "多普勒超声波流速仪（ADCP）",
        "测速范围 0.02～10 m/s，精度 ±0.5%，含沙量适应 ≤ 10 kg/m³",
        "多普勒原理对含沙水体适应性强，可测剖面流速；断面法推算流量，适用于山区陡涨陡落河道"],
       ["流量（备用）", "雷达波流速仪（电波流速仪）",
        "测速 0.1～20 m/s，精度 ±2%",
        "非接触、安装于桥上或岸坡，洪水期无需人员下水，安全性高"],
       ["气温/湿度", "温湿度传感器（百叶箱）",
        "-50～+60 ℃，精度 ±0.2 ℃ / ±3% RH",
        "低温型探头，配强制通风百叶箱，避免辐射误差"],
       ["风速风向", "超声波风速风向仪",
        "0～60 m/s，精度 ±0.3 m/s，无机械转动部件",
        "无转动部件，不会因结冰卡死，适合高寒大风区"],
       ["蒸发", "E601 型蒸发器 + 自动补水",
        "口径 618 mm，配超声波水位计",
        "与水文规范一致，实现蒸发量自动观测"],
       ["供电", "太阳能板 + 低温型锂电池",
        "100 W 板 / 100 Ah 电池，-40 ℃ 可放电",
        "山区无市电，按连续阴雨 15 d 续航配置；低温型电池保证冬季容量不衰减"],
       ["通信", "北斗三号短报文终端 + 4G 模块",
        "北斗单次 1000 汉字，4G 全网通",
        "无公网区用北斗，有信号区用 4G，双通道互备"],
       ["防雷", "避雷针 + 电源/信号 SPD",
        "接地电阻 ≤ 4 Ω，保护角 ≤ 45°",
        "按《建筑物防雷设计规范》（GB 50057—2010）执行，山区雷暴多发"]],
      widths=[2.2, 4.0, 5.0, 6.0], size=9, cap="表 2  仪器选型表")

# ------------------------------------------------------------------
heading(doc, "3  选型理由说明", 1)

heading(doc, "3.1  低温适应性", 2)
para(doc, "流域冬季极端最低气温 -35 ℃，普通设备存在电池容量骤降、液晶屏失效、"
          "承水口结冰等问题。选型上采取三项措施：一是雨量计加装加热装置，"
          "在 -2 ℃ 以下自动融雪；二是蓄电池选用低温型磷酸铁锂，-40 ℃ 仍可放电 70% 以上；"
          "三是所有室外设备防护等级不低于 IP66，接插件采用航空插头并做防水处理。")

heading(doc, "3.2  防风与防冰", 2)
para(doc, "山区风力大、冬季结冰期长达 100～130 d。风速仪选用无机械转动部件的超声波式，"
          "避免杯式风速仪轴承结冰卡死；水位计优先采用非接触雷达式，"
          "安装于岸坡或桥上，不与水面接触，从根本上规避结冰影响；"
          "杆体按 30 年一遇风压设计，并加装拉线固定。")

heading(doc, "3.3  防泥沙", 2)
para(doc, "玛纳斯河多年平均含沙量 1～3 kg/m³，汛期更高。传统转子式流速仪易被泥沙磨损，"
          "投入式压力水位计易被淤埋。故流量测验选用 ADCP 多普勒流速仪，"
          "水位测验采用非接触雷达式，两者均不与河床泥沙直接作用，显著延长维护周期。")

heading(doc, "3.4  精度与成本", 2)
para(doc, "水位精度按 ±3 mm 控制，雨量分辨率 0.2 mm，流量测验误差控制在 ±5% 以内，"
          "满足《水文自动测报系统技术规范》对山区中小河流的精度要求。"
          "在满足精度的前提下优先选择国产设备：单站设备投资约 3～5 万元，"
          "较全套进口方案降低 40% 以上，且备件供应与售后响应更快。")

heading(doc, "3.5  国产化替代", 2)
para(doc, "本设计所选雷达水位计、翻斗式雨量计、ADCP 流速仪、北斗短报文终端均已有成熟的"
          "国产产品，主要厂家包括南京水利水文自动化研究所、唐山现代工控、"
          "北京中水科水电科技等，性能指标与进口产品相当，价格低 30%～50%，"
          "并符合《新疆水文自动测报系统建设规范》（DB65/T 2928—2008）的要求。")

# ------------------------------------------------------------------
heading(doc, "4  测站设备配置清单", 1)
para(doc, "按站类给出标准配置，实际实施时可按站点重要程度增减。")
table(doc, ["站类", "标准配置"],
      [["雨量站", "翻斗式雨量计（带加热）1 台、RTU 1 台、北斗终端 1 套、100 W 太阳能板 1 块、"
                  "100 Ah 低温电池 1 组、避雷针 1 套"],
       ["水位站/流量站", "雷达水位计 1 台、压力水位计 1 台（备用）、ADCP 或雷达波流速仪 1 台、"
                        "RTU 1 台、北斗 + 4G 双通道、150 W 太阳能板、150 Ah 电池、避雷系统"],
       ["气象站", "温湿度传感器、超声波风速风向仪、E601 蒸发器、气压计、RTU、"
                  "150 W 太阳能板、150 Ah 电池"]],
      widths=[3.2, 12.8], size=10, cap="表 3  各类测站标准配置")

doc.save(DOCX)
print("已生成:", DOCX)
