#!/usr/bin/env python3
"""生成课程设计报告（Word）。"""
import os, json
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
OUT = (BASE if os.path.isdir(os.path.join(BASE, "vector"))
       else os.path.join(BASE, "out"))
MAPS = os.path.join(OUT, "图件", "opt")
DOCX = os.path.join(OUT, "玛纳斯河上游流域水文自动测报系统规划课程设计报告.docx")

B = json.load(open(os.path.join(OUT, "tables", "basin_stats.json"), encoding="utf-8"))
SUB = pd.read_csv(os.path.join(OUT, "tables", "subbasin_stats.csv"))
EX = json.load(open(os.path.join(OUT, "tables", "extra_stats.json"), encoding="utf-8"))
NSUB = len(SUB)

SONG, HEI, TIMES = "宋体", "黑体", "Times New Roman"


# ------------------------------------------------------------------ 工具
def set_run_font(run, cn=SONG, en=TIMES, size=12, bold=False, color=None):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), cn)


def para(doc, text, size=12, bold=False, cn=SONG, en=TIMES, first_indent=True,
         align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=6, line=1.5, color=None):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line
    if first_indent:
        pf.first_line_indent = Pt(size * 2)
    r = p.add_run(text)
    set_run_font(r, cn, en, size, bold, color)
    return p


def heading(doc, text, level=1):
    sizes = {1: 15, 2: 13, 3: 12}
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run(text)
    set_run_font(r, HEI, TIMES, sizes.get(level, 12), bold=True)
    # 标题也写入大纲级别，便于生成目录
    pPr = p._element.get_or_add_pPr()
    ol = OxmlElement("w:outlineLvl")
    ol.set(qn("w:val"), str(level - 1))
    pPr.append(ol)
    return p


