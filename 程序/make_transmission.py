#!/usr/bin/env python3
"""生成《数据传输》章节：通信条件、方案比选与费用、协议选择、平台搭建。"""
import os
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "报告书")
DOCX = os.path.join(OUT, "数据传输.docx")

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

# ================================================================ 正文
heading(doc, "1　数据传输", 1)

heading(doc, "1.1　数据传输是干什么的", 2)
para(doc, "测站采集到的水位、流量、雨量等数据，最终要送到中心站的数据库里，值班人员才能在网页上看到。"
          "数据传输这一段，负责的就是把数据从测站的 RTU 送到中心服务器，也就是常说的“最后一公里”。")
para(doc, "它是整个自动测报系统的咽喉。传感器测得再准，数据传不回来就是死数据；传输链路一断，"
          "洪水期最关键的几个小时就变成盲区。因此这一段的好坏，直接决定三个指标："
          "**到报率**（该来的数据来了多少）、**时效性**（数据晚了多久）、**可靠性**（断网后能不能补回来）。"
          "任务书把“数据采集与传输”单列为一节，原因也在这里。")

heading(doc, "1.2　这一部分要完成的工作", 2)
para(doc, "具体要做四件事，顺序不能颠倒：")
para(doc, "第一，摸清测站的通信条件。26 个站分布在 2183～5097 m 的高差上，有的在出山口有 4G 信号，"
          "有的在 3500 m 的沟里连手机都打不通。不先弄清这个，后面选什么都靠猜。")
para(doc, "第二，把可用的通信方式列出来比较，算出各自的费用，选定一套能落地的方案。"
          "比较不能只看设备单价，要把五年的通信费算进去——有些方案设备便宜但月租贵，有些反过来。")
para(doc, "第三，选定通信协议。HTTP、WebSocket、MQTT 都能传数据，但开销、实时性、弱网表现差别很大，"
          "要结合山区链路的实际情况选。")
para(doc, "第四，把通信平台搭起来。选定 Broker 软件，完成部署、主题设计与安全配置，"
          "让测站能真正接入、数据能真正落到库里。")

heading(doc, "1.3　测站通信条件", 2)
heading(doc, "1.3.1　地形与公网覆盖情况", 3)
para(doc, "流域内海拔从出山口 2183 m 升至源头 5097 m，相对高差近 3000 m，沟谷深切、山体遮挡严重。"
          "公网信号随海拔升高迅速衰减：出山口与红山嘴一带 4G 信号满格；2500～3200 m 的中山区"
          "信号时有时无，雨雪天气容易掉线；3200 m 以上基本无公网覆盖，只在个别山脊能收到微弱信号。")
para(doc, "按海拔把 26 个测站分为三带，结果见表 1-1。可以看到，**20 个站（77%）位于 3200 m 以上**，"
          "这意味着大多数站点根本无法依赖公网，通信方案必须以卫星手段为主。")
table(doc, ["海拔带", "站点数", "占比", "公网覆盖情况", "主要站点"],
      [["低海拔（<2500 m）", "3", "11.5%", "4G 良好，信号满格", "SW-02、SZ-01、QX-01"],
       ["中海拔（2500～3200 m）", "3", "11.5%", "4G 弱覆盖，雨雪易掉线", "YL-06、DL-06、SW-01"],
       ["高海拔（≥3200 m）", "20", "77.0%", "基本无公网", "其余 20 站（含 3 个暴雨中心站）"]],
      widths=[4.2, 2.0, 1.8, 4.0, 4.4], cap="表 1-1　测站海拔分布与公网覆盖情况", left_cols=4)

heading(doc, "1.3.2　可用通信方式比较", 3)
para(doc, "结合山区条件，可用的通信方式有五类，技术特性比较见表 1-2。")
table(doc, ["方式", "覆盖条件", "带宽", "时延", "优点", "缺点"],
      [["4G/NB-IoT", "需公网覆盖", "4G：Mbps 级；NB：几十 kbps", "<1 s",
        "设备便宜、带宽大、可远程配置", "山区无覆盖；需月租"],
       ["北斗短报文", "全国无盲区", "单次 ≤1000 汉字", "5～60 s",
        "不依赖地面网络、抗灾能力强", "带宽小、按条计费、时延大"],
       ["无线数传电台", "视距 10～20 km，需中继", "9.6～19.2 kbps", "<1 s",
        "免通信费、自主可控", "需建中继站、需频率审批、山区遮挡严重"],
       ["卫星（天通/海事）", "全国覆盖", "几十～几百 kbps", "1～3 s",
        "带宽较大、可传图片", "终端与流量费昂贵（万元级）"],
       ["有线（光纤/RS485）", "需布线", "高", "极低",
        "最稳定、免月租", "山区布线成本极高，仅站房内可用"]],
      widths=[2.6, 3.0, 3.2, 1.6, 3.4, 3.0], size=8.2,
      cap="表 1-2　可用通信方式技术特性比较", left_cols=0)

