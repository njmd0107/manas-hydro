#!/usr/bin/env python3
"""生成《需求分析》章节——按老师提纲：对象（水）、内容（水位/流量/水质/时间/位置）、
需求（测水位/测流量/测站建设/通信/数据管理/软件）。"""
import os
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "报告书")
FIG = os.path.join(OUT, "图")
DOCX = os.path.join(OUT, "需求分析.docx")

SONG, HEI, FANG, TIMES = "宋体", "黑体", "仿宋", "Times New Roman"
SIZE_4, SIZE_X4, SIZE_X5 = 14, 12, 9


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


def para(doc, text, indent=True, cn=SONG):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    _spacing(p, line=1.5)
    if indent:
        _indent(p, 2)
    font(p.add_run(text), cn, TIMES, SIZE_X4)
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


# ================================================================ 文档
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

# ================================================================ 1 需求分析
heading(doc, "1　需求分析", 1)
para(doc, "本系统的监测对象是水。需求分析围绕“测什么水、测哪些要素、在哪里测、多久测一次、"
          "测到什么精度、怎么建站、怎么通信、数据怎么管、软件做成什么样”这条主线展开，"
          "按对象、内容、需求三个层次逐项说明，作为站网布设、仪器选型与系统开发的依据。")

heading(doc, "1.1　分析对象", 2)
heading(doc, "1.1.1　对象界定", 3)
para(doc, "分析对象为玛纳斯河上游 K 断面以上流域的地表水，包括干流河道、支流沟道以及坡面产流形成的"
          "临时性水流。流域集水面积 1711.07 km²，K 断面以上干流长 71.30 km，海拔自 2183 m 升至 "
          "5097 m，属高寒山区融雪—暴雨混合补给型流域。区内无水库、渠首等蓄水工程，"
          "水体以天然河道形式存在，因此监测对象单一，但空间差异大。")
para(doc, "之所以把对象限定为“水”，是因为本系统的任务不是监测降雨本身或设备状态，而是掌握水体在"
          "流域内的量、质与位置。雨量虽然也是监测要素，但它是产流的输入条件，属于为推算水量服务的"
          "辅助要素，不作为独立对象。")

heading(doc, "1.1.2　水的时空属性", 3)
para(doc, "水的状态需要用两类属性共同描述。一类是水的物理、化学性状，即水位、流量、水质，回答"
          "“水怎么样”；另一类是水在时空中的定位，即时间与位置，回答“什么时候、在什么地方”。"
          "只报数值不报时标的数据无法用于预报，只报时标不报位置的数据无法用于汇流分析，"
          "两者缺一不可。")
para(doc, "从时间上看，水是连续变化的变量。洪水期几小时内水位可涨落数米，枯水期几个月才变化几十厘米，"
          "监测既要抓得住短历时过程，又要能反映长系列趋势。从空间上看，同一条河上下游、"
          "同一断面不同起点距的水情差别很大，监测必须落到具体断面和具体点位，"
          "否则数据无法参与产汇流计算。")

heading(doc, "1.2　监测内容", 2)
para(doc, "监测内容由水位、流量、水质三类要素构成，并由时间、位置两个维度加以约束。"
          "三类要素的观测要求汇总于表 1-1，其中精度与频次参照《水文自动测报系统技术规范》"
          "对山区中小河流的规定确定。")
table(doc, ["要素", "观测项目", "精度要求", "观测频次", "主要用途"],
      [["水位", "水位、水温", "±3 mm", "5 min", "洪水演进、水位流量关系"],
       ["流量", "水位、流速、流量、断面面积", "≤ ±5%", "5 min 推求，汛期加密测验", "径流量、洪峰、调度"],
       ["水质", "pH、溶解氧、高锰酸盐指数、氨氮", "按仪器精度", "5 min", "水质评价、异常报警"]],
      widths=[1.8, 5.4, 2.6, 3.2, 3.4], cap="表 1-1　三类要素的监测内容与要求")

heading(doc, "1.2.1　水位", 3)
para(doc, "水位是最基础的水情要素，直接反映河道蓄水与洪水涨落，也是由水位推求流量的前提。"
          "水位监测要求覆盖干流控制断面、支流汇口与主要水位站，能够反映洪水沿程演进过程。"
          "观测精度按 ±3 mm 控制，量程 0～20 m，采集间隔 5 min，洪水期可加密至 1 min。"
          "观测位置设在断面稳定、水流平顺、无回流和淤积的垂线上，避免弯道与桥墩下游。")
