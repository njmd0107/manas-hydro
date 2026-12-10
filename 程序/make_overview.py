#!/usr/bin/env python3
"""《项目概况》——精简版，约 4～5 页，无表格，仅保留 2 张图。"""
import os, json
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "项目概况")
IMG = os.path.join(OUT, "图片")
DOCX = os.path.join(OUT, "项目概况.docx")

B = json.load(open(os.path.join(BASE, "统计表", "basin_stats.json"), encoding="utf-8"))
EX = json.load(open(os.path.join(BASE, "统计表", "extra_stats.json"), encoding="utf-8"))
SUB = pd.read_csv(os.path.join(BASE, "统计表", "subbasin_stats.csv"))
ST = pd.read_csv(os.path.join(BASE, "统计表", "stations.csv"))

SONG, HEI, TIMES = "宋体", "黑体", "Times New Roman"


def font(run, cn=SONG, en=TIMES, size=12, bold=False):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    run._element.rPr.rFonts.set(qn("w:eastAsia"), cn)


def para(doc, text, size=12, first_indent=True, space_after=4):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.38
    if first_indent:
        pf.first_line_indent = Pt(size * 2)
    font(p.add_run(text), SONG, TIMES, size)
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9 if level == 1 else 7)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.4
    font(p.add_run(text), HEI, TIMES, 15 if level == 1 else 12.5, bold=True)
    pPr = p._element.get_or_add_pPr()
    ol = OxmlElement("w:outlineLvl"); ol.set(qn("w:val"), str(level - 1)); pPr.append(ol)
    return p


def figure(doc, path, cap, width=12.8):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(path, width=Cm(width))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_after = Pt(8)
    font(c.add_run(cap), SONG, TIMES, 10.5)


doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.top_margin = sec.bottom_margin = Cm(2.2)
sec.left_margin, sec.right_margin = Cm(2.8), Cm(2.4)

style = doc.styles["Normal"]
style.font.name = TIMES
style.font.size = Pt(12)
style._element.rPr.rFonts.set(qn("w:eastAsia"), SONG)

# 页脚页码
fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = fp.add_run()
f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin")
it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = "PAGE"
f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "end")
r._r.append(f1); r._r.append(it); r._r.append(f2)
font(r, SONG, TIMES, 10.5)

# 标题
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(2)
font(p.add_run("玛纳斯河流域水文自动测报系统"), HEI, TIMES, 18, bold=True)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(14)
font(p.add_run("项 目 概 况"), HEI, TIMES, 18, bold=True)

# ---------------------------------------------------------------- 正文
heading(doc, "一、项目概况", 1)
para(doc, "玛纳斯河发源于天山北坡依连哈比尔尕山，是准噶尔盆地南缘最大的内陆河，"
          "流域总面积约 26500 km²，其中红山嘴水文站以上山区 5156 km²，是径流的主要形成区。"
          "流域内已建肯斯瓦特水利枢纽及夹河子、大泉沟、蘑菇湖等平原水库，"
          "玛纳斯河灌区为全国特大型灌区之一，水资源与防洪安全保障要求高。"
          "现有水文站网以出山口控制站为主，站点稀少，难以掌握上游山区的降雨分布与洪水形成过程。"
          "建设水文自动测报系统，可实现山区雨量、水位、流量的自动采集与实时传输，"
          "为洪水预报、水库调度和灌区配水提供数据支撑。")

heading(doc, "二、地理位置", 1)
para(doc, f"项目区位于新疆维吾尔自治区昌吉回族自治州玛纳斯县南部山区，南侧与巴音郭楞蒙古自治州和静县接壤。"
          f"流域地理范围为东经 {85.367:.3f}°～{86.262:.3f}°、北纬 {43.066:.3f}°～{43.495:.3f}°，"
          f"流域中心约在东经 {85.839:.3f}°、北纬 {43.285:.3f}°，东西宽约 72 km、南北长约 48 km。"
          f"项目区距玛纳斯县城直线约 117 km，距石河子市约 114 km，距乌鲁木齐市约 154 km，"
          f"外围有 G30 连霍高速、G312 国道及北疆铁路通过。")