heading(doc, "1.3.3　通信方案选定", 3)
para(doc, "五种方式没有一种能独自覆盖全部 26 个站，因此采用“分带组合”的方案：")
para(doc, "低海拔 3 站以 4G 为主，成本最低、带宽最大，可支持远程参数下发；中海拔 3 站以 4G 为主、"
          "北斗为备，正常走 4G，连续三次发送失败自动切换北斗；高海拔 20 站以北斗短报文为主，"
          "这 20 个站没有别的选择。")
para(doc, "需要说明的是，北斗带宽很小，不能按 5 min 一帧全量发送。因此对北斗链路单独设计了"
          "“压缩 + 打包 + 事件触发”策略：常规时段每 30 min 发送一帧，一帧内打包 6 条 5 min 观测；"
          "当任一要素越过阈值时立即补发一帧，保证预警不迟于 1 min 到达中心站。"
          "这样既控制了通信量，又不牺牲预警时效。")

heading(doc, "1.4　通信方案费用比较", 2)
heading(doc, "1.4.1　比价口径", 3)
para(doc, "设备单价只占一小部分，真正拉开差距的是五年的通信费。因此统一按五年总拥有成本（TCO）比较，"
          "包含三项：通信设备购置费（一次性）、通信费（按年计）、维护费（按通信设备投资的 5%/年计）。")
para(doc, "需要说明的是，本节只比较**通信部分**的费用，不含传感器、RTU、太阳能供电与土建——"
          "这部分与通信方式无关，整站设备投资约 3～5 万元（见报告 3.6 节测站设备配置清单）。"
          "价格取市场参考价，四舍五入到十元，用于方案间的相对比较，不作为采购报价。")

heading(doc, "1.4.2　单站费用", 3)
para(doc, "四种可选方式的单站五年费用见表 1-3。4G 的通信费按 5 元/月计（含 100 MB 流量，"
          "对每 5 min 一帧的数据量绰绰有余）；北斗按 960 元/年计（包 2 万条/年，"
          "按 30 min 一帧约 1.75 万条/年，留有余量）；电台需分摊中继站投资；"
          "卫星按终端 1 万元、流量 2000 元/年计。")
table(doc, ["方式", "设备费/元", "通信费/元·年⁻¹", "维护费/元·年⁻¹", "五年合计/元"],
      [["4G", "150", "60", "10", "500"],
       ["北斗短报文", "4500", "960", "230", "10,450"],
       ["无线数传电台（含中继分摊）", "3500", "0", "180", "4,400"],
       ["卫星（天通）", "10000", "2000", "500", "22,500"]],
      widths=[5.2, 2.6, 3.0, 3.0, 2.8], cap="表 1-3　单站五年总拥有成本比较", left_cols=0)
para(doc, "单看费用，4G 最便宜，北斗是它的 20 倍。但 4G 在 20 个高海拔站根本用不了，"
          "所以真正的比较要在“能用的方案”之间做。")

heading(doc, "1.4.3　全网费用", 3)
para(doc, "按 1.3.3 的分带方案计算全网五年费用，结果见表 1-4。作为对照，同时列出"
          "“全部使用北斗”和“全部使用卫星”两种极端方案。")
table(doc, ["方案", "低海拔 3 站", "中海拔 3 站", "高海拔 20 站", "五年合计/元", "年均/元"],
      [["分带组合（选定）", "4G：1,500", "4G+北斗：32,850", "北斗：209,000", "243,350", "48,670"],
       ["全部北斗", "31,350", "31,350", "209,000", "271,700", "54,340"],
       ["全部卫星", "67,500", "67,500", "450,000", "585,000", "117,000"]],
      widths=[3.6, 2.8, 3.2, 3.0, 2.8, 2.2], cap="表 1-4　全网五年通信费用比较", left_cols=0)
para(doc, "分带组合方案比全部使用北斗节省 28,350 元（10.4%），比全部使用卫星节省 341,650 元（58.4%）。"
          "节省主要来自低、中海拔 6 个站改用 4G——虽然只占站点数的 23%，但北斗终端与通信费 "
          "单站是 4G 的 20 倍，省下来很可观。")

heading(doc, "1.4.4　选定结论", 3)
para(doc, "综合技术可行性与费用，确定采用“低海拔 4G、中海拔 4G+北斗、高海拔北斗”的分带组合方案，"
          "全网五年通信投入约 24.3 万元，年均 4.9 万元。该方案在保证 20 个无公网站点可通的前提下，"
          "把有条件的 6 个站的费用压到最低，是技术与经济的最优折中。")