para(doc, "除水位本身外，还需同步观测水温。水温用于判断结冰期起止、识别融雪补给的影响，"
          "也用于校核水位计在冰期的可靠性。水温量程按 -5～40 ℃ 设置，精度 ±0.2 ℃。")

heading(doc, "1.2.2　流量", 3)
para(doc, "流量是水资源量与洪水强度的直接度量，是水库调度、灌区配水与洪峰预报的核心数据。"
          "流量无法连续直接测量，工程上通常由断面水位结合水位—流量关系曲线推求，"
          "并以 ADCP 定期实测来率定关系曲线。因此流量监测需求包含两层：一是关系曲线要准，"
          "二是率定测验要跟上。")
para(doc, "测验方式采用断面法，测流速与断面面积相乘得流量。考虑到山区河道洪水陡涨陡落、"
          "含沙量 1～3 kg/m³、人员下水风险大，主用 ADCP 多普勒流速仪，备用雷达波流速仪，"
          "洪水期一律采用非接触测验。关系曲线要求高、中、低水各不少于 3 次测点，"
          "汛前、汛后各复测一次，测验精度控制在 ±5% 以内。")

heading(doc, "1.2.3　水质", 3)
para(doc, "水质反映水体的可用性。本流域上游为天然山区，无工业点源，也无集中式饮用水源地，"
          "水质监测以掌握本底状况、发现异常变化为目的。监测项目选取反映有机污染与富营养化的"
          "四项常规指标，即 pH、溶解氧、高锰酸盐指数与氨氮，评价标准执行《地表水环境质量标准》"
          "（GB 3838—2002）Ⅲ 类限值。")
para(doc, "监测断面设在 K 断面出口，控制全流域下泄水质，设站 1 处。指标超出 Ⅲ 类限值时，"
          "由预警模块生成告警并提示人工取样复核。考虑到流域内无污染源，暂不设加密断面；"
          "若今后在上游增设取水口或旅游设施，再按饮用水源地要求增设加密站。")

heading(doc, "1.2.4　时间", 3)
para(doc, "时间维度要求数据具有连续、等间隔、可对齐的时序特征。具体有四条：一是时标统一，"
          "全部测站以中心站时间为准，每日经北斗或网络授时校时一次，误差控制在 1 s 以内；"
          "二是间隔统一，全部测站按 5 min 整点采样，便于多站对比和面雨量计算；"
          "三是时序完整，缺测时段必须显式标记为“缺测”，不允许用插值掩盖；"
          "四是长系列存档，原始观测按年归档，保留原始记录不覆盖。")
para(doc, "数据时效也有要求：从传感器采集到中心站入库不超过 1 min，保证值班人员看到的是当前水情"
          "而不是过时水情。历史序列至少保存 5 年，满足年际对比与频率分析的需要。")

heading(doc, "1.2.5　位置", 3)
para(doc, "位置维度要求每个观测值都能唯一对应到一个空间点，并保证点位具有代表性。"
          "全流域统一采用 CGCS2000 国家大地坐标系，平面精度优于 10 m，经纬度记录到 0.0001°；"
          "高程采用 1985 国家高程基准，精度优于 1 m，与断面测量保持一致。")
para(doc, "点位选择遵循三条规则：雨量站设在子流域中心或山区暴雨中心，代表该片降雨输入；"
          "流量站设在汇口上下游各约 700 m，上游站测支流来水、下游站测汇合后总流量，"
          "两站相减可得区间产流；水位站设在干流控制断面，断面要求稳定、顺直、无回流。"
          "所有站点均须避开滑坡体、雪崩区和洪水淹没线以下位置。")

heading(doc, "1.3　测站建设需求", 2)
para(doc, "本节回答“为了测到上述内容，需要建什么站、建多少、建在哪里、怎么建”。"
          "全流域共布设测站 26 处，其中雨量站 9 处、流量站 11 处、水位站 2 处、水质站 1 处、"
          "气象站 3 处。气象站虽不直接测水量，但为蒸发、气温订正与融雪计算提供参数，一并纳入建设。")

