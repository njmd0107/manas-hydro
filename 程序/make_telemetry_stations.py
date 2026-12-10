#!/usr/bin/env python3
"""生成《遥测站点》章节：布置与统计、雨量站、径流站的组成/选型/参数/接口/报文。"""
import os
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "报告书")
FIG = os.path.join(OUT, "图")
DOCX = os.path.join(OUT, "遥测站点.docx")

SONG, HEI, FANG, TIMES = "宋体", "黑体", "仿宋", "Times New Roman"
SIZE_4, SIZE_X4, SIZE_X5 = 14, 12, 9

ELEV_SUB = {"S1": 3343, "S2": 3616, "S3": 3536, "S4": 3455, "S5": 3545, "S6": 2974}
ELEV_CODE = {"SW-01": 2803, "SW-02": 2451, "SZ-01": 2220, "YL-07": 3517,
             "YL-08": 3557, "YL-09": 3348, "QX-01": 2201, "QX-02": 3343, "QX-03": 3617}
ST = pd.read_csv(os.path.join(BASE, "统计表", "stations.csv"))


def elev_of(r):
    return ELEV_CODE.get(r["code"], ELEV_SUB.get(str(r["sub"]).strip(), 3000))


def comm_of(e):
    return "北斗短报文" if e > 3200 else ("4G（弱）+ 北斗" if e > 2500 else "4G")


# ------------------------------------------------------------------ 帧与 CRC
def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def frame(hexstr):
    b = bytes.fromhex(hexstr.replace(" ", ""))
    c = crc16(b)
    return hexstr + f" {c >> 8:02X} {c & 0xFF:02X}"


# ------------------------------------------------------------------ 文档工具
def font(run, cn=SONG, en=TIMES, size=SIZE_X4, bold=False):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    run._element.rPr.rFonts.set(qn("w:eastAsia"), cn)


def _indent(p, chars=2):
    pPr = p._p.get_or_add_pPr()
    ind = pPr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind"); pPr.append(ind)
    ind.set(qn("w:firstLineChars"), str(chars * 100))
    ind.set(qn("w:firstLine"), str(chars * 240))


def _spacing(p, before=None, after=None, line=1.5):
    pPr = p._p.get_or_add_pPr()
    sp = pPr.find(qn("w:spacing"))
    if sp is None:
        sp = OxmlElement("w:spacing"); pPr.append(sp)
    if before is not None:
        sp.set(qn("w:beforeLines"), str(int(before * 100))); sp.set(qn("w:before"), "0")
    if after is not None:
        sp.set(qn("w:afterLines"), str(int(after * 100))); sp.set(qn("w:after"), "0")
    sp.set(qn("w:line"), str(int(line * 240))); sp.set(qn("w:lineRule"), "auto")