heading(doc, "三、流域范围与面积", 1)
para(doc, f"本系统控制范围为玛纳斯河干流上游控制断面（以下简称 K 断面）以上的集水区。"
          f"K 断面位于红山嘴水文站以上约 122 km 的干流中上游，"
          f"坐标为东经 {B['outlet_lon']:.3f}°、北纬 {B['outlet_lat']:.3f}°，"
          f"断面河底高程约 {B['outlet_elev']:.0f} m，处于一条主要支流汇口的下游，控制条件较好。"
          f"流域南以依连哈比尔尕山主脊与开都河等流域分水，北至 K 断面，东西两侧分别与玛纳斯河其他支流相邻。"
          f"经 30 m DEM 圈定，流域集水面积 {B['area_km2']:.2f} km²，流域周长 304.44 km。")

figure(doc, os.path.join(IMG, "01_流域子流域矢量图.jpg"),
       "图 1  玛纳斯河上游流域范围与子流域划分")

heading(doc, "四、水系与河道", 1)
para(doc, "玛纳斯河干流全长约 324 km（河源至小拐），红山嘴以上山区河段长 190 km；"
          f"K 断面以上干流长 {B['main_stem_km']:.2f} km，河源位于东经 {B['source_lon']:.3f}°、"
          "北纬 43.132°，源头高程约 3930 m。上游支流众多，自西向东主要有花牛沟、韭菜萨依、吉兰德、"
          "回回沟、希喀特萨依、哈熊沟、芦草沟、大白杨沟、小白杨沟、清水河等，"
          "各支流在肯斯瓦特水文站以上汇入干流；干流在肯斯瓦特以下进入峡谷段，河谷深切、比降大，"
          "至红山嘴出山口后地形骤然开阔。经 30 m DEM 提取，流域河网按 Strahler 法分为 "
          f"{B['max_order']} 级，河网总长 {B['stream_len_km']:.1f} km，河网密度 0.64 km/km²，"
          f"干流平均比降约 {EX['stem_gradient_permille']:.1f}‰，支流发育、切割强烈，汇流迅速。")

heading(doc, "五、子流域与汇水单元", 1)
para(doc, f"依据 30 m DEM 提取的河网，以集水面积 60 km² 以上河段的汇水节点为控制点，"
          f"将流域划分为 {len(SUB)} 个子流域，即 {len(SUB)} 个相对独立的汇水单元。"
          f"各子流域互不重叠，面积之和等于流域总面积。其中 S1 为 554.9 km²、S2 为 674.1 km²、"
          f"S3 为 160.8 km²、S4 为 71.3 km²、S5 为 197.4 km²、S6 为 52.6 km²，"
          f"面积介于 53～674 km² 之间，平均高程由 2974 m（S6）至 3616 m（S2）。"
          f"每个汇水单元可独立布设雨量站、独立推算产流量，是站网布设的基本单元。")

heading(doc, "六、水文", 1)
para(doc, "玛纳斯河径流为冰川融水、积雪融水、大气降水与地下水混合补给型。"
          "据《中国冰川目录》，上游共有冰川 800 条，冰川总面积 608.25 km²，冰川储量 39.06 km³，"
          "平均雪线高程 3970 m，是径流最可靠的补给来源。据红山嘴水文站实测资料，"
          "多年平均径流量 12.58 亿 m³，最大年 19.4 亿 m³，最小年 10.5 亿 m³，年际变化较小（Cv≈0.15），"
          "主要得益于冰川的多年调节作用。径流年内分配高度集中，6—9 月约占全年的 70%～75%，"
          "7 月最大；12 月至次年 3 月为枯水期，仅占 8% 左右。流域洪水以夏季暴雨型为主，"
          "多发生在 6—8 月，由暴雨与冰雪融水叠加形成，山区河道比降大、汇流快，"
          "洪峰模数高，一次洪水历时一般 1～3 d。")

heading(doc, "七、气象", 1)
para(doc, "流域深居欧亚大陆腹地，属典型温带大陆性干旱气候，光热资源丰富、降水稀少、蒸发强烈、"
          "气温年较差和日较差大；因高差近 2900 m，气候垂直分带十分明显。平原区多年平均气温 6～7 ℃，"
          "最热月 24～26 ℃，最冷月 -17～-19 ℃，极端最高气温 40 ℃ 以上、最低 -35 ℃ 以下；"
          "气温随海拔按约 0.6 ℃/100 m 递减，山区年均气温在 0 ℃ 以下。降水随海拔升高而增加："
          "平原区年降水量仅 100～200 mm，山前丘陵区 250～350 mm，中山带（1500～2500 m）可达 400～600 mm，"
          "是降水高值带；3000 m 以上降水减少并以固态为主。邻近石门子气象站（海拔 1298 m）"
          "多年平均降水量 514.3 mm、平均气温 5.4 ℃。降水年内分配不均，6—8 月占 50%～60%，"
          "且多为短历时强暴雨。流域蒸发强烈，平原区年水面蒸发量 1500～2100 mm，山区约 1361 mm，"
          "平原区降水几乎不产生有效径流，产流主要集中在山区。")

