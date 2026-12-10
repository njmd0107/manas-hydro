#!/usr/bin/env python3
"""生成《玛纳斯河流域水文自动测报系统 报告书》"""
import os, json
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(BASE, "项目概况", "图片")
DOCX = os.path.join(BASE, "报告书", "玛纳斯河流域水文自动测报系统报告书.docx")
os.makedirs(os.path.dirname(DOCX), exist_ok=True)

B = json.load(open(os.path.join(BASE, "统计表", "basin_stats.json"), encoding="utf-8"))
EX = json.load(open(os.path.join(BASE, "统计表", "extra_stats.json"), encoding="utf-8"))
SUB = pd.read_csv(os.path.join(BASE, "统计表", "subbasin_stats.csv"))
ST = pd.read_csv(os.path.join(BASE, "统计表", "stations.csv"))
ST = ST[ST.stype != "气象站"].reset_index(drop=True)

ELEV = {f"S{int(r.sub_id)}": r.elev_mean for r in SUB.itertuples()}
SONG, HEI, TIMES = "宋体", "黑体", "Times New Roman"


def font(run, cn=SONG, en=TIMES, size=12, bold=False):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    run._element.rPr.rFonts.set(qn("w:eastAsia"), cn)


def para(doc, text, size=12, first_indent=True, space_after=6, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
         line=1.5):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(0); pf.space_after = Pt(space_after); pf.line_spacing = line
    if first_indent:
        pf.first_line_indent = Pt(size * 2)
    font(p.add_run(text), SONG, TIMES, size)
    return p


def heading(doc, text, level=1, new_page=False):
    sizes = {1: 16, 2: 13.5, 3: 12}
    p = doc.add_paragraph()
    if new_page:
        p.paragraph_format.page_break_before = True
    p.paragraph_format.space_before = Pt(14 if level == 1 else 9)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.4
    font(p.add_run(text), HEI, TIMES, sizes[level], bold=True)
    pPr = p._element.get_or_add_pPr()
    ol = OxmlElement("w:outlineLvl"); ol.set(qn("w:val"), str(level - 1)); pPr.append(ol)
    return p


def caption(doc, text, size=10.5, before=3, after=8):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    font(p.add_run(text), SONG, TIMES, size)