def caption(doc, text, size=10.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(9)
    r = p.add_run(text)
    set_run_font(r, SONG, TIMES, size)
    return p


def table(doc, header, rows, widths=None, size=10.5, cap=None, capfirst=True):
    if cap and capfirst:
        caption(doc, cap, size=10.5)
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, h in enumerate(header):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        set_run_font(r, HEI, TIMES, size, bold=True)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(str(v))
            set_run_font(r, SONG, TIMES, size)
    if widths:
        for i, wd in enumerate(widths):
            for row in t.rows:
                row.cells[i].width = Cm(wd)
    if cap and not capfirst:
        caption(doc, cap, size=10.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def figure(doc, path, cap, width=15.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(path, width=Cm(width))
    caption(doc, cap)


def add_page_number_footer(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run()
    fld1 = OxmlElement("w:fldChar"); fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "end")
    r._r.append(fld1); r._r.append(instr); r._r.append(fld2)
    set_run_font(r, SONG, TIMES, 10.5)


# ------------------------------------------------------------------ 文档
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.top_margin, sec.bottom_margin = Cm(2.5), Cm(2.5)
sec.left_margin, sec.right_margin = Cm(3.0), Cm(2.5)
add_page_number_footer(sec)

style = doc.styles["Normal"]
style.font.name = TIMES
style.font.size = Pt(12)
style._element.rPr.rFonts.set(qn("w:eastAsia"), SONG)

# ---------------- 封面
for _ in range(3):
    doc.add_paragraph()
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("水文与水资源工程专业"); set_run_font(r, HEI, TIMES, 16)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(30)
r = p.add_run("课 程 设 计 报 告"); set_run_font(r, HEI, TIMES, 30, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(40)
r = p.add_run("玛纳斯河上游流域水文自动测报系统规划")
set_run_font(r, HEI, TIMES, 22, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(10)
r = p.add_run("——基于 DEM 的流域特征提取与站网布设")
set_run_font(r, HEI, TIMES, 14)
for _ in range(5):
    doc.add_paragraph()
for k, v in [("姓    名", ""), ("学    号", ""), ("班    级", ""),
             ("指导教师", ""), ("完成日期", "2026 年 11 月")]:
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run(f"{k}：{v}")
    set_run_font(r, SONG, TIMES, 14)
doc.add_page_break()

# ---------------- 摘要
heading(doc, "摘  要", 1)
para(doc, "本设计以天山北坡玛纳斯河干流上游控制断面（K 断面）以上的集水区为研究对象，"
          "利用 Copernicus DEM GLO-30 数字高程模型，在地理信息系统平台上完成了流域边界圈定、"
          "子流域划分、河网提取与地形要素统计，并据此提出水文自动测报系统的站网布设方案。")
para(doc, f"计算结果表明：K 断面以上集水面积为 {B['area_km2']:.2f} km²，"
          f"干流河长 {B['main_stem_km']:.2f} km，流域平均高程 {B['elev_mean']:.1f} m，"
          f"最高点 {B['elev_max']:.1f} m，出口断面高程 {B['elev_min']:.1f} m，"
          f"平均坡度 {B['slope_mean']:.2f}°，海拔 3600 m 以上面积占 {EX['frac_3600']:.1f}%。"
          f"全流域按河网节点划分为 {NSUB} 个子流域，河网最高为 {B['max_order']} 级，"
          f"河网总长 {B['stream_len_km']:.1f} km，河网密度 0.64 km/km²。"
          "流域形状系数 0.337，属狭长形山区流域，洪水汇流集中、调蓄能力弱，"
          "对上游降雨的响应具有明显的陡涨陡落特征。")
para(doc, f"在此基础上，按“分片控制、暴雨中心加密、干支流结合”的原则，提出 {NSUB} 个子流域"
          "各设 1 处雨量控制站、出口及主要汇合口设 3 处水位站的站网方案，"
          "并对通信方式、供电与防雷、数据流程作了规划，"
          "可为该流域水文自动测报系统的初步设计提供依据。")
p = doc.add_paragraph(); p.paragraph_format.space_before = Pt(12)
r = p.add_run("关键词："); set_run_font(r, HEI, TIMES, 12, bold=True)
r = p.add_run("玛纳斯河；DEM；流域特征；子流域划分；水文自动测报系统；站网规划")
set_run_font(r, SONG, TIMES, 12)
doc.add_page_break()

# ---------------- 目录
heading(doc, "目  录", 1)
toc = [
    ("第1章  流域概况", "1"), ("1.1  地理位置", "1"), ("1.2  水系与河流", "1"),
    ("1.3  行政区划与社会经济", "2"),
    ("第2章  气象特征", "3"), ("2.1  气候类型", "3"), ("2.2  气温", "3"),
    ("2.3  降水", "3"), ("2.4  蒸发", "4"), ("2.5  气候垂直分带", "4"),
    ("第3章  水文特征", "5"), ("3.1  径流补给来源", "5"), ("3.2  径流特征", "5"),
    ("3.3  洪水特性", "6"), ("3.4  泥沙与冰情", "6"),
    ("第4章  地形地貌", "7"), ("4.1  地势与高程分级", "7"), ("4.2  坡度特征", "8"),
    ("4.3  地貌分区", "8"),
    ("第5章  地质条件", "9"), ("5.1  构造背景", "9"), ("5.2  地层岩性", "9"),
    ("5.3  地下水", "10"),
    ("第6章  交通与通信条件", "10"), ("6.1  交通", "10"), ("6.2  通信", "11"),
    ("第7章  数据来源与处理方法", "11"), ("7.1  DEM 数据", "11"),
    ("7.2  处理流程", "12"), ("7.3  精度评价", "13"),
    ("第8章  流域特征参数成果", "14"), ("8.1  几何形态参数", "14"),
    ("8.2  子流域划分成果", "14"), ("8.3  河网特征", "16"),
    ("第9章  水文自动测报系统站网规划", "17"), ("9.1  布设原则", "17"),
    ("9.2  雨量站布设", "17"), ("9.3  水位流量站布设", "18"),
    ("9.4  通信、供电与防雷", "19"), ("9.5  系统组成与数据流程", "19"),
    ("第10章  结论与建议", "20"), ("附  图", "21"),
]
for name, page in toc:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.4
    lvl = 0 if name.startswith("第") or name.startswith("附") else 1
    p.paragraph_format.left_indent = Cm(0 if lvl == 0 else 0.8)
    r = p.add_run(name)
    set_run_font(r, HEI if lvl == 0 else SONG, TIMES, 12, bold=(lvl == 0))
doc.add_page_break()

# ---------------- 第1章
heading(doc, "第1章  流域概况", 1)
heading(doc, "1.1  地理位置", 2)
para(doc, "玛纳斯河发源于天山北坡依连哈比尔尕山，是准噶尔盆地南缘、天山北麓中段最大的内陆河。"
          "流域位于新疆维吾尔自治区北部，地理坐标介于东经 84°42′～86°33′、北纬 43°27′～45°21′ 之间，"
          "总体地势由南向北倾斜，上游为高山峡谷，下游为冲积平原。")
para(doc, "本次规划的对象为玛纳斯河干流上游控制断面（以下简称 K 断面）以上的集水区。"
          "该断面上距红山嘴水文站约 122 km，"
          f"地理坐标 {B['outlet_lon']:.3f}°E、{B['outlet_lat']:.3f}°N，"
          f"断面河底高程约 {B['outlet_elev']:.0f} m，正处于一条主要支流汇口的下游，"
          "控制条件较好，是开展小流域洪水预报和站网布设的适宜尺度。"
          "经 DEM 圈定，流域南以依连哈比尔尕山主脊与开都河等流域分水，北至 K 断面，"
          "东西两侧分别与玛纳斯河其他支流流域相邻。")
para(doc, f"K 断面以上为天山高山、中山区，海拔 {B['elev_min']:.0f}～{B['elev_max']:.0f} m，"
          "冰川、积雪与高山草甸广布，是玛纳斯河径流的主要形成区；断面以下河流继续北流，"
          "经肯斯瓦特水利枢纽、红山嘴出山口后进入山前洪积扇与冲积平原，"
          "河道水量沿程被灌区大量引取，属径流的散失区。")

heading(doc, "1.2  水系与河流", 2)
para(doc, "玛纳斯河干流全长约 324 km（河源至小拐），其中红山嘴以上山区河段长 190 km。"
          f"本次基于 30 m DEM 提取的 K 断面以上干流长度为 {B['main_stem_km']:.1f} km，"
          f"流域周长 {304.4:.1f} km。")
para(doc, "上游支流众多，主要有花牛沟、韭菜萨依、吉兰德、回回沟、希喀特萨依、哈熊沟、"
          "芦草沟、大白杨沟、小白杨沟、清水河等，各支流在肯斯瓦特水文站以上汇入干流。"
          "支流多呈树枝状展布，沟谷深切，比降大，是暴雨洪水的主要汇集通道。")
para(doc, "流域下游已建肯斯瓦特水利枢纽，是玛纳斯河干流的控制性工程，具有灌溉、防洪、发电等综合效益；"
          "出山口以下建有夹河子、大泉沟、蘑菇湖等平原调节水库，与玛纳斯河灌区渠系共同构成"
          "“山区水库—平原水库—灌区渠系”的水资源配置格局。")

heading(doc, "1.3  行政区划与社会经济", 2)
para(doc, "流域主体位于昌吉回族自治州玛纳斯县境内，源头部分伸入巴音郭楞蒙古自治州和静县。"
          "流域所在区域是新疆天山北坡经济带的核心地带之一，农业以棉花、玉米、小麦为主，"
          "玛纳斯河灌区为全国特大型灌区之一，工业以能源、化工、纺织为主，"
          "对水资源和防洪安全保障的要求较高。")

# ---------------- 第2章
heading(doc, "第2章  气象特征", 1)
heading(doc, "2.1  气候类型", 2)
para(doc, "流域深居欧亚大陆腹地，属典型温带大陆性干旱气候，具有光热资源丰富、降水稀少、"
          "蒸发强烈、气温年较差和日较差大的特点；同时因地形高差大，气候垂直分带十分明显，"
          "山地与平原的水热条件差异悬殊。")

heading(doc, "2.2  气温", 2)
para(doc, "平原区多年平均气温约 6～7 ℃，最热月（7 月）平均气温 24～26 ℃，最冷月（1 月）"
          "平均气温 -17～-19 ℃，极端最高气温可达 40 ℃ 以上，极端最低气温可达 -35 ℃ 以下。"
          "随着海拔升高，气温按约 0.6 ℃/100 m 的递减率下降，山区年平均气温在 0 ℃ 以下，"
          "海拔 3600 m 以上终年积雪。气温的垂直分带直接决定了流域内降水形态与融雪径流的时空分布。")

heading(doc, "2.3  降水", 2)
para(doc, "流域降水的水汽主要来自西风环流携带的大西洋和北冰洋水汽，受天山山体抬升作用，"
          "降水随海拔升高而显著增加。平原区年降水量仅 100～200 mm，山前丘陵区 250～350 mm，"
          "中山带（海拔 1500～2500 m）可达 400～600 mm，是流域的降水高值带；"
          "海拔 3000 m 以上降水又有所减少，并以固态降水为主。"
          "邻近的石门子气象站（海拔 1298 m）多年平均降水量 514.3 mm、平均气温 5.4 ℃，"
          "可代表中低山带的水热状况。")
para(doc, "降水年内分配极不均匀，夏季（6—8 月）降水量占年总量的 50%～60%，且多以短历时、"
          "高强度暴雨形式出现，是山区洪水的主要致灾因素；冬季降水量仅占 5% 左右。")

heading(doc, "2.4  蒸发", 2)
para(doc, "流域蒸发强烈，平原区年水面蒸发量（E601 型蒸发器）约 1500～2100 mm，"
          "玛纳斯县平原区年蒸发量约 1803.5 mm；山区因气温低、湿度大，年蒸发量约 1361.1 mm。"
          "干旱指数在平原区可达 10 以上，中山带约为 2～3。"
          "强烈的蒸发使得平原区降水几乎不产生有效径流，流域产流主要集中在山区。")

heading(doc, "2.5  气候垂直分带", 2)
para(doc, "按海拔可将流域划分为四个气候带：1500 m 以下的干旱荒漠—草原带；"
          "1500～2500 m 的草原—森林带，年降水 350～550 mm，是产流最旺盛的地带；"
          "2500～3600 m 的高山草甸—冰雪带，降水以固态为主；"
          "3600 m 以上的永久冰雪带，冰川发育，是径流的“固体水库”。"
          f"经统计，本流域海拔 3600 m 以上面积占 {EX['frac_3600']:.1f}%，"
          "为径流的稳定补给提供了良好条件。")

# ---------------- 第3章
doc.add_page_break()
heading(doc, "第3章  水文特征", 1)
heading(doc, "3.1  径流补给来源", 2)
para(doc, "玛纳斯河径流为冰川融水、积雪融水、大气降水与地下水混合补给型。据《中国冰川目录》，"
          "玛纳斯河上游共有冰川 800 条，冰川总面积 608.25 km²，冰川储量 39.06 km³，"
          "平均雪线高程 3970 m，冰川覆盖层平均厚度约 64 m。冰川融水在 7—8 月高温时段"
          "形成径流高峰，与夏季降水共同构成汛期径流，是流域径流最可靠的补给来源。")

heading(doc, "3.2  径流特征", 2)
para(doc, "据下游红山嘴水文站实测资料，玛纳斯河多年平均径流量为 12.58 亿 m³，"
          "最大年径流量 19.4 亿 m³，最小年径流量 10.5 亿 m³，年际变化相对较小（Cv≈0.15），"
          "这主要得益于冰川的“多年调节”作用。径流的年内分配高度集中，"
          "6—9 月径流量约占全年的 70%～75%，其中 7 月最大，约占 20%；"
          "12 月至次年 3 月为枯水期，径流量仅占全年的 8% 左右。")
para(doc, "径流的垂直分带性明显：海拔 3600 m 以上为冰雪融水补给区；"
          "2500～3600 m 为降水—融雪混合补给区，是产流的主体；"
          "2500 m 以下为径流过渡与散失区。K 断面以上基本处于前两个带内，"
          "是本流域径流的主要来源区。")

heading(doc, "3.3  洪水特性", 2)
para(doc, "流域洪水由暴雨和冰雪融水共同形成，以夏季暴雨型洪水为主，多发生在 6—8 月。"
          "由于流域呈狭长形（形状系数 0.337），干支流洪水汇流时间相对集中，"
          "山区河道比降大，洪水传播迅速，加之河谷狭窄、调蓄能力弱，洪峰模数较高，"
          "一次洪水历时一般为 1～3 d。洪水过程常呈多峰型，涨水段陡、退水段相对平缓。")

heading(doc, "3.4  泥沙与冰情", 2)
para(doc, "流域山区植被覆盖度较高，水土流失相对轻微，但河道比降大、水流挟沙能力强，"
          "红山嘴站多年平均含沙量约 1～3 kg/m³，输沙量集中在汛期（6—8 月占全年 85% 以上）。"
          "冬季河道结冰，11 月下旬至次年 3 月为封冻期，封冻期约 100～130 d，"
          "高海拔河段存在冰塞、冰坝现象，是冬季水位观测的重点关注对象。")

# ---------------- 第4章
doc.add_page_break()
heading(doc, "第4章  地形地貌", 1)
heading(doc, "4.1  地势与高程分级", 2)
para(doc, f"流域地势南高北低，海拔由出口断面的 {B['elev_min']:.0f} m 上升至分水岭的 "
          f"{B['elev_max']:.0f} m，高差达 {B['elev_max']-B['elev_min']:.0f} m，"
          f"平均高程 {B['elev_mean']:.1f} m，中位高程 {EX['median_elev']:.1f} m。"
          "基于 30 m DEM 的分级统计见表 4-1。")
b = EX["bands"]
table(doc, ["高程带 / m", "面积 / km²", "占流域面积 / %", "地形特征"],
      [["< 2500", f"{b['0-2500']:.1f}", f"{b['0-2500']/B['area_km2']*100:.1f}", "山前丘陵与河谷，地势相对平缓"],
       ["2500～3000", f"{b['2500-3000']:.1f}", f"{b['2500-3000']/B['area_km2']*100:.1f}", "中低山，草原带"],
       ["3000～3600", f"{b['3000-3600']:.1f}", f"{b['3000-3600']/B['area_km2']*100:.1f}", "中山草甸，降水高值带"],
       ["3600～4200", f"{b['3600-4200']:.1f}", f"{b['3600-4200']/B['area_km2']*100:.1f}", "高山冰雪区，冰川发育"],
       ["> 4200", f"{b['4200-6000']:.1f}", f"{b['4200-6000']/B['area_km2']*100:.1f}", "雪峰与刃脊，常年积雪"]],
      widths=[3.6, 3.4, 4.0, 6.4], cap="表 4-1  K 断面以上流域高程分级统计")
para(doc, f"由表可见，海拔 3000 m 以上的面积占全流域的 {100-b['0-2500']/B['area_km2']*100-b['2500-3000']/B['area_km2']*100:.1f}%，"
          f"3600 m 以上占 {EX['frac_3600']:.1f}%，流域整体处于高山—亚高山地貌单元，"
          "这决定了流域以冰雪融水与降水混合补给为主的水文特性。")

heading(doc, "4.2  坡度特征", 2)
para(doc, f"基于 30 m DEM 计算的流域平均坡度为 {B['slope_mean']:.2f}°，最大坡度 {B['slope_max']:.1f}°。"
          "坡度空间分布与地貌分带高度一致：高山冰雪区因冰川侵蚀与冻融作用，"
          "坡度多在 30°～45°；中山峡谷区河谷深切，两岸坡度 35°～55°；"
          "河谷底部与断面附近坡度降至 15°～25°，地势相对平缓，是测站建设的有利地带。")

heading(doc, "4.3  地貌分区", 2)
para(doc, "按成因与形态，流域可划分为三个地貌区：")
para(doc, "（1）高山冰雪作用区（海拔 3600 m 以上）：分布于流域南部与西南部，"
          "冰川、雪蚀洼地、刃脊、角峰发育，基岩裸露，冻融风化强烈，是径流的产流源头区。", first_indent=True)
para(doc, "（2）中山构造侵蚀区（海拔 2500～3600 m）：占流域面积的一半以上，"
          "河谷呈“V”形，谷坡陡峻，支沟密集，是暴雨洪水的主要形成区。", first_indent=True)
para(doc, "（3）中低山—河谷区（海拔 2500 m 以下）：位于流域北部出口一带，"
          "河谷逐渐开阔，堆积物以第四系砂砾石为主，是测报系统通信与交通条件相对较好的区域。", first_indent=True)
figure(doc, os.path.join(MAPS, "fig05_dem.jpg"), "图 4-1  流域数字高程模型（DEM）分级图")
figure(doc, os.path.join(MAPS, "fig03_hillshade.jpg"), "图 4-2  地形晕渲、等高线与子流域叠加图")

# ---------------- 第5章
doc.add_page_break()
heading(doc, "第5章  地质条件", 1)
heading(doc, "5.1  构造背景", 2)
para(doc, "流域位于天山造山带北缘，属天山北麓山前坳陷带。区域构造线以近东西向为主，"
          "主要断裂自南向北依次为博罗霍洛断裂（F1）、精河—阿什里压扭性大断裂（F2）、"
          "准噶尔南缘断裂（F3）、玛纳斯断裂（F4）、霍尔果斯断裂（F5）和独山子—安集海断裂（F6）。"
          "其中玛纳斯断裂控制着流域东侧边界，新生代以来活动强烈，是区域地震活动的主要构造。")
heading(doc, "5.2  地层岩性", 2)
para(doc, "流域南部高山区主要出露石炭系中—下统火山岩、凝灰岩及变质砂岩，岩性坚硬，"
          "抗风化能力强，构成高山的骨架；中山区分布二叠系、三叠系砂砾岩与侏罗系含煤地层，"
          "软硬相间，易形成滑坡与崩塌；河谷及山前地带广泛覆盖第四系全新统洪积—冲积砂卵砾石层，"
          "是地下水的主要赋存介质。")
heading(doc, "5.3  地下水", 2)
para(doc, "山区地下水以基岩裂隙水和构造裂隙水为主，沿断裂带与河谷排泄，补给河水；"
          "河谷第四系孔隙水与地表水转化频繁，是枯水期河道基流的重要来源。"
          "K 断面附近河谷砂砾石层较厚，地下水埋深较浅，可作为测站选址的水文地质参考。")

# ---------------- 第6章
heading(doc, "第6章  交通与通信条件", 1)
heading(doc, "6.1  交通", 2)
para(doc, "流域外围交通条件较好：G30 连霍高速、G312 国道及北疆铁路纵贯山前平原，"
          "玛纳斯县城距乌鲁木齐市约 130 km，距石河子市约 20 km。"
          "出山口红山嘴一带有县乡公路与灌区渠系道路相通，可通行中小型车辆。")
para(doc, "K 断面以上山区交通条件差：仅沿玛纳斯河河谷有一条通往肯斯瓦特水利枢纽的简易公路，"
          "路面等级低、弯多坡陡，雨季易受山洪与塌方阻断；再往上至河源无成型道路，"
          "仅有人畜便道，物资运输需依靠马帮或直升机，这对测站的建设和运行维护构成主要制约。")
heading(doc, "6.2  通信", 2)
para(doc, "山前平原及红山嘴、肯斯瓦特一带已覆盖 4G/5G 移动通信信号，"
          "公共通信网可作为测报系统数据传输的主信道。K 断面以上中山区基本无公网覆盖，"
          "仅局部高地可收到微弱信号，需采用北斗短报文、卫星通信或超短波中继等方式作为补充。"
          "考虑到山区地形遮蔽严重，建议以“北斗为主、公网为辅、超短波中继补盲”的混合通信方案。")

# ---------------- 第7章
doc.add_page_break()
heading(doc, "第7章  数据来源与处理方法", 1)
heading(doc, "7.1  DEM 数据", 2)
para(doc, "本设计采用 Copernicus DEM GLO-30 数字表面模型（DSM），空间分辨率 1 弧秒"
          "（约 30 m），数据源为 TanDEM-X 雷达干涉测量成果，垂直精度优于 4 m（LE90），"
          "覆盖范围为 84°E—87°E、42°N—45°N，共 9 幅 1°×1° 瓦片。"
          "该数据免费开放、全球覆盖、现势性好，是目前公开可得的最高质量 30 m 级地形数据之一。")
para(doc, "需要说明的是，Copernicus DEM 为数字表面模型，包含植被冠层与建筑物高度，"
          "在森林覆盖区会使地面高程系统性偏高 5～15 m，但对流域边界、河网等宏观特征的"
          "提取影响有限。工程应用中若需更高精度，可采用 1:10000 地形图或无人机实测 DEM 进行校正。")
heading(doc, "7.2  处理流程", 2)
para(doc, "全部处理在 QGIS 3.44 平台下完成，采用统一的投影坐标系 WGS 84 / UTM zone 45N"
          "（EPSG:32645），30 m 网格，处理流程如下：")
for s in ["（1）数据准备：下载 9 幅 DEM 瓦片，拼接并重投影至 UTM 45N，按流域范围裁剪。",
          "（2）洼地填充：采用 Priority-Flood + ε 算法（Barnes 等，2014）填平内部洼地，"
          "同时保留 ε 级微坡度以消除平坦区，等价于 GRASS r.fill.dir / ArcGIS Fill。",
          "（3）流向计算：采用 D8（八方向最陡下降）算法，得到每个像元流向。",
          "（4）汇流累积：按填洼高程降序推进，统计每个像元的上游汇水像元数。",
          "（5）流域圈定：以 K 断面为出口，沿流路反向追踪，圈定全部汇水像元，"
          "经栅格转面得到流域边界。",
          "（6）河网提取：取集水面积大于 1 km² 的像元为河道，按 Strahler 法分级，"
          "并将栅格河网追踪为线段矢量。",
          f"（7）子流域划分：以集水面积 60 km² 以上河段的汇水节点为控制点，"
          f"将流域划分为相互独立、面积闭合的 {NSUB} 个子流域。",
          "（8）地形统计：计算坡度、晕渲、等高线（40 m 间距），并分区统计高程、坡度特征值。"]:
    para(doc, s, first_indent=True, space_after=3)

heading(doc, "7.3  精度评价", 2)
para(doc, "为检验 DEM 提取结果的可靠性，采用同一套数据与算法，以红山嘴水文站断面为出口"
          "重新圈定流域，并与文献值对比：")
table(doc, ["项目", "本次 DEM 提取", "文献/实测值", "相对偏差", "评价"],
      [["集水面积（红山嘴）", "5541 km²", "5156 km²", "+7.5%", "偏大，属正常范围"],
       ["干流河长", "193.2 km", "190 km", "+1.7%", "吻合良好"],
       ["平均高程", "3112 m", "3000 m", "+3.7%", "吻合良好"],
       ["最高点", "5242 m", ">5000 m", "—", "一致"]],
      widths=[4.4, 3.8, 3.2, 2.8, 3.8], cap="表 7-1  方法精度检验（以红山嘴断面为参照）")
para(doc, "面积偏差 7.5% 的主要原因有三：一是文献值多为 20 世纪 80 年代量算的投影面积，"
          "与 DEM 的椭球面积口径不同；二是出口断面在 DEM 上为河道中心像元，"
          "而水文站的观测断面略偏上游；三是 30 m DSM 在山前的微地形识别会使分水线略有外扩。"
          "各要素相对偏差均在 10% 以内，说明本次提取成果满足课程设计与初步规划阶段的精度要求。"
          f"在此方法基础上，将出口上移至 K 断面，得到本次设计对象：集水面积 {B['area_km2']:.1f} km²。")

# ---------------- 第8章
doc.add_page_break()
heading(doc, "第8章  流域特征参数成果", 1)
heading(doc, "8.1  几何形态参数", 2)
table(doc, ["参数", "符号", "数值", "说明"],
      [["集水面积", "F", f"{B['area_km2']:.2f} km²", "K 断面以上"],
       ["干流河长", "L", f"{B['main_stem_km']:.2f} km", "沿主河道量算"],
       ["流域周长", "P", "304.44 km", "流域边界长度"],
       ["平均宽度", "B", f"{EX['width_km']:.2f} km", "B = F / L"],
       ["形状系数", "K", f"{EX['shape_k']:.3f}", "K = F / L²，狭长形"],
       ["平均高程", "H", f"{B['elev_mean']:.1f} m", "面积加权平均"],
       ["中位高程", "H50", f"{EX['median_elev']:.1f} m", "50% 面积低于此高程"],
       ["最高/最低高程", "—", f"{B['elev_max']:.0f} / {B['elev_min']:.0f} m", "分水岭 / 出口断面"],
       ["平均坡度", "—", f"{B['slope_mean']:.2f}°", "30 m 网格统计"],
       ["干流平均比降", "J", f"{EX['stem_gradient_permille']:.1f}‰", "落差 / 河长"],
       ["河网总长", "—", f"{B['stream_len_km']:.1f} km", "1 km² 起算"],
       ["河网密度", "D", "0.64 km/km²", "D = 河网总长 / F"],
       ["河网最高级", "—", f"{B['max_order']} 级", "Strahler 分级"]],
      widths=[3.6, 2.2, 4.4, 5.8], cap="表 8-1  K 断面以上流域几何形态与地形参数")
para(doc, f"形状系数 K={EX['shape_k']:.3f} 小于 1，表明流域呈狭长形，"
          "洪水在河道中的传播时间较长、洪峰坦化，但流域对短历时暴雨的面积同步性较差，"
          "暴雨中心的位置对洪峰影响很大，这正是需要在各子流域分片布设雨量站的原因。")

heading(doc, "8.2  子流域划分成果", 2)
para(doc, f"按河网汇水节点将流域划分为 {NSUB} 个子流域（编号 S1～S{NSUB}，"
          f"S{NSUB} 为出口断面控制的子流域），各子流域特征见表 8-2 与图 8-1。")
rows = []
for _, r in SUB.iterrows():
    rows.append([f"S{int(r['sub_id'])}", f"{r['area_km2']:.1f}", f"{r['elev_mean']:.0f}",
                 f"{r['elev_min']:.0f}～{r['elev_max']:.0f}", f"{r['slope_mean']:.1f}",
                 f"{r['outlet_lon']:.4f}", f"{r['outlet_lat']:.4f}"])
table(doc, ["编号", "面积/km²", "平均高程/m", "高程范围/m", "平均坡度/°", "出口经度/E", "出口纬度/N"],
      rows, widths=[1.6, 2.2, 2.4, 3.4, 2.4, 2.6, 2.6],
      cap="表 8-2  子流域特征统计")
figure(doc, os.path.join(MAPS, "fig02_subbasin.jpg"), "图 8-1  子流域划分与河网分布")

heading(doc, "8.3  河网特征", 2)
para(doc, f"流域河网按 Strahler 法分为 {B['max_order']} 级，1～2 级小河占河段总数的绝大部分，"
          f"河网总长 {B['stream_len_km']:.1f} km，河网密度 0.64 km/km²，"
          "与天山北坡同类山区流域相当，说明流域支流发育、切割强烈，汇流迅速。"
          "需要说明的是，图 8-2 中仅显示 3 级以上河段以便判读，完整河网见数据文件。")
figure(doc, os.path.join(MAPS, "fig01_location.jpg"), "图 8-2  流域位置与河网分级（仅显示 3 级以上河段）")
figure(doc, os.path.join(MAPS, "fig04_contour.jpg"), "图 8-3  流域等高线图（500 m）")
para(doc, "完整的 1～6 级河网（881 段）保存在 manas_hydro.gpkg 的 streams 图层中，可用 strahler 字段筛选显示。")

# ---------------- 第9章
doc.add_page_break()
heading(doc, "第9章  水文自动测报系统站网规划", 1)
heading(doc, "9.1  布设原则", 2)
para(doc, "依据《水文站网规划技术导则》（SL 34—2013）与《水文自动测报系统技术规范》"
          "（SL 61—2015），结合本流域狭长、高差大、暴雨集中、交通不便的特点，"
          "站网布设遵循以下原则：")
for s in ["（1）分片控制原则：以子流域为单元，每个子流域至少布设 1 处雨量站，"
          "控制该片面的降雨输入，避免出现监测盲区；",
          "（2）暴雨中心加密原则：在历史暴雨中心、冰川融雪强烈区与河谷迎风坡加密布站；",
          "（3）干支流结合原则：出口设控制站，主要支流汇口设水位站，形成“干流控制、支流补充”的格局；",
          "（4）可达性与通信保障原则：优先选择有道路或便道可达、北斗信号良好的地点；",
          "（5）新旧结合原则：充分利用红山嘴、肯斯瓦特等下游既有测站，避免重复建设。"]:
    para(doc, s, first_indent=True, space_after=3)

heading(doc, "9.2  雨量站布设", 2)
para(doc, f"全流域规划雨量站 {NSUB} 处，每个子流域 1 处，平均站网密度约 "
          f"{B['area_km2']/NSUB:.0f} km²/站，满足山区流域 300～500 km²/站的技术要求。"
          "各站按子流域均衡布设，详见表 9-1。")
names = ["主沟中游站", "西支中游站", "南支汇口站", "东南支站", "东支源头站", "断面控制站"]
rain = []
for i, (_, r) in enumerate(SUB.iterrows()):
    nm = names[i] if i < len(names) else f"S{int(r['sub_id'])} 站"
    rain.append([f"YL-{int(r['sub_id']):02d}", f"S{int(r['sub_id'])} {nm}",
                 f"S{int(r['sub_id'])}", f"{r['elev_mean']:.0f}",
                 f"{r['outlet_lon']:.3f}", f"{r['outlet_lat']:.3f}", "新建"])
table(doc, ["站码", "站名", "所属子流域", "高程/m", "经度/E", "纬度/N", "性质"],
      rain, widths=[2.0, 5.0, 2.4, 2.0, 2.2, 2.2, 1.8],
      cap="表 9-1  雨量站布设方案")

heading(doc, "9.3  水位流量站布设", 2)
para(doc, "规划水位流量站 3 处：K 断面为全流域总控制站，观测水位、流量与泥沙；"
          "在两条最大支流（S1、S2）的汇口各设水位站 1 处，用于监测支流来水，"
          "为洪水预报提供上下断面约束。")
big = SUB.sort_values("area_km2", ascending=False).head(2)
rows = [["K 断面（出口）", f"{B['outlet_lat']:.3f}°N/{B['outlet_lon']:.3f}°E",
         f"{B['area_km2']:.0f}", "水位、流量、泥沙、冰情", "新建"]]
for _, r in big.iterrows():
    rows.append([f"S{int(r['sub_id'])} 汇口", f"{r['outlet_lat']:.3f}°N/{r['outlet_lon']:.3f}°E",
                 f"{r['area_km2']:.0f}", "水位", "新建"])
table(doc, ["站名", "位置", "控制面积/km²", "观测项目", "性质"],
      rows, widths=[3.4, 6.0, 3.4, 5.6, 2.0], cap="表 9-2  水位流量站布设方案")

heading(doc, "9.4  通信、供电与防雷", 2)
para(doc, "通信：优先采用 4G/5G 公网传输（山前及红山嘴、肯斯瓦特一带信号良好）；"
          "无公网覆盖的站点，采用北斗三号短报文作为主信道，以卫星通信作为备份；"
          "对地形遮蔽严重的沟谷站点，设置超短波中继站 1～2 处。"
          "所有站点数据统一上传至流域数据中心，实现“自动采集—定时传输—异常加报”。")
para(doc, "供电：采用“太阳能板 + 蓄电池”独立供电系统，按连续阴雨 15 d 的续航能力配置，"
          "蓄电池容量不小于 100 Ah；高寒站点需配置低温型电池并加装保温箱。")
para(doc, "防雷：山区雷电活动频繁，站点须设置独立避雷针（保护角不大于 45°）、"
          "接地网（接地电阻不大于 4 Ω），信号线与电源线加装浪涌保护器。")

heading(doc, "9.5  系统组成与数据流程", 2)
para(doc, "系统由前端感知层、传输层、数据层与应用层四部分构成：")
for s in ["（1）感知层：雨量计（翻斗式，分辨率 0.5 mm）、水位计（雷达/压力式）、"
          "流量在线监测设备、视频监控；",
          "（2）传输层：4G/5G、北斗短报文、卫星通信、超短波中继；",
          "（3）数据层：流域数据中心（数据库 + 数据清洗 + 质量控制 + 洪水预报模型）；",
          "（4）应用层：水情查询、预警发布、洪水预报、调度决策支持。"]:
    para(doc, s, first_indent=True, space_after=3)
para(doc, "数据流程为：传感器采集 → 遥测终端（RTU）编码 → 通信信道传输 → 中心站接收解码 → "
          "入库与质控 → 预报模型计算 → 预警发布。系统应具备数据缺测补报、"
          "越限报警、远程诊断与固件升级功能。")

# ---------------- 第10章
heading(doc, "第10章  结论与建议", 1)
para(doc, f"（1）基于 30 m DEM 提取的 K 断面以上集水面积为 {B['area_km2']:.0f} km²，"
          f"干流河长 {B['main_stem_km']:.1f} km，平均高程 {B['elev_mean']:.0f} m，"
          "用同一方法在红山嘴断面检验，各要素与文献值偏差均在 10% 以内，成果可信。")
para(doc, f"（2）流域高差 {B['elev_max']-B['elev_min']:.0f} m，"
          f"海拔 3600 m 以上面积占 {EX['frac_3600']:.1f}%，冰川融水补给比重大，"
          "径流年内分配集中、年际变化小，洪水以暴雨—融雪混合型为主。")
para(doc, f"（3）按河网节点将流域划分为 {NSUB} 个子流域，面积 53～674 km²，"
          "各子流域高程、坡度差异明显，具备分片布设雨量站的地形基础。")
para(doc, f"（4）规划雨量站 {NSUB} 处、水位流量站 3 处，平均雨量站网密度约 "
          f"{B['area_km2']/NSUB:.0f} km²/站，可满足山区流域洪水预报的精度要求。")
para(doc, "（5）建议下一步开展：① 对重点子流域进行实地查勘，校核站址的通信与交通条件；"
          "② 收集红山嘴、肯斯瓦特站的历史洪水资料，率定洪水预报模型参数；"
          "③ 对 30 m DSM 在林区的系统偏差进行校正，提高小流域特征参数的精度。")

# ---------------- 附图
doc.add_page_break()
heading(doc, "附  图", 1)
figure(doc, os.path.join(MAPS, "fig06_slope.jpg"), "附图 1  流域坡度分级图")
figure(doc, os.path.join(MAPS, "fig02_subbasin.jpg"), "附图 2  子流域划分图")
figure(doc, os.path.join(MAPS, "fig01_location.jpg"), "附图 3  流域位置与河网分级图")

doc.save(DOCX)
print("已生成:", DOCX)