heading(doc, "1.5　通信协议选择", 2)
heading(doc, "1.5.1　三种协议比较", 3)
para(doc, "链路确定后，还要确定数据在链路上怎么组织。可选的有 HTTP、WebSocket 与 MQTT 三种，"
          "它们在报文开销、实时性和弱网表现上差别明显，比较见表 1-5。")
table(doc, ["对比项", "HTTP", "WebSocket", "MQTT"],
      [["通信模型", "请求/响应，客户端拉取", "全双工长连接", "发布/订阅，服务端推送"],
       ["最小报文开销", "约 200～800 字节（含头部）", "帧头 2～14 字节", "固定头 2 字节"],
       ["实时性", "差，靠轮询，延迟等于轮询间隔", "好，毫秒级", "好，毫秒级"],
       ["弱网表现", "每次重建连接，山区易失败", "断线需重连，需自行处理", "心跳 + 自动重连 + 离线消息"],
       ["消息可靠性", "靠应用层自行保证", "无内置机制，需自实现", "内置 QoS 0/1/2 三档"],
       ["一对多分发", "不支持，每个订阅者单独请求", "需自行实现", "原生支持，一次发布多方订阅"],
       ["离线检测", "无", "需自行实现", "遗嘱消息（LWT）自动上报"],
       ["实现复杂度", "低", "中（需自建协议）", "低（协议已标准化）"]],
      widths=[3.0, 4.4, 4.2, 4.4], size=8.4,
      cap="表 1-5　HTTP、WebSocket、MQTT 三种协议比较", left_cols=0)

heading(doc, "1.5.2　选定 MQTT 的理由", 3)
para(doc, "选定 MQTT，理由有五条，都直接对应本流域的实际情况：")
para(doc, "第一，报文开销最小。MQTT 固定头只有 2 字节，而 HTTP 一个请求动辄几百字节。"
          "对北斗短报文这种按条计费、单次容量有限的链路，报文开销直接等于钱，这一条是决定性的。")
para(doc, "第二，内置 QoS。北斗链路丢包是常态，MQTT 的 QoS 1 保证“至少到达一次”，"
          "配合数据中心按“站码+时间戳+要素”去重，就能做到不丢不重；换成 HTTP 或 WebSocket，"
          "这套重传与去重逻辑要自己写，容易出漏洞。")
para(doc, "第三，遗嘱消息解决离线判断。测站掉电或断网时，Broker 会自动发布该站的遗嘱消息，"
          "中心站据此把站点状态置为“离线”并在页面上显示黄色。用 HTTP 轮询做不到这一点——"
          "服务器只能靠超时猜，既慢又不准。")
para(doc, "第四，一对多天然支持。一条数据发布后，Web 页面、预警模块、历史归档、第三方接口"
          "可以各自订阅，互不影响。HTTP 下每个使用方都要单独请求一次，站多了会把服务器压垮。")
para(doc, "第五，心跳机制适配弱网。MQTT 的 keepalive 允许客户端在链路不稳定时维持会话，"
          "短暂断连后自动恢复，不需要重建整个连接。山区 4G 频繁闪断的场景下，这一点很关键。")
para(doc, "至于 WebSocket，它的开销和实时性都不错，但它是“传输通道”而不是“消息协议”——"
          "QoS、重连、离线消息、订阅关系全都要自己实现，等于把 MQTT 已经做好的事重做一遍，"
          "在课程设计的时间与可靠性要求下不划算。")

heading(doc, "1.5.3　主题设计与 QoS 策略", 3)
para(doc, "主题按“系统/站类/站码/用途”四级组织，便于用通配符批量订阅：")
code(doc, """manas/rain/YL-01/data        雨量站上行数据
manas/flow/DL-01/data        径流站上行数据
manas/+/+/status             所有站的在线状态（遗嘱消息）
manas/cmd/DL-01              向指定站下发指令""")
para(doc, "QoS 按数据重要性分档：常规观测用 QoS 1（至少一次），保证不丢；"
          "预警与阈值变更指令用 QoS 1 并保留消息（retain），新订阅者上线即可拿到最新状态；"
          "心跳与状态用 QoS 0，丢了不影响业务。")