heading(doc, "1.3.1　测水位需求", 3)
para(doc, "测水位需求包括站点数量、布设位置与观测方式三方面。干流每隔约 12 km 设一处控制断面，"
          "支流汇口上下游各设一处，出口设总控制断面，合计 8 处断面观测水位（干流控制站 6 处、"
          "水位站 2 处）。各站同步观测水温，用于冰情判断。")
para(doc, "观测设备以雷达水位计为主、压力式水位计为辅。雷达式非接触测量，不受泥沙淤积、漂浮物和"
          "结冰影响，适合高寒山区长期无人值守；压力式作为备份，在雷达受冰面干扰时启用。"
          "两者安装在同一断面的不同位置，互为校核。安装高度要求探头距最高洪水位 1 m 以上，"
          "立杆按 30 年一遇风压设计并加装拉线；每站配水尺一组，用于人工比测，每年校核 2 次。")

heading(doc, "1.3.2　测流量需求", 3)
para(doc, "测流量需求的核心是“测得准、测得到”。准，指关系曲线率定到位，测验误差不超过 ±5%；"
          "到，指洪水期也能测到，不能因为水大、沙多、天冷而中断。为此在 11 处流量站"
          "（支流入口 5 处、干流控制 6 处）配置 ADCP 多普勒流速仪为主、雷达波流速仪为备，"
          "断面设简易缆道或测流桥，洪水期采用非接触测验，禁止人员下水。")
para(doc, "日常流量由水位查关系曲线推求，5 min 一次；流量测验常规每月 1 次，洪水期在涨水段、"
          "峰顶、落水段各测 1～3 次。关系曲线在汛前、汛后各复测一次，遇到断面冲淤明显变化时"
          "随时复测。支流站与干流站采用“汇水前 + 汇水后”配对布设，两站相减可得区间产流量，"
          "这是本系统流量监测区别于单站监测的关键设计。")

heading(doc, "1.3.3　测站建设需求", 3)
para(doc, "测站建设包含站址条件、土建、供电、防雷与防护五部分。本流域山区交通不便、无市电、"
          "雷暴多发，建设方案须针对这些条件设计。站址要求地基稳定、不被洪水淹没、视线开阔、"
          "尽量靠近便道，同时避开滑坡体与雪崩区；土建采用混凝土基础不小于 0.8 m³，"
          "雨量站立杆 4～6 m、水位站 6～8 m，四周设围栏与警示牌。")
para(doc, "供电采用太阳能板 100～150 W 配低温锂电池 100～150 Ah，按连续阴雨 15 d 无日照配置容量，"
          "电池要求在 -40 ℃ 仍能放出 70% 以上电量。防雷按《建筑物防雷设计规范》（GB 50057—2010）"
          "执行，避雷针保护角不大于 45°，接地电阻不大于 4 Ω，电源与信号线均加装浪涌保护器。"
          "室外设备防护等级不低于 IP66，接插件采用航空插头并做防水处理，机箱加保温层。")

heading(doc, "1.4　通信需求", 2)
para(doc, "通信是自动测报系统的命脉。流域内信号条件差异很大：出山口及红山嘴一带 4G 覆盖良好，"
          "3200 m 以上中山区基本无公网，部分沟谷连手机信号都没有。通信需求据此分两档设计。")
para(doc, "有公网覆盖的站点采用 4G 模块，以 MQTT 协议向中心站上送，主题按站码划分，"
          "中心站订阅后入库；无公网覆盖的站点采用北斗三号短报文，单次可传 1000 个汉字，"
          "满足 5 min 一条数据的需要。两条链路互为备份：主用链路连续三次失败即自动切换备用链路，"
          "链路状态在页面上可以查看。")
para(doc, "传输指标要求：上报频次 5 min 一次，与采集周期一致；从 RTU 发送到中心站入库不超过 1 min；"
          "测站到报率不低于 95%。山区通信中断是常态，因此要求 RTU 本地缓存不少于 15 d 的数据，"
          "恢复通信后按“站码 + 时间戳 + 要素”去重补传，保证数据不丢不重。安全方面，"
          "北斗采用专用卡，4G 走专网 APN，中心站对上报数据做身份校验。")