heading(doc, "八、地形与地貌", 1)
para(doc, f"流域地势南高北低，海拔由出口断面的 {B['elev_min']:.0f} m 上升至分水岭的 "
          f"{B['elev_max']:.0f} m，高差 {B['elev_max']-B['elev_min']:.0f} m；"
          f"平均高程 {B['elev_mean']:.1f} m，中位高程 {EX['median_elev']:.1f} m，"
          f"海拔 3600 m 以上面积占 {EX['frac_3600']:.1f}%。流域平均坡度 {B['slope_mean']:.2f}°、"
          f"最大坡度 {B['slope_max']:.1f}°：高山冰雪区多在 30°～45°，中山峡谷区两岸 35°～55°，"
          "河谷底部与断面附近降至 15°～25°。按成因与形态可划分为三个地貌区："
          "海拔 3600 m 以上的高山冰雪作用区，冰川、雪蚀洼地、刃脊发育，是产流源头区；"
          "2500～3600 m 的中山构造侵蚀区，占流域面积一半以上，河谷呈“V”形、支沟密集，"
          "是暴雨洪水的主要形成区；2500 m 以下的中低山—河谷区，河谷开阔，"
          "堆积物以第四系砂砾石为主，交通通信条件相对较好。")

figure(doc, os.path.join(IMG, "02_地形晕渲图.jpg"),
       "图 2  流域地形、子流域与测站布设图")

heading(doc, "九、地质", 1)
para(doc, "流域位于天山造山带北缘、天山北麓山前坳陷带，区域构造线以近东西向为主。"
          "主要断裂自南向北依次为博罗霍洛断裂、精河—阿什里压扭性大断裂、准噶尔南缘断裂、"
          "玛纳斯断裂、霍尔果斯断裂和独山子—安集海断裂，其中玛纳斯断裂控制流域东侧边界，"
          "新生代以来活动强烈。流域南部高山区主要出露石炭系中—下统火山岩、凝灰岩及变质砂岩，"
          "岩性坚硬、抗风化；中山区分布二叠系、三叠系砂砾岩与侏罗系含煤地层，软硬相间，"
          "易发生滑坡、崩塌；河谷及山前地带覆盖第四系洪积—冲积砂卵砾石层，是地下水主要赋存介质。"
          "山区地下水以基岩裂隙水和构造裂隙水为主，沿断裂带与河谷排泄补给河水，"
          "是枯水期河道基流的重要来源。")

heading(doc, "十、交通与通信", 1)
para(doc, "流域外围交通条件较好，G30 连霍高速、G312 国道及北疆铁路纵贯山前平原，"
          "玛纳斯县城距乌鲁木齐市约 130 km、距石河子市约 20 km；出山口红山嘴一带有县乡公路可通行中小型车辆。"
          "山区交通条件差，仅沿河谷有一条通往肯斯瓦特水利枢纽的简易公路，雨季易受山洪与塌方阻断；"
          "再往上游至河源无成型道路，物资运输需依靠马帮或直升机，是测站建设与运行维护的主要制约。"
          "通信方面，山前平原及红山嘴、肯斯瓦特一带已覆盖 4G/5G 信号；K 断面以上中山区基本无公网覆盖，"
          "建议采用“北斗短报文为主、公网为辅、超短波中继补盲”的混合通信方案。")

heading(doc, "十一、社会经济与建设规模", 1)
para(doc, f"流域主体位于玛纳斯县境内，源头部分伸入和静县。区域属天山北坡经济带核心区，"
          f"农业以棉花、玉米、小麦为主，玛纳斯河灌区为全国特大型灌区之一。"
          f"本项目拟在 K 断面以上布设测站 {len(ST)} 处，其中雨量站 6 处（每个子流域 1 处）、"
          f"流量站 11 处（汇水前 5 处、汇水后 6 处，含出口控制站），平均站网密度约 285 km²/站，"
          f"满足山区流域 300～500 km²/站的要求。")

heading(doc, "十二、编制依据", 1)
para(doc, "《水文站网规划技术导则》（SL 34—2013）、《水文自动测报系统技术规范》（SL 61—2015）、"
          "《水利水电工程水文计算规范》（SL/T 278—2020），以及 Copernicus DEM GLO-30 数字高程模型（30 m）。")

doc.save(DOCX)
print("已生成:", DOCX)