heading(doc, "1.6　通信平台搭建", 2)
heading(doc, "1.6.1　Mosquitto 与 EMQX 比较", 3)
para(doc, "MQTT 需要一个 Broker 做消息中转，常用的开源平台有 Mosquitto 与 EMQX，比较见表 1-6。")
table(doc, ["对比项", "Mosquitto", "EMQX"],
      [["开发语言", "C", "Erlang/OTP"],
       ["安装包大小", "约 10 MB", "约 100 MB（镜像数百 MB）"],
       ["内存占用", "数 MB 级", "数百 MB 级"],
       ["单机连接数", "万级", "百万级"],
       ["集群能力", "不支持（需 bridge 桥接）", "原生分布式集群"],
       ["管理界面", "无，靠命令行工具", "内置 Dashboard，可视化监控"],
       ["规则引擎", "无", "有，可直连数据库、Kafka"],
       ["协议支持", "MQTT 3.1/3.1.1/5.0", "MQTT 及 MQTT-SN、CoAP、LwM2M"],
       ["部署难度", "低，单配置文件", "中，需调优与集群规划"],
       ["适用规模", "中小规模、边缘节点", "大规模、企业级"]],
      widths=[3.0, 6.0, 6.6], size=8.4,
      cap="表 1-6　Mosquitto 与 EMQX 比较", left_cols=0)

heading(doc, "1.6.2　选定与搭建方案", 3)
para(doc, "本系统只有 26 个测站、单台服务器、内网环境，并发连接数不超过 100，"
          "EMQX 的集群与百万连接能力完全用不上，反而带来更大的镜像、更高的内存占用和更多的配置项。"
          "因此选定 **Mosquitto**：一个 10 MB 的镜像、一份配置文件即可跑起来，"
          "资源占用小，适合部署在值班室的小型服务器甚至工控机上。")
para(doc, "若将来站点扩至千级或需要多节点容灾，再平滑迁移到 EMQX——两者都遵循 MQTT 标准，"
          "客户端代码不需要改。")
para(doc, "部署采用 Docker Compose，与 Web 服务同处一个编排文件：")
code(doc, """services:
  mosquitto:
    image: eclipse-mosquitto:2
    container_name: manas-mqtt
    ports:
      - "1883:1883"      # MQTT
      - "9001:9001"      # WebSocket（备用）
    volumes:
      - ./mosquitto/mosquitto.conf:/mosquitto/config/mosquitto.conf
      - ./mosquitto/data:/mosquitto/data
      - ./mosquitto/log:/mosquitto/log
    restart: unless-stopped""")
para(doc, "配置文件 mosquitto.conf 打开持久化、关闭匿名访问、指定密码文件：")
code(doc, """listener 1883
allow_anonymous false
password_file /mosquitto/config/passwd
persistence true
persistence_location /mosquitto/data/
log_dest file /mosquitto/log/mosquitto.log
max_keepalive 120""")
para(doc, "账号用 mosquitto_passwd 生成，一站一号，便于追责与限流。"
          "上线后可用 mosquitto_sub 订阅 manas/# 验证数据是否正常上送：")
code(doc, """mosquitto_sub -h 127.0.0.1 -p 1883 -u YL-01 -P ****** -t 'manas/#' -v""")

heading(doc, "1.6.3　本系统的实际部署状态", 3)
para(doc, "上述方案是面向实际工程的建设设计。课程设计阶段已按其中的通信链路完成两部分工作："
          "一是 Web 服务与数据库以 Docker 容器运行，采集端模拟 RTU 按 Modbus RTU 规约组帧后入库；"
          "二是接入了一个外部 MQTT 平台，以只读账号订阅雨量计与径流站两组主题，"
          "验证了跨网络的发布/订阅链路。")
para(doc, "外部平台的连接参数为：地址 73pd35526.goho.co、端口 12056、MQTT 3.1.1、QoS 1、明文传输，"
          "两条通道分别订阅 Rain/#（70 个雨量计）与 Runoff/#（50 个径流站），"
          "约每 60 s 完成一轮推送。系统以标准库 socket 自行实现 MQTT 客户端，"
          "包含 CONNECT、SUBSCRIBE、PUBLISH、PUBACK 与 PINGREQ 报文处理、变长剩余长度编解码，"
          "以及断线指数退避重连。")
para(doc, "实测结果：服务启动后 90 s 内收齐 120 个站的一轮数据，写入观测记录 664 条，"
          "两条通道状态均为“已连接”；页面新增“MQTT 接入”栏目，按站类分栏展示各站最新值与累计条数。"
          "收到的报文经解析后写入 ext_obs 表，以站号 + 时间 + 要素为唯一键去重，"
          "保留策略与本站数据一致，仅保留最近 24 小时。")
para(doc, "需要说明两点：一是平台侧数据为模拟数据，供联调使用，本系统接入的是真实的 MQTT 协议链路，"
          "而非模拟的协议交互；二是自建采集器与 MQTT 接入两条链路相互独立，"
          "前者验证 Modbus RTU 现场采集，后者验证 MQTT 无线分发，合起来覆盖了任务书 1.2 节的两种传输形式。")

doc.save(DOCX)
print("已生成:", DOCX)