def para(doc, text, indent=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    _spacing(p, line=1.5)
    if indent:
        _indent(p, 2)
    font(p.add_run(text), SONG, TIMES, SIZE_X4)
    return p


def heading(doc, text, level=1, new_page=False):
    p = doc.add_paragraph()
    if new_page:
        p.paragraph_format.page_break_before = True
    if level == 1:
        font(p.add_run(text), HEI, TIMES, SIZE_4, bold=True)
        _spacing(p, before=0.5, after=0.5, line=1.5)
    elif level == 2:
        font(p.add_run(text), HEI, TIMES, SIZE_X4, bold=True)
        _spacing(p, before=0.25, after=0, line=1.5)
    else:
        font(p.add_run(text), FANG, TIMES, SIZE_X4, bold=False)
        _spacing(p, before=0, after=0, line=1.5)
    pPr = p._element.get_or_add_pPr()
    ol = OxmlElement("w:outlineLvl"); ol.set(qn("w:val"), str(level - 1)); pPr.append(ol)
    return p


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.0
    font(p.add_run(text), SONG, TIMES, 10.5, bold=True)


def table(doc, header, rows, widths=None, size=SIZE_X5, cap=None, left_cols=0):
    if cap:
        caption(doc, cap)
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    trPr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""
        p = c.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.15
        font(p.add_run(h), SONG, TIMES, SIZE_X5, bold=True)
    for row in rows:
        r_ = t.add_row()
        r_._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for i, v in enumerate(row):
            c = r_.cells[i]; c.text = ""
            p = c.paragraphs[0]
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


def figure(doc, path, cap, width=15.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(path, width=Cm(width))
    caption(doc, cap)


def code(doc, text, size=9):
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


# ------------------------------------------------------------------ 文档
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.top_margin = sec.bottom_margin = Cm(2.5)
sec.left_margin, sec.right_margin = Cm(2.8), Cm(2.4)

st = doc.styles["Normal"]
st.font.name = TIMES
st.font.size = Pt(SIZE_X4)
st._element.rPr.rFonts.set(qn("w:eastAsia"), SONG)

fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
_r = fp.add_run()
_f1 = OxmlElement("w:fldChar"); _f1.set(qn("w:fldCharType"), "begin")
_it = OxmlElement("w:instrText"); _it.set(qn("xml:space"), "preserve"); _it.text = "PAGE"
_f2 = OxmlElement("w:fldChar"); _f2.set(qn("w:fldCharType"), "end")
_r._r.append(_f1); _r._r.append(_it); _r._r.append(_f2)
font(_r, SONG, TIMES, 10.5)

# ================================================================ 1 遥测站点
heading(doc, "1　遥测站点", 1)
para(doc, "遥测站点是水文自动测报系统的感知前端，承担降雨、水位、流量、水质等要素的自动采集与"
          "上送任务。本流域共布设遥测站点 26 处，按监测功能分为雨量站、径流站、水位站、水质站与"
          "气象站五类。其中雨量站数量最多、布设最广，径流站技术最复杂、投资最集中，"
          "本章重点说明站点布置与这两类站点的组成、选型、参数与接口。")

heading(doc, "1.1　遥测站点布置", 2)
heading(doc, "1.1.1　布置原则", 3)
para(doc, "站点布置遵循“控制产流、控制汇流、控制出口”的思路。雨量站按子流域布设，每个子流域"
          "至少 1 处，控制该片区的降雨输入；干流按控制节点分段设站，每隔约 12 km 一处；"
          "支流在汇入干流前设控制站，与汇合后的干流站配对，两站相减即可求得区间产流量；"
          "出口 K 断面设总控制站，作为精度检验与调度决策的依据。此外在高海拔暴雨中心增设"
          "雨量站 3 处，弥补原布设在子流域中心的站点对山区暴雨捕捉不足的问题。")
heading(doc, "1.1.2　布置图", 3)
para(doc, "全流域 26 个遥测站点的空间分布见图 1-1。底图为 30 m 分辨率 DEM 地形晕渲，"
          "叠加水系、子流域界线与站点位置，站点按类型用不同符号表示，并标注站码。")
figure(doc, os.path.join(FIG, "图2-1_站点分布图_DEM晕渲.png"),
       "图 1-1　玛纳斯河上游流域遥测站点布置图", width=15.5)

heading(doc, "1.1.3　站点统计", 3)
para(doc, "按站类统计见表 1-1。雨量站 9 处、径流站 11 处（支流入口 5 处、干流控制 6 处）、"
          "水位站 2 处、水质站 1 处、气象站 3 处。逐站清单见表 1-2，含站码、站名、类型、"
          "经纬度、海拔、控制面积与通信方式。")
table(doc, ["站类", "数量", "布设位置", "主要监测要素"],
      [["雨量站", "9 处", "子流域中心 6 处 + 山区暴雨中心 3 处", "累积雨量、降雨强度"],
       ["径流站（支流）", "5 处", "支流汇口上游约 700 m", "水位、流速、流量"],
       ["径流站（干流控制）", "6 处", "汇口下游约 700 m，含出口断面", "水位、流速、流量、水温"],
       ["水位站", "2 处", "干流中游、下游各 1 处", "水位、水温"],
       ["水质站", "1 处", "K 断面出口", "pH、溶解氧、高锰酸盐指数、氨氮"],
       ["气象站", "3 处", "出山口、中山、西支", "气温、湿度、风速、气压、能见度、降水"],
       ["合计", "26 处", "—", "—"]],
      widths=[3.4, 2.0, 6.4, 6.0], cap="表 1-1　遥测站点分类统计", left_cols=2)

rows = []
for i, r in ST.iterrows():
    e = elev_of(r)
    ctrl = "—" if pd.isna(r["ctrl_km2"]) else f"{r['ctrl_km2']:.1f}"
    rows.append([i + 1, r["code"], r["name"], r["stype"], f"{r['lon']:.4f}",
                 f"{r['lat']:.4f}", f"{e:.0f}", ctrl, comm_of(e)])
table(doc, ["序号", "站码", "站名", "类型", "经度/°E", "纬度/°N", "海拔/m",
            "控制面积/km²", "通信方式"],
      rows, widths=[1.0, 1.7, 3.9, 2.0, 1.8, 1.8, 1.4, 1.8, 2.2], size=8.2,
      cap="表 1-2　遥测站点清单", left_cols=2)

# ================================================================ 1.2 雨量站
heading(doc, "1.2　雨量站", 2)
heading(doc, "1.2.1　站点组成", 3)
para(doc, "雨量站由传感器、采集终端、供电、通信、支撑防护五部分组成，整体为一体化立杆式结构，"
          "安装示意见图 1-2。传感器为翻斗式雨量计，安装在立杆顶部 1.2 m 高的承台上，"
          "承水口水平、四周无遮挡；采集终端与蓄电池装在杆体中部的防水机箱内；"
          "太阳能板朝向正南、倾角 45°，架在杆体上部；通信天线与北斗终端装于杆顶；"
          "杆顶设避雷针，接地体埋深 2.5 m。")
figure(doc, os.path.join(FIG, "图3-3_雨量站安装示意.png"),
       "图 1-2　雨量站组成与安装示意图", width=13.5)
para(doc, "各组成部分的功能如下：翻斗式雨量计将降雨量转换为脉冲信号，每翻一斗对应 0.2 mm 降水；"
          "采集终端（RTU）负责计数、计时、组帧与本地存储；供电部分由太阳能板与低温锂电池组成，"
          "保证连续阴雨 15 d 不断电；通信部分由 4G 模块与北斗短报文终端构成双通道；"
          "支撑防护部分包括立杆、基础、机箱、避雷与围栏，保证设备在 -35 ℃ 与大风条件下正常工作。")

heading(doc, "1.2.2　设备选型", 3)
para(doc, "雨量计选用翻斗式而非称重式或虹吸式，原因是翻斗式结构简单、功耗低、成本约为称重式的"
          "三分之一，且已有成熟的 0.2 mm 分辨率产品；其缺点是固态降水测量误差较大，"
          "因此加装加热装置，在 -2 ℃ 以下自动融雪，解决冬季观测问题。采集终端选用低功耗 RTU，"
          "休眠电流小于 1 mA，支持 Modbus RTU 主机模式与 32 MB 本地存储，满足断点续传需要。"
          "供电按 100 W 太阳能板配 100 Ah 低温磷酸铁锂电池配置，-40 ℃ 仍可放出 70% 以上容量。"
          "通信选用 4G 全网通模块加北斗三号短报文终端，二者互为备份。")
para(doc, "所有设备均要求工作温度覆盖 -40～+70 ℃、防护等级不低于 IP66，并在满足精度的前提下"
          "优先选用国产设备，单站设备投资控制在 8 万元以内。")

heading(doc, "1.2.3　设备参数列表", 3)
para(doc, "雨量站设备配置与主要技术参数见表 1-3。")
table(doc, ["序号", "设备名称", "型式 / 规格", "主要技术参数", "数量"],
      [["1", "翻斗式雨量计", "翻斗式，带加热", "承水口径 200 mm；分辨率 0.2 mm；测量范围 0～4 mm/min；"
        "精度 ±2%；工作温度 -40～+60 ℃；输出脉冲（干簧管）", "1 台"],
       ["2", "数据采集终端", "低功耗 RTU", "8 路 DI、4 路 AI、2 路 RS485；Modbus RTU 主机；"
        "本地存储 32 MB；休眠电流 <1 mA；DC 12 V 供电", "1 台"],
       ["3", "太阳能电池板", "单晶硅，100 W", "峰值功率 100 W；开路电压 21 V；尺寸 1000×670 mm", "1 块"],
       ["4", "低温锂电池", "磷酸铁锂，12 V/100 Ah", "标称 12.8 V；-40 ℃ 放电容量 ≥70%；带 BMS 保护", "1 组"],
       ["5", "4G 通信模块", "4G 全网通模块", "支持移动/联通/电信；MQTT 协议；功耗 <2 W", "1 只"],
       ["6", "北斗短报文终端", "北斗三号短报文终端", "单次 1000 汉字；定位精度 10 m；功耗 <3 W", "1 套"],
       ["7", "充电控制器", "MPPT 充电控制器", "输入 12～24 V；效率 ≥95%；带过充过放保护", "1 只"],
       ["8", "避雷针与接地", "镀锌圆钢", "针高 1.2 m；接地电阻 ≤4 Ω；保护角 ≤45°", "1 套"],
       ["9", "立杆与基础", "热镀锌钢管", "杆高 4 m；壁厚 4 mm；混凝土基础 0.8 m³", "1 套"],
       ["10", "设备机箱", "不锈钢，IP66", "尺寸 400×300×200 mm；带保温层与温控", "1 只"]],
      widths=[1.2, 3.2, 3.4, 7.0, 1.4], size=8.2,
      cap="表 1-3　雨量站设备参数列表", left_cols=3)

heading(doc, "1.2.4　接口", 3)
para(doc, "雨量站内部与外部接口共四类。传感器与 RTU 之间为脉冲接口，干簧管每翻斗一次输出一个"
          "宽度约 50 ms 的低电平脉冲，RTU 以中断方式计数，同时并联一路 RS485 备用，"
          "供带数字输出的雨量计使用。RTU 与通信模块之间为标准 RS232/RS485 串口，波特率 9600、"
          "8 位数据位、1 位停止位、无校验。RTU 对外提供 DC 12 V 供电接口与 USB 调试接口，"
          "现场可用笔记本读取历史数据。与中心站之间为无线接口，有公网时走 4G 的 MQTT，"
          "无公网时走北斗短报文。")
para(doc, "协议上，现场总线采用 Modbus RTU，功能码 0x03（读保持寄存器）；上送采用 MQTT，"
          "主题为 manas/station/{站码}/data，载荷为 JSON。北斗短报文采用自定义文本帧，"
          "字段间以英文逗号分隔，帧尾加校验和。")

heading(doc, "1.2.5　报文格式示例", 3)
para(doc, "（1）Modbus RTU 请求帧。RTU 读取雨量计 2 个保持寄存器（累计雨量、时段雨量），"
          "站址 01，起始地址 0x0000，数量 2，CRC16 校验：")
code(doc, frame("01 03 00 00 00 02"))
code(doc, """字段说明：
  01     站址（从站地址）
  03     功能码（读保持寄存器）
  00 00  起始寄存器地址
  00 02  寄存器数量 = 2
  XX XX  CRC16 校验（低字节在前）""")
para(doc, "（2）Modbus RTU 响应帧。返回 4 个字节数据：累计雨量 0x000E（14，即 1.4 mm）、"
          "时段雨量 0x0002（2，即 0.2 mm）：")
_f = frame("01 03 04 00 0E 00 02").split()
code(doc, " ".join(_f))
code(doc, """字段说明：
  01        站址
  03        功能码
  04        数据字节数
  00 0E     累计雨量 14 → 1.4 mm（分辨率 0.1 mm）
  00 02     时段雨量 2  → 0.2 mm
  XX XX     CRC16 校验""")
para(doc, "（3）MQTT 上送报文（JSON）。RTU 每 5 min 向中心站发布一次，载荷示例：")
code(doc, """主题：manas/station/YL-01/data

{
  "sid": "YL-01",                 // 站码
  "ts":  "2026-12-03 20:00",      // 观测时间
  "rain": 1.4,                    // 累计雨量 mm
  "rain_int": 0.2,                // 时段雨量 mm
  "volt": 12.6,                   // 电池电压 V
  "q": 0,                         // 质量标志：0 正常
  "crc": "311A"                   // 数据帧校验和
}""")
para(doc, "（4）北斗短报文格式。无公网站点按文本帧发送，字符集为 GB2312，"
          "字段顺序为站类、站码、时间、要素值、电压、校验：")
code(doc, "$YL,YL-08,202612032000,RN=0.0,RI=0.0,V=12.4,Q=0*3F")
para(doc, "其中 $YL 表示雨量站帧头，RN 为累计雨量、RI 为时段雨量、V 为电压、Q 为质量标志，"
          "*3F 为异或校验和。单帧长度不足 60 字节，满足北斗单次 1000 汉字的容量限制。")

# ================================================================ 1.3 径流站
heading(doc, "1.3　径流站", 2)
heading(doc, "1.3.1　站点组成", 3)
para(doc, "径流站承担水位、流速、流量、水温的监测任务，由断面设施、水位观测设备、流量测验设备、"
          "采集终端、供电通信与防护设施六部分组成，布置示意见图 1-3。断面设施包括测流缆道、"
          "水尺与护岸；水位观测采用雷达水位计（非接触）为主、压力式水位计为备；"
          "流量测验采用 ADCP 多普勒流速仪，配雷达波流速仪作为洪水期备用的非接触手段；"
          "采集终端、供电与通信部分与雨量站类似，但容量按 150 W/150 Ah 配置。")
figure(doc, os.path.join(FIG, "图3-4_水位站安装示意.png"),
       "图 1-3　径流站组成与断面布置示意图", width=13.5)
para(doc, "与雨量站不同，径流站的核心是断面。断面选在河道顺直、水流平稳、无回流与冲淤剧变的位置，"
          "并在断面上固定测流垂线与水位观测点，保证历年数据可比。支流站与干流站成对布设，"
          "上游站测支流来水、下游站测汇合后总量，两站相减即为区间产流量。")

heading(doc, "1.3.2　设备选型", 3)
para(doc, "水位观测选用雷达水位计而非浮子式或投入式，原因是雷达式非接触测量，不受泥沙淤积、"
          "漂浮物撞击和冬季结冰影响，特别适合本流域含沙量 1～3 kg/m³、冬季 -35 ℃ 的条件；"
          "同时配置投入式压力水位计作为备份，两者数据互为校核，任一路故障不影响观测。")
para(doc, "流量测验选用 ADCP 多普勒流速仪，其原理决定了对含沙水体适应性强，可测垂线流速分布，"
          "一次走航即可得到断面流量；洪水期人员下水风险大，另配雷达波流速仪，"
          "在桥上或岸坡非接触测表面流速，再换算平均流速。断面设简易缆道，"
          "既用于 ADCP 走航，也便于汛期悬索测流。所有设备同样要求 -40 ℃ 可用、IP66 防护，"
          "并优先国产。")

heading(doc, "1.3.3　设备参数列表", 3)
para(doc, "径流站设备配置与主要技术参数见表 1-4。")
table(doc, ["序号", "设备名称", "型式 / 规格", "主要技术参数", "数量"],
      [["1", "雷达水位计", "非接触雷达式", "量程 0～20 m；精度 ±3 mm；波束角 6°；"
        "工作温度 -40～+80 ℃；输出 RS485/Modbus", "1 台"],
       ["2", "压力式水位计", "投入式（备份）", "量程 0～20 m；精度 ±0.1% FS；钛合金膜片；"
        "输出 4～20 mA / RS485", "1 台"],
       ["3", "ADCP 流速仪", "走航式 ADCP", "测速 0.02～10 m/s；精度 ±0.5%；含沙量适应 ≤10 kg/m³；"
        "测深 0.2～30 m", "1 台"],
       ["4", "雷达波流速仪", "非接触式（备用）", "测速 0.1～20 m/s；精度 ±2%；非接触，测距 0～30 m", "1 台"],
       ["5", "水温传感器", "铂电阻 Pt1000", "量程 -50～+60 ℃；精度 ±0.2 ℃；不锈钢封装", "1 支"],
       ["6", "数据采集终端", "低功耗 RTU", "同雨量站；增加 2 路模拟量输入", "1 台"],
       ["7", "太阳能电池板", "单晶硅，150 W", "峰值功率 150 W；尺寸 1480×670 mm", "1 块"],
       ["8", "低温锂电池", "磷酸铁锂，12 V/150 Ah", "-40 ℃ 放电容量 ≥70%；带 BMS", "1 组"],
       ["9", "测流缆道", "镀锌钢丝绳", "跨度 30～60 m；承载 200 kg；配手动绞车", "1 套"],
       ["10", "水尺", "搪瓷水尺", "长 2 m；分度 1 cm；不锈钢支架", "1 组"],
       ["11", "避雷与接地", "镀锌圆钢", "针高 1.5 m；接地电阻 ≤4 Ω", "1 套"]],
      widths=[1.2, 3.2, 3.4, 7.0, 1.4], size=8.2,
      cap="表 1-4　径流站设备参数列表", left_cols=3)

heading(doc, "1.3.4　接口", 3)
para(doc, "径流站接口比雨量站多。水位计与 RTU 之间采用 RS485/Modbus RTU，雷达水位计与压力式"
          "水位计分别占用不同从站地址（01、02），RTU 轮询读取；压力式水位计另保留 4～20 mA "
          "模拟输出，作为备用通道。ADCP 与 RTU（或现场笔记本）之间为 RS232 串口，"
          "测验时通过蓝牙或串口线读取剖面数据，测验成果以文件形式导入中心站。"
          "水温传感器为 PT1000 铂电阻，经 RTU 的模拟量通道采集。")
para(doc, "对外通信与雨量站一致：有公网用 4G/MQTT，无公网用北斗短报文。由于径流站数据量较大"
          "（水位、流量、水温、电压等），MQTT 载荷按 JSON 组织，北斗帧按定长字段压缩，"
          "一帧即可发完。")

heading(doc, "1.3.5　报文格式示例", 3)
para(doc, "（1）Modbus RTU 请求帧。RTU 读取径流站 3 个保持寄存器（水位、流量、水温），"
          "站址 01，起始地址 0x0000，数量 3：")
_f = frame("01 03 00 00 00 03").split()
code(doc, " ".join(_f))
para(doc, "（2）Modbus RTU 响应帧。返回 6 个字节：水位 0x004C（76，即 0.76 m）、"
          "流量 0x0246（582，即 5.82 m³/s）、水温 0xFF9C（-100，即 -1.0 ℃，负数用补码）：")
_f = frame("01 03 06 00 4C 02 46 FF 9C").split()
code(doc, " ".join(_f))
code(doc, """字段说明：
  01        站址
  03        功能码
  06        数据字节数
  00 4C     水位 76  → 0.76 m（分辨率 0.01 m）
  02 46     流量 582 → 5.82 m³/s（分辨率 0.01）
  FF 9C     水温 -100 → -1.0 ℃（有符号补码）
  XX XX     CRC16 校验""")
para(doc, "（3）MQTT 上送报文（JSON）。径流站每 5 min 上报一次，示例：")
code(doc, """主题：manas/station/DL-01/data

{
  "sid":  "DL-01",
  "ts":   "2026-12-03 20:00",
  "stage": 0.76,          // 水位 m
  "flow":  5.82,          // 流量 m³/s
  "wtemp": -1.0,          // 水温 ℃
  "volt":  12.4,          // 电压 V
  "q":     0,
  "crc":   "4F91"
}""")
para(doc, "（4）北斗短报文格式。字段压缩为定长，一站一帧：")
code(doc, "$DL,DL-01,202612032000,S=0.76,Q=5.82,T=-1.0,V=12.4,F=0*7A")
para(doc, "其中 $DL 为径流站帧头，S 为水位、Q 为流量、T 为水温、V 为电压、F 为质量标志，"
          "*7A 为异或校验和。当水位或流量超出量程、或数据校验失败时，F 置为 1，中心站据此标记异常。")

doc.save(DOCX)
print("已生成:", DOCX)
