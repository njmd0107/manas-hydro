#!/usr/bin/env python3
"""生成《玛纳斯河流域水文自动测报系统 报告书》——无目录、无投资估算、精简版"""
import os, json
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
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


def para(doc, text, size=12, indent=True, after=6, line=1.5,
         align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(0); pf.space_after = Pt(after); pf.line_spacing = line
    if indent:
        pf.first_line_indent = Pt(size * 2)
    font(p.add_run(text), SONG, TIMES, size)
    return p


def heading(doc, text, level=1, new_page=False):
    sizes = {1: 16, 2: 13.5}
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


def table(doc, header, rows, widths=None, size=9.5, cap=None, left_cols=0):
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
    for row in rows:
        r_ = t.add_row()
        trPr = r_._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        for i, v in enumerate(row):
            cell = r_.cells[i]; cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if i < left_cols else WD_ALIGN_PARAGRAPH.CENTER
            font(p.add_run(str(v)), SONG, TIMES, size)
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows:
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figure(doc, path, cap, width=14.5):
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


doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.top_margin = sec.bottom_margin = Cm(2.2)
sec.left_margin, sec.right_margin = Cm(2.9), Cm(2.3)

style = doc.styles["Normal"]
style.font.name = TIMES
style.font.size = Pt(12)
style._element.rPr.rFonts.set(qn("w:eastAsia"), SONG)

fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
_r = fp.add_run()
_f1 = OxmlElement("w:fldChar"); _f1.set(qn("w:fldCharType"), "begin")
_it = OxmlElement("w:instrText"); _it.set(qn("xml:space"), "preserve"); _it.text = "PAGE"
_f2 = OxmlElement("w:fldChar"); _f2.set(qn("w:fldCharType"), "end")
_r._r.append(_f1); _r._r.append(_it); _r._r.append(_f2)
font(_r, SONG, TIMES, 10.5)

# ================================================================ 封面（复用课设计算书封面）
import copy
from docx import Document as _Doc

_cover_doc = _Doc("/Users/najmidin/Desktop/灌排课设计算书.docx")
_body = _cover_doc.element.body
_children = list(_body)
_title_p = None
_tbl = None
for el in _children:
    if el.tag == qn("w:p") and _title_p is None:
        txt = "".join(el.itertext())
        if "水文自动测报系统课程设计" in txt:
            _title_p = el
    if el.tag == qn("w:tbl") and _tbl is None:
        _tbl = el

_sectPr = doc.element.body.find(qn("w:sectPr"))
for _el in (_title_p, _tbl):
    _sectPr.addprevious(copy.deepcopy(_el))

# 日期改成 2026 年 12 月
_last_tbl = doc.tables[0]
for _row in _last_tbl.rows:
    for _cell in _row.cells:
        for _p in _cell.paragraphs:
            if "2026 年 12 月 1 日" in _p.text:
                for _r in _p.runs:
                    _r.text = ""
                _p.runs[0].text = "2026 年 12 月"

# ================================================================ 一、项目概况
heading(doc, "一、项目概况", 1, new_page=True)

heading(doc, "1.1 项目名称与建设性质", 2)
para(doc, "项目名称为玛纳斯河流域水文自动测报系统，性质为新建。")
para(doc, "玛纳斯河是准噶尔盆地南缘最大的内陆河，出山口以上山区是径流的主要形成区。"
          "目前流域内的水文站基本都设在出山口一带，往上游走就没有观测点了，"
          "降雨落在哪条沟、洪水先从哪条支流起来，实际上是掌握不了的。"
          "本次设计把测站往山区里布，就是为了让降雨和洪水的过程能够被实际测到。")
para(doc, "系统的底图用 30 m 分辨率的 DEM。流域边界、子流域、河网、坡度这些基础数据，"
          "都是从 DEM 上算出来的，测站位置也因此有了统一的空间依据，"
          "不像以前那样凭经验在图上点。")


heading(doc, "1.2 建设地点与范围", 2)
para(doc, f"建设地点在新疆昌吉回族自治州玛纳斯县南部山区，南边接着和静县。"
          f"控制范围取玛纳斯河干流 K 断面以上的集水区，"
          f"东经 {85.367:.3f}°～{86.262:.3f}°、北纬 {43.066:.3f}°～{43.495:.3f}°，"
          f"算下来面积 {B['area_km2']:.2f} km²。")
para(doc, f"K 断面选在东经 {B['outlet_lon']:.3f}°、北纬 {B['outlet_lat']:.3f}°，"
          f"河底高程约 {B['outlet_elev']:.0f} m。这个位置正好在一条主要支流汇口的下游，"
          f"上游来水能基本收齐，断面也比较规整，适合设控制站。")


heading(doc, "1.3 建设规模", 2)
para(doc, f"全流域布设水文测站 17 处。雨量站 6 处，一个子流域一个；"
          f"流量站 11 处，其中汇水前 5 处、汇水后 6 处，"
          f"最下游的 K 断面作为全流域控制站。另外在出山口、中山、西支各建小型气象站 1 处，"
          f"共 3 处，与就近的雨量站或流量站合建，不单独占地。")
para(doc, f"按这个布法，雨量站网密度大概 {B['area_km2']/6:.0f} km²/站。"
          f"山区中小流域一般要求 300～500 km²/站，这个密度是够的。"
          f"配套还要建中心站 1 处，负责数据接收、处理和发布，"
          f"以及相应的通信、太阳能供电和防雷设施。")


# ================================================================ 二、建设目标、内容
heading(doc, "二、建设目标、内容", 1, new_page=True)

heading(doc, "2.1 建设目标", 2)
para(doc, "建成以后，K 断面以上流域的雨量、水位、流量和气象要素都应当能自动采集、"
          "实时传回中心站，并且以规范的格式存下来、在网页上看得见。"
          "概括起来就是三个环节：测得着、传得回、用得上。")
para(doc, "具体的指标，参照同类系统的通行做法，定这么几条：")
para(doc, "测站到报率不低于 95%，数据完整率不低于 90%；雨量分辨率 0.2 mm，"
          "水位精度 ±3 mm，流量测验误差控制在 ±5% 以内；"
          "采集间隔 5 min，中心站接收延迟不超过 1 min；"
          "单站断电后能撑 15 d 以上，系统连续无故障运行不少于 180 d。"
          "洪水预报的预见期，希望比现在延长 2～4 h。")


heading(doc, "2.2 水文站网规划", 2)
para(doc, "布站的基本思路是分区控制。先用 DEM 把流域切成 6 个子流域，"
          "每个子流域放一个雨量站，这样每一片的降雨输入都能单独掌握。"
          "流量站放在子流域出口的汇水节点上，位置取在汇口上游和下游各 700 m 左右，"
          "上游那个叫汇水前站，测的是支流自己来的水；下游那个叫汇水后站，测的是汇合以后的总量。"
          "两个一对，就能把这一段的区间产流反推出来。")
para(doc, f"17 处测站的位置和基本参数见表 2-1。表里的控制面积是从 DEM 汇流累积上直接读的，"
          f"不是估的。4G、2G 两列按海拔给了通信条件，"
          f"实际查勘时还要以现场实测信号为准。")
rows = []
for r in ST.itertuples():
    g4, g2 = signal(ELEV.get(r.sub, 3000))
    ctrl = "—" if pd.isna(r.ctrl_km2) else f"{r.ctrl_km2:.1f}"
    rows.append([r.code, r.name, r.stype, f"{r.lon:.4f}", f"{r.lat:.4f}",
                 f"{ELEV.get(r.sub, 0):.0f}", ctrl, g4, g2])
table(doc, ["编号", "站名", "类型", "经度", "纬度", "海拔/m", "控制面积/km²", "4G", "2G"],
      rows, widths=[1.6, 3.6, 2.3, 1.9, 1.9, 1.5, 2.0, 1.5, 1.3], size=8.5,
      cap="表 2-1  玛纳斯河上游流域水文测站布置表")

para(doc, "三个气象站分别放在出山口（85.788°E，43.446°N，2201 m）、"
          "中山（85.982°E，43.328°N，3343 m）和西支（85.614°E，43.327°N，3617 m）。"
          "选这三个高度，是想让气温、湿度和风的数据能覆盖河谷、中山和高山三个层次。"
          "站点的平面位置见图 1。")
figure(doc, os.path.join(IMG, "02_地形晕渲图.jpg"),
       "图 1  玛纳斯河上游流域测站布设图")


heading(doc, "2.3 仪器选型", 2)
para(doc, "本区的自然条件对设备要求较高。海拔从 2183 m 到 5097 m，"
          "冬天最低能到 -35 ℃，河水含沙量 1～3 kg/m³，3200 m 以上没有手机信号。"
          "选设备的时候，低温和防冰是头一条，泥沙和功耗其次。")
table(doc, ["监测项目", "选用设备", "主要参数", "主要考虑"],
      [["水位", "雷达水位计", "0～20 m，±3 mm，-40～+80 ℃", "非接触，不怕淤积和结冰"],
       ["水位（备份）", "压力式水位计", "0～20 m，±0.1% FS", "结冰期雷达受干扰时顶上"],
       ["雨量", "翻斗式雨量计（带加热）", "0.2 mm，-40 ℃ 可融雪", "防承水口封冻"],
       ["流量", "ADCP 多普勒流速仪", "0.02～10 m/s，±0.5%，含沙 ≤10 kg/m³", "含沙水体也能测"],
       ["流量（备份）", "雷达波流速仪", "0.1～20 m/s，±2%", "洪水期不用人下水"],
       ["气象", "温湿度 + 超声波风速仪", "-50～+60 ℃，0～60 m/s", "无转动件，不会冻住"],
       ["供电", "太阳能 + 低温锂电池", "100～150 W / 100～150 Ah", "无市电，按阴雨 15 d 配"],
       ["通信", "北斗短报文 + 4G", "北斗单次 1000 汉字", "无信号区靠北斗"]],
      widths=[2.4, 4.4, 4.8, 4.0], size=9, cap="表 2-2  主要仪器选型表")
para(doc, "设备基本都是国产的。雷达水位计、翻斗雨量计和 ADCP 国内都有成熟产品，"
          "价格比进口低三到五成，备件也快。整套下来单站设备费大致在 3～5 万元这个量级。")


heading(doc, "2.4 数据采集与传输", 2)
para(doc, "站点内部用 RS485 总线，走 Modbus RTU 协议，把水位计、雨量计接到 RTU 上。"
          "这条总线在野外比较耐用，几百米距离没有问题，一台 RTU 带几个传感器也方便。")
para(doc, "往外传分两种情况。有信号的站用 4G，RTU 把数据打包成 MQTT 消息发到中心站的 Broker 上，"
          "中心站按主题订阅，多站同时上报也不冲突。3200 m 以上没信号的站走北斗三号短报文，"
          "一次能发 1000 个汉字，5 min 一条数据完全够用。"
          "两条通道互为备份，哪条通就走哪条。")
para(doc, "山区通信中断是常事，所以 RTU 里留了 32 MB 本地存储。"
          "断网的时候数据先在本地按时标存着，网一通就补传，"
          "中心站按“站号加时间戳”去重，重复的丢掉，缺的补上。"
          "补传用退避重试，不会出现集中重传、拥塞服务器的情况。")


heading(doc, "2.5 数据存储与管理", 2)
para(doc, "数据库用 PostgreSQL，加装 PostGIS 扩展存站点坐标。表结构参照 SL/T 809—2021 来设计，"
          "主要几张表见表 2-3。")
table(doc, ["表名", "用途", "主要字段"],
      [["station", "测站档案", "站码、站名、类型、经纬度、高程、控制面积"],
       ["device", "设备档案", "设备编号、所属站码、型号、安装日期、状态"],
       ["sensor", "传感器", "传感器编号、要素类型、量程、精度、率定系数"],
       ["obs_raw", "原始观测", "站码、时间戳、要素、观测值、质量标志"],
       ["obs_rain", "雨量整编", "站码、时段、降水量、时段类型"],
       ["obs_stage", "水位流量", "站码、时间、水位、流量、断面面积"],
       ["alarm", "告警记录", "站码、要素、阈值、级别、发生与解除时间"]],
      widths=[2.6, 3.2, 10.0], size=9, cap="表 2-3  主要数据表")
para(doc, "入库前要做质控。超量程的直接标可疑；跟前一个时段比，跳得太离谱的也标出来；"
          "超过两个采集周期没数据的记缺测。这些标记在网页上会高亮，"
          "由人复核以后再决定要不要入库，不让人工和自动的数据混在一起。")


heading(doc, "2.6 Web 展示系统", 2)
para(doc, "网页端主要给值班人员用，打开就是流域一张图，"
          "底图是 DEM 晕渲，上面叠水系、子流域和站点。站点按状态上色，"
          "绿色是在线，黄色离线，红色告警，可以直接看出哪一片出现了问题。")
para(doc, "图上面是几个卡片，显示总站数、在线率、当前水位和当日最大雨量。"
          "往下是测站列表，点开某一站能看它的仪器清单和安装日期。"
          "再往下是过程线，雨量画柱状图，水位和流量画曲线，几个站可以叠在一起比。"
          "数据可以按站点、时段、要素导出成 Excel 或者 CSV。"
          "告警单独一个页面，按蓝黄橙红四级排，阈值在后台能改。")


# ================================================================ 三、建设意义
heading(doc, "三、建设意义", 1, new_page=True)

heading(doc, "3.1 防洪减灾", 2)
para(doc, "玛纳斯河的洪水集中在 6 到 8 月，多是暴雨叠加冰雪融水形成的。"
          "山区坡陡、沟短，雨一下，水很快就下来了，从降雨到洪峰往往只有几个小时。"
          "现在站都在出山口，等测到洪峰，洪水已经到达断面，下游基本没有准备时间。"
          "站往山里挪以后，雨落在哪片、哪条沟先涨，能提前看到，预报的预见期能多出两三个小时，"
          "这段时间对组织人员转移和水库预泄是比较实在的。")

heading(doc, "3.2 水资源与灌区管理", 2)
para(doc, "玛纳斯河灌区是全国特大型灌区之一。红山嘴多年平均径流量 12.58 亿 m³，"
          "但年内分配很集中，6 到 9 月占了七成以上，其余月份水很紧。"
          "上游来水实时掌握以后，灌区配水计划可以跟着实际情况调，"
          "不用再按月初的估算一路排到底，水的利用率能提一些。")

heading(doc, "3.3 冰川与生态监测", 2)
para(doc, "流域里有冰川 800 条，面积 608.25 km²，这是径流最稳定的来源。"
          "冰川消融和气温关系很直接，系统长期积累的气温、降水和径流资料，"
          "可以用来分析这些年冰川补给到底在增强还是减弱，"
          "对判断流域水资源的长期趋势有用。")

heading(doc, "3.4 社会经济效益", 2)
para(doc, "系统上了以后，人工巡测的频次可以降下来，运维成本跟着降。"
          "洪水预报准了，灾害损失自然少。数据还能同时给水利、农业、生态几个部门用，"
          "避免各建各的站，重复投资。")

# ================================================================ 四、项目区概况
heading(doc, "四、项目区概况", 1, new_page=True)

heading(doc, "4.1 位置", 2)
para(doc, "项目区在玛纳斯县南部山区。玛纳斯河发源于天山北坡的依连哈比尔尕山，"
          "整个流域面积约 26500 km²，其中红山嘴水文站以上 5156 km²，"
          "是产流最集中的一块。")
para(doc, f"本次设计的范围是 K 断面以上，面积 {B['area_km2']:.2f} km²，"
          f"东西宽约 72 km，南北长约 48 km，流域中心大致在 85.839°E、43.285°N。"
          f"距玛纳斯县城直线 117 km，距石河子 114 km，距乌鲁木齐 154 km。")
figure(doc, os.path.join(IMG, "01_流域子流域矢量图.jpg"),
       "图 2  玛纳斯河上游流域范围与子流域划分")

heading(doc, "4.2 水文气象", 2)
para(doc, "玛纳斯河的水来自四部分：冰川融水、积雪融水、降雨和地下水。"
          "冰川这块最稳，800 条冰川、608.25 km²、储量 39.06 km³，雪线在 3970 m 左右。"
          "红山嘴站实测多年平均径流 12.58 亿 m³，最大年 19.4 亿、最小年 10.5 亿，"
          "年际变化不算大，Cv 大概 0.15，这跟冰川的调节作用有关。")
para(doc, f"径流的年内分配很不均匀。6 到 9 月占七成以上，7 月最多；"
          f"12 月到次年 3 月是枯水期，只有 8% 左右。"
          f"流域河网按 Strahler 分级到 {B['max_order']} 级，总长 {B['stream_len_km']:.1f} km，"
          f"密度 0.64 km/km²，干流平均比降约 {EX['stem_gradient_permille']:.1f}‰。"
          f"K 断面以上干流长 {B['main_stem_km']:.2f} km，"
          f"源头在 86.266°E、43.132°N，高程约 3930 m，到断面落差大概 1730 m。")
para(doc, "主流自东南往西北走，依次穿过 S5、S4、S3、S1、S6 几个子流域，"
          "西部那条 S2 是从西往东流，在出口附近才汇进来。"
          "上游的支流从西向东有花牛沟、韭菜萨依、吉兰德、回回沟、希喀特萨依、"
          "哈熊沟、芦草沟、大白杨沟、小白杨沟、清水河等。")
para(doc, "气候属温带大陆性干旱型，光热足、雨少、蒸发强，气温年较差和日较差都大。"
          "平原区年均气温 6～7 ℃，7 月 24～26 ℃，1 月 -17～-19 ℃，"
          "极端最低能到 -35 ℃ 以下。气温随高度递减，每 100 m 大约降 0.6 ℃，"
          "山区年均气温在 0 ℃ 以下。")
para(doc, "降水随海拔升高而增加。平原区一年只有 100～200 mm，山前丘陵 250～350 mm，"
          "中山带能到 400～600 mm，这一带是降水高值区。3000 m 以上降水反而少了，"
          "而且多是固态。邻近的石门子气象站（1298 m）多年平均降水 514.3 mm、气温 5.4 ℃。"
          "降水集中在 6 到 8 月，占全年一半以上，而且多是短历时强暴雨。"
          "平原区蒸发量 1500～2100 mm，山区约 1361 mm，"
          "平原上降的雨基本不产流，水主要还是从山里来的。")

heading(doc, "4.3 地形", 2)
para(doc, f"地势南高北低。出口断面 {B['elev_min']:.0f} m，分水岭 {B['elev_max']:.0f} m，"
          f"高差 {B['elev_max']-B['elev_min']:.0f} m。平均高程 {B['elev_mean']:.1f} m，"
          f"中位数 {EX['median_elev']:.1f} m，说明一半以上的面积在 3500 m 以上。"
          f"坡度平均 {B['slope_mean']:.2f}°，最陡的地方 70.9°。"
          f"3600 m 以上的面积占 {EX['frac_3600']:.1f}%，4000 m 以上占 {EX['frac_4000']:.1f}%。")
b = EX["bands"]
table(doc, ["高程带/m", "面积/km²", "占比/%", "地形特征"],
      [["< 2500", f"{b['0-2500']:.1f}", f"{b['0-2500']/B['area_km2']*100:.1f}", "山前丘陵与河谷"],
       ["2500～3000", f"{b['2500-3000']:.1f}", f"{b['2500-3000']/B['area_km2']*100:.1f}", "中低山，草原带"],
       ["3000～3600", f"{b['3000-3600']:.1f}", f"{b['3000-3600']/B['area_km2']*100:.1f}", "中山草甸，降水高值带"],
       ["3600～4200", f"{b['3600-4200']:.1f}", f"{b['3600-4200']/B['area_km2']*100:.1f}", "高山冰雪区"],
       ["> 4200", f"{b['4200-6000']:.1f}", f"{b['4200-6000']/B['area_km2']*100:.1f}", "雪峰与刃脊"]],
      widths=[3.2, 3.2, 2.8, 7.0], size=9.5, cap="表 4-1  流域高程分级统计")
figure(doc, os.path.join(IMG, "03_地形等高线图.jpg"),
       "图 3  流域地形晕渲、等高线与子流域叠加图")

heading(doc, "4.4 地貌", 2)
para(doc, "从成因和形态看，流域可以分成三块。")
para(doc, "最上面一块是高山冰雪作用区，海拔 3600 m 以上，主要在南边和西南边。"
          "冰川、雪蚀洼地、刃脊、角峰都在这，基岩裸露，冻融风化很厉害，是产流的源头。")
para(doc, "中间一块是中山构造侵蚀区，2500～3600 m，占了流域一半多。"
          "河谷是典型的 V 形，谷坡陡，支沟密，暴雨洪水主要在这一带形成。")
para(doc, "下边是 2500 m 以下的中低山和河谷区，河谷慢慢张开，"
          "堆积物以第四系砂砾石为主，交通和通信条件相对好一些，"
          "测站往下布的话，这一带施工和运维都方便。")

heading(doc, "4.5 地质", 2)
para(doc, "流域处在天山造山带北缘、天山北麓山前坳陷带上，构造线基本是东西向。"
          "主要断裂从南往北有博罗霍洛断裂、精河—阿什里断裂、准噶尔南缘断裂、玛纳斯断裂、"
          "霍尔果斯断裂和独山子—安集海断裂，其中玛纳斯断裂控制着流域东侧边界，"
          "新生代以来活动比较强。")
para(doc, "南部高山区出露的是石炭系中下统火山岩、凝灰岩和变质砂岩，岩性硬，抗风化；"
          "中山区有二叠系、三叠系砂砾岩和侏罗系含煤地层，软硬相间，容易滑坡崩塌；"
          "河谷和山前覆盖第四系洪积冲积砂卵砾石，是地下水主要赋存的地方。"
          "地下水以基岩裂隙水和构造裂隙水为主，沿断裂带和河谷排给河水，"
          "枯水期河道能维持一定基流，靠的就是这部分。")

heading(doc, "4.6 交通", 2)
para(doc, "流域外围交通还行。G30 连霍高速、G312 国道和北疆铁路都在山前平原上穿过，"
          "玛纳斯县城到乌鲁木齐约 130 km、到石河子 20 km 左右。"
          "出山口的红山嘴一带有县乡公路和灌区渠系道路，中小型车能上去。")
para(doc, "进山以后条件明显变差。沿玛纳斯河河谷只有一条通往肯斯瓦特水利枢纽的简易公路，"
          "路面等级低，弯多坡陡，赶上下雨容易塌方断路。再往上游到河源就没有成型路了，"
          "只有人畜便道，物资得靠马帮驮，个别点可能要请直升机。"
          "这是测站建设和后期运维最大的难处，布站的时候也已经把这个因素考虑进去了，"
          "能靠近公路的尽量靠近。")

heading(doc, "4.7 社会文化经济", 2)
para(doc, "流域主体在玛纳斯县，源头部分伸到和静县。玛纳斯县属昌吉回族自治州，"
          "过去是丝绸之路北道上的一个驿站，现在有碧玉文化和哈萨克族草原文化这些资源。")
para(doc, "经济上属于天山北坡经济带的核心区。农业以棉花、玉米、小麦为主，"
          "玛纳斯河灌区是全国特大型灌区，也是国家优质棉基地；工业以能源、化工、纺织为主。"
          "流域内已经建了肯斯瓦特水利枢纽和夹河子、大泉沟、蘑菇湖几座平原水库，"
          "水资源开发程度比较高。")
para(doc, "用水需求这几年一直在涨，对水文监测的时效和覆盖面要求也高了。"
          "现在这套以出山口为主的站网，已经不太够用，建自动测报系统是有现实需要的。")

heading(doc, "五、编制依据", 1, new_page=True)
for s in ["《水文站网规划技术导则》（SL 34—2013）",
          "《水文自动测报系统技术规范》（SL 61—2015）",
          "《水位观测站网布设规范》（SL 385—2007）",
          "《水利对象基础数据库表结构及标识符》（SL/T 809—2021）",
          "《地表水环境质量标准》（GB 3838—2002）",
          "《建筑物防雷设计规范》（GB 50057—2010）",
          "《新疆水文自动测报系统建设规范》（DB65/T 2928—2008）",
          "Copernicus DEM GLO-30 数字高程模型（30 m）"]:
    para(doc, s, size=11, indent=True, after=0, line=1.25)

doc.save(DOCX)
print("已生成:", DOCX)