heading(doc, "1.5　数据管理需求", 2)
para(doc, "数据管理要解决“存得下、找得到、靠得住、传得出”四个问题。存得下，指容量与周期要够："
          "按 26 站、平均每站 2.5 个要素、每 5 min 一条估算，每日约 1.87 万条记录，"
          "单条约 60 字节，日增约 1.1 MB、年增约 410 MB，原始观测至少保存 5 年。")
para(doc, "找得到，指检索方式要贴合业务：支持按站点、按时间区间、按要素类型三条件任意组合查询，"
          "查询结果可直接导出为 CSV 或 Excel，导出的文件带 BOM，双击即可用 Excel 打开而不乱码。")
para(doc, "靠得住，指数据要可信：入库前做三级质量控制，量程校验剔除超物理量程的异常值，"
          "跳变校验标记与上一时段差值过大的可疑值，超过两个采集周期无数据的记缺测；"
          "质量标志随记录一并入库，页面上以绿、黄、红三色显示，便于人工复核。"
          "入库以“站码 + 时间戳 + 要素”为唯一键，重复记录覆盖，保证不重。")
para(doc, "传得出，指数据能共享：数据库文件每周备份一次、保留 4 周，重大修改前手动备份；"
          "预留接口，可向水情中心与灌区管理单位推送实时数据。")

heading(doc, "1.6　软件需求", 2)
para(doc, "软件需求面向值班与管理人员的日常使用。功能上划分为五类：一是态势展示，提供流域一张图，"
          "以 DEM 为底图叠加水系、子流域与 26 个测站，站点按绿、黄、红三色标识状态，"
          "顶部设关键指标卡片，显示测站总数、在线率、当前最高水位与水库蓄水量；"
          "二是站点信息，用表格列出站名、位置、类型、仪器清单、安装日期与状态，点击可查看"
          "该站的详细参数与传感器配置；三是数据分析，绘制水位历时曲线、流量过程线与雨量柱状图，"
          "支持多站叠加对比与数据导出；四是预警管理，按蓝、黄、橙、红四级分级告警，"
          "阈值可在页面上修改并即时生效，保留历史记录并可统计；五是系统管理，包括用户登录、"
          "阈值维护与日志查询。")
para(doc, "性能上要求页面首屏响应不超过 3 s，支持不少于 20 个用户同时在线，"
          "Chrome、Edge、Safari 及手机浏览器均可正常访问。界面上要求一屏可见关键指标，"
          "异常状态用颜色与闪烁突出，值班员十分钟内可上手。运行环境为 Python 3.12 配 SQLite 数据库，"
          "以 Docker 容器交付，一条命令即可启动，便于在值班室或笔记本上部署演示。")

heading(doc, "1.7　需求汇总", 2)
para(doc, "将上述需求按对象、内容、需求三个层次汇总，形成本系统的需求清单，见表 1-2。"
          "该清单既是设计依据，也是后期验收的对照表。")
table(doc, ["层次", "需求要点", "落实方式"],
      [["对象", "K 断面以上流域地表水，兼顾时空属性", "1711.07 km²，26 个测站"],
       ["内容", "水位、流量、水质三类要素 + 时间、位置两个维度", "17 类监测要素，5 min 一条"],
       ["测水位需求", "8 处断面，±3 mm，雷达为主压力式为辅", "干流控制站 6 + 水位站 2"],
       ["测流量需求", "11 处断面，±5%，ADCP 测验 + 关系曲线", "支流 5 + 干流控制 6"],
       ["测站建设需求", "26 处，耐 -35 ℃ 低温，太阳能供电，防雷接地", "混凝土基础 + 太阳能 + 避雷针"],
       ["通信需求", "4G/北斗双通道，到报率 ≥95%，断点续传", "MQTT + 北斗短报文 + 本地缓存"],
       ["数据管理需求", "7 类数据表，三级质控，三条件检索，可导出", "SQLite + 质控规则 + CSV/Excel"],
       ["软件需求", "一张图、站点详情、数据分析、预警、导出", "Web 系统 + Docker 部署"]],
      widths=[3.2, 7.6, 4.6], cap="表 1-2　需求汇总表", left_cols=0)

doc.save(DOCX)
print("已生成:", DOCX)