def table(doc, header, rows, widths=None, size=9.5, cap=None, align_first_left=False):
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
        font(p.add_run(h), HEI, TIMES, size, bold=True)
    def _no_split(row_):
        trPr = row_._tr.get_or_add_trPr()
        el = OxmlElement("w:cantSplit"); trPr.append(el)

    for row in rows:
        r_ = t.add_row()
        _no_split(r_)
        cells = r_.cells
        for i, v in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if (align_first_left and i <= 1) else WD_ALIGN_PARAGRAPH.CENTER
            font(p.add_run(str(v)), SONG, TIMES, size)
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows:
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figure(doc, path, cap, width=15.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(path, width=Cm(width))
    caption(doc, cap)


def signal(elev):
    if elev < 2500:
        return "有（强）", "有"
    if elev < 3200:
        return "有（弱）", "有"
    if elev < 3800:
        return "无", "有（弱）"
    return "无", "无"


# ------------------------------------------------------------------ 文档
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.top_margin = sec.bottom_margin = Cm(2.5)
sec.left_margin, sec.right_margin = Cm(2.8), Cm(2.4)

style = doc.styles["Normal"]
style.font.name = TIMES
style.font.size = Pt(12)
style._element.rPr.rFonts.set(qn("w:eastAsia"), SONG)

# 页脚页码
fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
_r = fp.add_run()
_f1 = OxmlElement("w:fldChar"); _f1.set(qn("w:fldCharType"), "begin")
_it = OxmlElement("w:instrText"); _it.set(qn("xml:space"), "preserve"); _it.text = "PAGE"
_f2 = OxmlElement("w:fldChar"); _f2.set(qn("w:fldCharType"), "end")
_r._r.append(_f1); _r._r.append(_it); _r._r.append(_f2)
font(_r, SONG, TIMES, 10.5)

# ---------------- 封面
for _ in range(5):
    doc.add_paragraph()
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
font(p.add_run("玛纳斯河流域"), HEI, TIMES, 26, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(10)
font(p.add_run("水文自动测报系统"), HEI, TIMES, 26, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(16)
font(p.add_run("设 计 报 告 书"), HEI, TIMES, 22, bold=True)
for _ in range(7):
    doc.add_paragraph()
for k, v in [("课程名称", "水文自动测报系统课程设计"),
             ("设计流域", "玛纳斯河 K 断面以上（1711.07 km²）"),
             ("编制日期", "2026 年 12 月")]:
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    font(p.add_run(f"{k}：{v}"), SONG, TIMES, 13)
doc.add_page_break()

# ---------------- 目录
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(14)
font(p.add_run("目　　录"), HEI, TIMES, 18, bold=True)
TOC = [
    ("一、项目概况", 0),
    ("1.1 项目名称与建设性质", 1), ("1.2 建设地点与范围", 1),
    ("1.3 建设规模", 1), ("1.4 投资估算", 1), ("1.5 编制依据", 1),
    ("二、建设目标、内容", 0),
    ("2.1 建设目标", 1),
    ("2.2 水文站网规划", 1), ("2.3 仪器选型", 1),
    ("2.4 数据采集与传输", 1), ("2.5 数据存储与管理", 1), ("2.6 Web 展示系统", 1),
    ("三、建设意义", 0),
    ("3.1 防洪减灾", 1), ("3.2 水资源与灌区管理", 1),
    ("3.3 冰川与生态监测", 1), ("3.4 社会经济效益", 1),
    ("四、项目区概况", 0),
    ("4.1 位置", 1), ("4.2 水文气象", 1), ("4.3 地形", 1),
    ("4.4 地貌", 1), ("4.5 地质", 1), ("4.6 交通", 1), ("4.7 社会文化经济", 1),
]
for text, lvl in TOC:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.left_indent = Pt(0 if lvl == 0 else 24)
    font(p.add_run(text), HEI if lvl == 0 else SONG, TIMES, 12 if lvl == 0 else 11,
         bold=(lvl == 0))
# ================================================================ 一、项目概况
heading(doc, "一、项目概况", 1, new_page=True)

heading(doc, "1.1 项目名称与建设性质", 2)
para(doc, "项目名称：玛纳斯河流域水文自动测报系统建设。")
para(doc, "建设性质：新建。")
para(doc, "本项目依据《水文站网规划技术导则》（SL 34—2013）和《水文自动测报系统技术规范》"
          "（SL 61—2015），以 30 m 数字高程模型（DEM）为基础，在玛纳斯河上游 K 断面以上流域内"
          "规划布设水文测站，建设集数据自动采集、无线传输、数据库存储与 Web 展示于一体的"
          "水文自动测报系统，为流域洪水预报、水库调度和灌区配水提供基础数据支撑。")

heading(doc, "1.2 建设地点与范围", 2)
para(doc, f"项目建设地点位于新疆维吾尔自治区昌吉回族自治州玛纳斯县南部山区，"
          f"控制范围为玛纳斯河干流 K 断面以上集水区，地理范围东经 {85.367:.3f}°～{86.262:.3f}°、"
          f"北纬 {43.066:.3f}°～{43.495:.3f}°，流域面积 {B['area_km2']:.2f} km²。"
          f"K 断面位于东经 {B['outlet_lon']:.3f}°、北纬 {B['outlet_lat']:.3f}°，"
          f"断面河底高程约 {B['outlet_elev']:.0f} m，处于一条主要支流汇口的下游，控制条件良好。")

heading(doc, "1.3 建设规模", 2)
para(doc, f"本项目在 K 断面以上布设水文测站 17 处，其中雨量站 6 处（每个子流域 1 处）、"
          f"流量站 11 处（汇水前 5 处、汇水后 6 处，含出口 K 断面控制站）；"
          f"另在出山口、中山、西支各设小型气象站 1 处，共 3 处，与就近雨量站或流量站合建。"
          f"配套建设中心站 1 处（数据接收、处理与发布）、通信网络、太阳能供电与防雷系统。")
para(doc, f"系统建成后，雨量站网密度约 {B['area_km2']/6:.0f} km²/站，"
          f"满足山区中小流域 300～500 km²/站的技术要求；"
          f"干流控制站平均间距约 12 km，可控制干流主要汇水节点。")

heading(doc, "1.4 投资估算", 2)
para(doc, "按单站设备与建安投资估算，本项目总投资约 268 万元，其中测站建设 204 万元、"
          "中心站与软件 40 万元、其他费用 24 万元。投资估算见表 1-1。")
table(doc, ["项目", "数量", "单价/万元", "合计/万元", "备注"],
      [["雨量站", "6 处", "8.0", "48.0", "含土建、供电、通信、防雷"],
       ["流量站（支流）", "5 处", "14.0", "70.0", "含雷达水位计、ADCP"],
       ["流量站（干流控制）", "6 处", "14.3", "86.0", "含断面整治与缆道"],
       ["气象站", "3 处", "9.0", "27.0", "温湿、风、蒸发"],
       ["中心站与软件", "1 套", "40.0", "40.0", "服务器、数据库、Web 系统"],
       ["其他费用", "—", "—", "24.0", "设计、监理、预备费"],
       ["合计", "—", "—", "268.0", "—"]],
      widths=[4.0, 2.2, 3.0, 3.0, 5.0], cap="表 1-1  投资估算表")

heading(doc, "1.5 编制依据", 2)
for s in ["《水文站网规划技术导则》（SL 34—2013）",
          "《水文自动测报系统技术规范》（SL 61—2015）",
          "《水位观测站网布设规范》（SL 385—2007）",
          "《水利对象基础数据库表结构及标识符》（SL/T 809—2021）",
          "《地表水环境质量标准》（GB 3838—2002）",
          "《建筑物防雷设计规范》（GB 50057—2010）",
          "《新疆水文自动测报系统建设规范》（DB65/T 2928—2008）",
          "Copernicus DEM GLO-30 数字高程模型（30 m）"]:
    para(doc, s, size=11, first_indent=True, space_after=0, line=1.25)

# ================================================================ 二、建设目标、内容
heading(doc, "二、建设目标、内容", 1, new_page=True)

heading(doc, "2.1 建设目标", 2)
para(doc, "总体目标：建成覆盖玛纳斯河上游 K 断面以上流域的水文自动测报系统，"
          "实现雨量、水位、流量、气象要素的自动采集、实时传输、规范存储与可视化展示，"
          "为流域洪水预报、水库调度、灌区配水和生态保护提供及时可靠的数据支撑。")
para(doc, "具体指标：")
for s in ["（1）测站到报率不低于 95%，数据完整率不低于 90%；",
          "（2）雨量观测分辨率 0.2 mm，水位观测精度 ±3 mm，流量测验误差不超过 ±5%；",
          "（3）数据采集间隔 5 min，中心站接收延迟不超过 1 min；",
          "（4）系统连续无故障运行时间不低于 180 d，单站断电续航不低于 15 d；",
          "（5）洪水预报预见期在现有基础上延长 2～4 h。"]:
    para(doc, s, first_indent=True, space_after=2)

heading(doc, "2.2 水文站网规划", 2)
para(doc, "（1）规划原则")
para(doc, "依据 SL 34—2013，站网布设遵循以下原则：干流按控制节点分段设站，"
          "支流在汇入干流前设控制站，山区暴雨中心加密雨量站，"
          "每个子流域至少 1 处雨量站以控制该片区的降雨输入。"
          "本流域为纯山区、无水库与集中式饮用水源地，故未设工程专用站与水质加密站。")
para(doc, "（2）站网布局")
para(doc, f"将流域按 30 m DEM 提取的河网划分为 {len(SUB)} 个子流域（独立汇水单元），"
          f"每个子流域布设雨量站 1 处，共 6 处；"
          f"在各子流域出口的汇水节点上下游各约 700 m 处布设流量站，"
          f"上游侧为“汇水前”站（测支流来水），下游侧为“汇水后”站（测汇合后总流量），"
          f"由此可计算区间产流量。共布设流量站 11 处，其中出口 K 断面为全流域控制站。")
para(doc, "（3）测站信息")
para(doc, f"17 处水文测站的基本信息见表 2-1，测站布设位置见图 1。")
rows = []
for r in ST.itertuples():
    g4, g2 = signal(ELEV.get(r.sub, 3000))
    addr = f"玛纳斯县南部山区 {r.sub} 子流域" if r.stype == "雨量站" else f"玛纳斯县南部山区 {r.sub} 子流域"
    ctrl = "—" if pd.isna(r.ctrl_km2) else f"{r.ctrl_km2:.1f}"
    rows.append([r.code, r.name, r.stype, f"{r.lon:.4f}", f"{r.lat:.4f}",
                 f"{ELEV.get(r.sub, 0):.0f}", ctrl, g4, g2])
table(doc, ["编号", "站名", "类型", "经度", "纬度", "海拔/m", "控制面积/km²", "4G", "2G"],
      rows, widths=[1.6, 3.6, 2.3, 1.9, 1.9, 1.5, 2.0, 1.5, 1.3], size=8.5,
      cap="表 2-1  玛纳斯河上游流域水文测站布置表")

para(doc, "另设小型气象站 3 处：出山口气象站（85.788°E，43.446°N，2201 m）、"
          "中山气象站（85.982°E，43.328°N，3343 m）、西支气象站（85.614°E，43.327°N，3617 m），"
          "观测气温、湿度、风向风速与蒸发量。")

figure(doc, os.path.join(IMG, "02_地形晕渲图.jpg"),
       "图 1  玛纳斯河上游流域测站布设图")

heading(doc, "2.3 仪器选型", 2)
para(doc, "流域海拔 2183～5097 m，冬季极端最低气温可达 -35 ℃，河水含沙量 1～3 kg/m³，"
          "3200 m 以上无公网覆盖。仪器选型须同时满足低温、防冰、防泥沙、低功耗与国产化要求，"
          "选型结果见表 2-2。")
table(doc, ["监测项目", "推荐设备", "主要参数", "选型理由"],
      [["水位", "雷达水位计（非接触）", "量程 0～20 m，精度 ±3 mm，-40～+80 ℃",
        "不受泥沙淤积、漂浮物与结冰影响，适合高寒无人值守"],
       ["水位（备份）", "投入式压力水位计", "量程 0～20 m，精度 ±0.1% FS",
        "与雷达式互备，结冰期雷达受干扰时改用"],
       ["雨量", "翻斗式雨量计（带加热）", "分辨率 0.2 mm，-40 ℃ 可加热融雪",
        "满足山区暴雨监测，防承水口结冰"],
       ["流速/流量", "多普勒超声波流速仪（ADCP）", "0.02～10 m/s，±0.5%，含沙 ≤10 kg/m³",
        "对含沙水体适应性强，可测剖面流速"],
       ["流量（备份）", "雷达波流速仪", "0.1～20 m/s，±2%",
        "非接触，洪水期无需人员下水"],
       ["气温/湿度", "温湿度传感器（百叶箱）", "-50～+60 ℃，±0.2 ℃/±3% RH",
        "低温型探头，强制通风避免辐射误差"],
       ["风速风向", "超声波风速风向仪", "0～60 m/s，±0.3 m/s",
        "无转动部件，不会因结冰卡死"],
       ["蒸发", "E601 蒸发器 + 自动补水", "口径 618 mm",
        "与水文规范一致"],
       ["供电", "太阳能板 + 低温锂电池", "100～150 W / 100～150 Ah，-40 ℃ 可放电",
        "无市电，按连续阴雨 15 d 配置"],
       ["通信", "北斗三号短报文 + 4G 模块", "北斗单次 1000 汉字，4G 全网通",
        "无公网区用北斗，有信号区用 4G，双通道互备"],
       ["防雷", "避雷针 + 电源/信号 SPD", "接地电阻 ≤4 Ω",
        "按 GB 50057 执行，山区雷暴多发"]],
      widths=[2.2, 4.2, 4.6, 5.4], size=8.5, cap="表 2-2  仪器选型表")
para(doc, "选型特点：一是低温适应性，雨量计加装加热装置、电池选用低温型磷酸铁锂；"
          "二是防风防冰，风速仪采用无机械转动的超声波式，水位计优先非接触方案；"
          "三是防泥沙，流量测验用 ADCP、水位的雷达式均不与河床泥沙直接作用；"
          "四是国产化，所选设备国内均有成熟产品，单站投资较进口方案降低 40% 以上。")

heading(doc, "2.4 数据采集与传输", 2)
para(doc, "（1）采集方式")
para(doc, "现场采用 Modbus RTU（RS485）总线连接传感器与 RTU，传输距离可达 1200 m，"
          "抗干扰能力强，适合野外多传感器组网；RTU 对外采用 MQTT 协议上传数据，"
          "支持断线重连与主题分发，便于中心站扩展多站并发接收。"
          "无公网覆盖的高海拔站点采用北斗三号短报文作为备份通道，单次可传输 1000 汉字，"
          "满足 5 min 一次的雨量、水位数据上报需求。")
para(doc, "（2）传输链路")
para(doc, "有信号站点：传感器 → RS485 → RTU → 4G/NB-IoT → 公网 → 中心服务器（MQTT Broker）；")
para(doc, "无信号站点：传感器 → RS485 → RTU → 北斗 RDSS → 中心指挥机 → 中心服务器。")
para(doc, "（3）断点续传")
para(doc, "RTU 内置 32 MB 本地存储，网络中断时按时间戳缓存原始数据；"
          "恢复通信后自动补传，中心站按“站点号 + 时间戳”去重入库，保证数据不丢不重。"
          "补传采用指数退避重试，避免瞬时拥塞。")

heading(doc, "2.5 数据存储与管理", 2)
para(doc, "系统采用 PostgreSQL 数据库（含 PostGIS 扩展），表结构按 SL/T 809—2021 设计，"
          "主要数据表见表 2-3。")
table(doc, ["表名", "说明", "关键字段"],
      [["station", "测站档案表", "站码、站名、类型、经纬度、高程、控制面积、建站日期"],
       ["device", "设备档案表", "设备编号、所属站码、型号、安装日期、状态"],
       ["sensor", "传感器表", "传感器编号、设备编号、要素类型、量程、精度、率定系数"],
       ["obs_raw", "原始观测表", "站码、时间戳、要素、观测值、质量标志"],
       ["obs_rain", "雨量整编表", "站码、时段、降水量、时段类型"],
       ["obs_stage", "水位流量表", "站码、时间、水位、流量、断面面积"],
       ["alarm", "告警记录表", "站码、要素、阈值、级别、发生与解除时间"]],
      widths=[2.8, 3.6, 9.8], size=9, cap="表 2-3  主要数据表结构")
para(doc, "数据质量控制包括：① 阈值校验，超出量程的观测值标记为可疑；"
          "② 相邻值校验，与前一时段差值超过限值的标记；"
          "③ 缺测标记，超过 2 个采集周期无数据记为缺测；"
          "④ 人工复核，可疑数据在 Web 端高亮提示，经审核后入库。")

heading(doc, "2.6 Web 展示系统", 2)
para(doc, "Web 端基于浏览器访问，主要功能包括：")
for s in ["（1）流域一张图：DEM 晕渲底图叠加水系、子流域与站点，站点按在线状态着色"
          "（绿色正常、黄色离线、红色告警）；",
          "（2）指标卡片：显示总站点数、在线率、当前水位、最大雨量等今日关键指标；",
          "（3）测站列表：展示站名、位置、类型、仪器清单、安装日期与状态，点击可查看详情；",
          "（4）过程线分析：绘制雨量柱状图、水位历时曲线与流量过程线，支持多站叠加对比；",
          "（5）数据导出：按站点、时间区间、要素类型导出 Excel/CSV；",
          "（6）预警管理：按蓝、黄、橙、红四级展示告警，阈值可配置，保留历史记录。"]:
    para(doc, s, first_indent=True, space_after=2)

# ================================================================ 三、建设意义
heading(doc, "三、建设意义", 1, new_page=True)

heading(doc, "3.1 防洪减灾", 2)
para(doc, "玛纳斯河洪水以夏季暴雨型为主，多发生在 6—8 月，由暴雨与冰雪融水叠加形成，"
          "山区河道比降大、汇流快，一次洪水历时一般 1～3 d。现有站网仅布设于出山口，"
          "对上游山区的降雨分布与洪水形成过程缺乏监测，洪水预报预见期短。"
          "本系统建成后，可将降雨监测点上移至产流区，"
          "使洪水预报预见期延长 2～4 h，为下游人员转移和水库预泄争取宝贵时间。")

heading(doc, "3.2 水资源与灌区管理", 2)
para(doc, "玛纳斯河灌区为全国特大型灌区之一，多年平均径流量 12.58 亿 m³，"
          "径流年内分配高度集中，6—9 月占全年的 70%～75%。"
          "系统可实时掌握上游来水情况，为灌区配水计划编制、"
          "水库蓄放水调度提供数据依据，提高水资源利用效率。")

heading(doc, "3.3 冰川与生态监测", 2)
para(doc, "流域上游分布冰川 800 条、总面积 608.25 km²，是径流最可靠的补给来源。"
          "系统积累的长系列气温、降水与径流资料，可用于分析冰川消融对径流的影响趋势，"
          "为流域生态保护与水资源可持续利用研究提供基础数据。")

heading(doc, "3.4 社会经济效益", 2)
para(doc, "系统建成后，可减少人工巡测频次，降低运行成本；"
          "提高洪水预报精度，减少洪灾损失；"
          "为水利、农业、生态等多部门提供共享数据，"
          "对保障区域供水安全、粮食安全和生态安全具有重要作用。")

# ================================================================ 四、项目区概况
heading(doc, "四、项目区概况", 1, new_page=True)

heading(doc, "4.1 位置", 2)
para(doc, f"项目区位于新疆维吾尔自治区昌吉回族自治州玛纳斯县南部山区，"
          f"南侧与巴音郭楞蒙古自治州和静县接壤。玛纳斯河发源于天山北坡依连哈比尔尕山，"
          f"是准噶尔盆地南缘最大的内陆河，流域总面积约 26500 km²，"
          f"其中红山嘴水文站以上山区 5156 km²，是径流的主要形成区。")
para(doc, f"本系统控制范围为 K 断面以上集水区，地理范围东经 {85.367:.3f}°～{86.262:.3f}°、"
          f"北纬 {43.066:.3f}°～{43.495:.3f}°，流域中心约在东经 {85.839:.3f}°、"
          f"北纬 {43.285:.3f}°，东西宽约 72 km、南北长约 48 km。"
          f"项目区距玛纳斯县城直线约 117 km，距石河子市约 114 km，距乌鲁木齐市约 154 km。")
figure(doc, os.path.join(IMG, "01_流域子流域矢量图.jpg"),
       "图 2  玛纳斯河上游流域范围与子流域划分")

heading(doc, "4.2 水文气象", 2)
para(doc, "（1）水文")
para(doc, "玛纳斯河径流为冰川融水、积雪融水、大气降水与地下水混合补给型。"
          "据《中国冰川目录》，上游共有冰川 800 条，冰川总面积 608.25 km²，"
          "冰川储量 39.06 km³，平均雪线高程 3970 m。"
          "据红山嘴水文站实测资料，多年平均径流量 12.58 亿 m³，"
          "最大年 19.4 亿 m³，最小年 10.5 亿 m³，年际变化较小（Cv≈0.15）。"
          "径流年内分配高度集中，6—9 月约占全年的 70%～75%，7 月最大；"
          "12 月至次年 3 月为枯水期，仅占 8% 左右。")
para(doc, f"流域内河网按 Strahler 法分为 {B['max_order']} 级，河网总长 {B['stream_len_km']:.1f} km，"
          f"河网密度 0.64 km/km²，干流平均比降约 {EX['stem_gradient_permille']:.1f}‰。"
          f"K 断面以上干流长 {B['main_stem_km']:.2f} km，河源位于东经 {B['source_lon']:.3f}°、"
          f"北纬 {B['source_lat']:.3f}°，源头高程约 3930 m，"
          f"至 K 断面（{B['outlet_elev']:.0f} m）落差约 1730 m。"
          f"主流自东南向西北流，依次经过 S5、S4、S3、S1、S6 子流域，"
          f"西部支流 S2 自西向东在出口附近汇入。")
para(doc, "上游支流众多，自西向东主要有花牛沟、韭菜萨依、吉兰德、回回沟、希喀特萨依、"
          "哈熊沟、芦草沟、大白杨沟、小白杨沟、清水河等。")

para(doc, "（2）气象")
para(doc, "流域深居欧亚大陆腹地，属典型温带大陆性干旱气候，光热资源丰富、降水稀少、"
          "蒸发强烈、气温年较差和日较差大；因高差近 2900 m，气候垂直分带十分明显。"
          "平原区多年平均气温 6～7 ℃，最热月 24～26 ℃，最冷月 -17～-19 ℃，"
          "极端最高气温 40 ℃ 以上、最低 -35 ℃ 以下；气温随海拔按约 0.6 ℃/100 m 递减。")
para(doc, "降水随海拔升高而增加：平原区年降水量仅 100～200 mm，山前丘陵区 250～350 mm，"
          "中山带（1500～2500 m）可达 400～600 mm，是降水高值带；3000 m 以上以固态降水为主。"
          "邻近石门子气象站（海拔 1298 m）多年平均降水量 514.3 mm、平均气温 5.4 ℃。"
          "降水年内分配不均，6—8 月占 50%～60%，且多为短历时强暴雨。"
          "流域蒸发强烈，平原区年水面蒸发量 1500～2100 mm，山区约 1361 mm，"
          "产流主要集中在山区。")

heading(doc, "4.3 地形", 2)
para(doc, f"流域地势南高北低，海拔由出口断面的 {B['elev_min']:.0f} m 上升至分水岭的 "
          f"{B['elev_max']:.0f} m，高差 {B['elev_max']-B['elev_min']:.0f} m；"
          f"平均高程 {B['elev_mean']:.1f} m，中位高程 {EX['median_elev']:.1f} m；"
          f"流域平均坡度 {B['slope_mean']:.2f}°，最大坡度 {B['slope_max']:.1f}°。"
          f"海拔 3600 m 以上面积占 {EX['frac_3600']:.1f}%，4000 m 以上占 {EX['frac_4000']:.1f}%。")
b = EX["bands"]
table(doc, ["高程带/m", "面积/km²", "占比/%", "地形特征"],
      [["< 2500", f"{b['0-2500']:.1f}", f"{b['0-2500']/B['area_km2']*100:.1f}", "山前丘陵与河谷，地势相对平缓"],
       ["2500～3000", f"{b['2500-3000']:.1f}", f"{b['2500-3000']/B['area_km2']*100:.1f}", "中低山，草原带"],
       ["3000～3600", f"{b['3000-3600']:.1f}", f"{b['3000-3600']/B['area_km2']*100:.1f}", "中山草甸，降水高值带"],
       ["3600～4200", f"{b['3600-4200']:.1f}", f"{b['3600-4200']/B['area_km2']*100:.1f}", "高山冰雪区，冰川发育"],
       ["> 4200", f"{b['4200-6000']:.1f}", f"{b['4200-6000']/B['area_km2']*100:.1f}", "雪峰与刃脊，常年积雪"]],
      widths=[3.2, 3.2, 2.8, 7.0], size=9.5, cap="表 4-1  流域高程分级统计")
figure(doc, os.path.join(IMG, "03_地形等高线图.jpg"),
       "图 3  流域地形晕渲、等高线与子流域叠加图")

heading(doc, "4.4 地貌", 2)
para(doc, "按成因与形态，流域可划分为三个地貌区：")
para(doc, "（1）高山冰雪作用区（海拔 3600 m 以上）：分布于流域南部与西南部，"
          "冰川、雪蚀洼地、刃脊、角峰发育，基岩裸露，冻融风化强烈，是径流的产流源头区。")
para(doc, "（2）中山构造侵蚀区（海拔 2500～3600 m）：占流域面积一半以上，"
          "河谷呈“V”形，谷坡陡峻、支沟密集，是暴雨洪水的主要形成区。")
para(doc, "（3）中低山—河谷区（海拔 2500 m 以下）：位于流域北部出口一带，"
          "河谷逐渐开阔，堆积物以第四系砂砾石为主，交通与通信条件相对较好。")

heading(doc, "4.5 地质", 2)
para(doc, "流域位于天山造山带北缘、天山北麓山前坳陷带，区域构造线以近东西向为主。"
          "主要断裂自南向北依次为博罗霍洛断裂、精河—阿什里压扭性大断裂、准噶尔南缘断裂、"
          "玛纳斯断裂、霍尔果斯断裂和独山子—安集海断裂，其中玛纳斯断裂控制流域东侧边界，"
          "新生代以来活动强烈。")
para(doc, "流域南部高山区主要出露石炭系中—下统火山岩、凝灰岩及变质砂岩，岩性坚硬、抗风化；"
          "中山区分布二叠系、三叠系砂砾岩与侏罗系含煤地层，软硬相间，易发生滑坡、崩塌；"
          "河谷及山前地带覆盖第四系洪积—冲积砂卵砾石层，是地下水主要赋存介质。"
          "山区地下水以基岩裂隙水和构造裂隙水为主，沿断裂带与河谷排泄补给河水，"
          "是枯水期河道基流的重要来源。")

heading(doc, "4.6 交通", 2)
para(doc, "流域外围交通条件较好，G30 连霍高速、G312 国道及北疆铁路纵贯山前平原，"
          "玛纳斯县城距乌鲁木齐市约 130 km、距石河子市约 20 km；"
          "出山口红山嘴一带有县乡公路与灌区渠系道路相通，可通行中小型车辆。")
para(doc, "山区交通条件差，仅沿玛纳斯河河谷有一条通往肯斯瓦特水利枢纽的简易公路，"
          "路面等级低、弯多坡陡，雨季易受山洪与塌方阻断；"
          "再往上游至河源无成型道路，物资运输需依靠马帮或直升机，"
          "是测站建设与运行维护的主要制约因素。")

heading(doc, "4.7 社会文化经济", 2)
para(doc, "项目区主体位于玛纳斯县境内，源头部分伸入和静县。玛纳斯县隶属昌吉回族自治州，"
          "是古丝绸之路北道的重要驿站，境内有碧玉文化、哈萨克族草原文化等特色人文资源。")
para(doc, "区域属天山北坡经济带核心区，农业以棉花、玉米、小麦为主，"
          "玛纳斯河灌区为全国特大型灌区之一，是国家优质棉基地；"
          "工业以能源、化工、纺织为主。近年在流域内已建成肯斯瓦特水利枢纽及夹河子、"
          "大泉沟、蘑菇湖等平原调节水库，水资源开发利用程度较高。")
para(doc, "随着区域经济社会发展，用水需求持续增长，对水文监测的时效性和覆盖面提出了更高要求，"
          "现有以出山口控制站为主的站网已难以满足洪水预报与精细化配水的需要，"
          "建设水文自动测报系统十分必要。")

doc.save(DOCX)
print("已生成:", DOCX)
