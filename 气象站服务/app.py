#!/usr/bin/env python3
"""玛纳斯河流域水文自动测报系统 —— Web 端（标准库实现，无第三方依赖）"""
import csv
import io
import threading
import json
import os
import urllib.parse
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import db
import charts
import collector as C
import realtime as RT
import mqtt_client as MQ
import forecast as FC

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8000"))
SITE = os.environ.get("SITE_NAME", "玛纳斯河流域水文自动测报系统")
HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")

USERS = {}  # 账号已迁移至数据库 users 表
SESSIONS = {}

STATUS_COLOR = {"online": "#22c55e", "offline": "#eab308", "alarm": "#ef4444"}


def src_label(src):
    """对外显示的数据源名称"""
    return "和风天气" if src else "—"
STATUS_TEXT = {"online": "正常", "offline": "离线", "alarm": "告警"}
LEVEL_COLOR = {"蓝": "#3b82f6", "黄": "#eab308", "橙": "#f97316", "红": "#ef4444"}

# ---------------------------------------------------------------- 状态
def station_status(st, active_codes):
    if st["code"] in active_codes:
        return "alarm"
    last = st.get("last_ts")
    if not last:
        return "offline"
    try:
        dt = datetime.strptime(last, "%Y-%m-%d %H:%M")
    except Exception:
        return "offline"
    return "online" if (datetime.now() - dt) < timedelta(minutes=45) else "offline"


def spread(points, min_sep=2.6, iters=60):
    """把靠得太近的点互相推开，避免视觉重叠（只改显示，不改真实坐标）"""
    pts = [[i, x, y] for i, (x, y) in enumerate(points)]
    for _ in range(iters):
        moved = False
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                dx = pts[j][1] - pts[i][1]
                dy = pts[j][2] - pts[i][2]
                d = (dx * dx + dy * dy) ** 0.5
                if d < min_sep:
                    if d < 1e-6:
                        dx, dy, d = 0.01, 0.01, 0.014
                    push = (min_sep - d) / 2
                    ux, uy = dx / d, dy / d
                    pts[i][1] -= ux * push; pts[i][2] -= uy * push
                    pts[j][1] += ux * push; pts[j][2] += uy * push
                    moved = True
        if not moved:
            break
    out = [None] * len(points)
    for i, x, y in pts:
        out[i] = (min(99.0, max(1.0, x)), min(99.0, max(1.0, y)))
    return out


def active_alarm_codes():
    return {a["station_code"] for a in db.alerts(active_only=True)}


# ---------------------------------------------------------------- 页面框架
CSS = """
:root{
  --bg:#04080f; --bg2:#070d18; --panel:rgba(10,20,35,.62); --panel-solid:#0a1421;
  --line:rgba(56,189,248,.16); --line2:rgba(56,189,248,.34);
  --txt:#e8f2ff; --dim:#8ba3c0; --dim2:#5d7791;
  --cyan:#22d3ee; --blue:#38bdf8; --violet:#a78bfa; --green:#22c55e;
  --yellow:#eab308; --red:#ef4444; --mono:"SF Mono",Menlo,Consolas,monospace;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{
  background:
    radial-gradient(900px 520px at 12% -8%, rgba(34,211,238,.10), transparent 60%),
    radial-gradient(760px 460px at 92% 4%, rgba(167,139,250,.09), transparent 62%),
    linear-gradient(180deg,#04080f 0%,#050b14 42%,#04080f 100%);
  background-attachment:fixed;
  color:var(--txt);
  font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
  -webkit-font-smoothing:antialiased;
  font-size:14px; line-height:1.6; min-height:100vh; position:relative;
}
/* 背景网格 + 扫描线 */
body .cursor-glow{
  position:fixed;left:0;top:0;width:420px;height:420px;margin:-210px 0 0 -210px;
  z-index:0;pointer-events:none;border-radius:50%;
  background:radial-gradient(circle,rgba(34,211,238,.10),rgba(34,211,238,.03) 45%,transparent 70%);
  transition:transform .12s ease-out;will-change:transform;
}
body .aurora{
  position:fixed; inset:-20%; z-index:0; pointer-events:none;
  background:
    radial-gradient(38% 32% at 20% 18%, rgba(34,211,238,.20), transparent 62%),
    radial-gradient(34% 30% at 78% 12%, rgba(167,139,250,.17), transparent 64%),
    radial-gradient(40% 34% at 62% 82%, rgba(56,189,248,.14), transparent 66%);
  filter:blur(24px); animation:drift 26s ease-in-out infinite alternate;
}
@keyframes drift{
  0%{transform:translate3d(-2%,-1%,0) scale(1)}
  50%{transform:translate3d(2%,2%,0) scale(1.06)}
  100%{transform:translate3d(-1%,3%,0) scale(1.02)}
}
body::before{
  content:""; position:fixed; inset:0; pointer-events:none; z-index:0;
  background-image:
    linear-gradient(rgba(56,189,248,.045) 1px, transparent 1px),
    linear-gradient(90deg, rgba(56,189,248,.045) 1px, transparent 1px);
  background-size:56px 56px, 56px 56px;
  mask-image:radial-gradient(circle at 50% 20%, #000 30%, transparent 78%);
  -webkit-mask-image:radial-gradient(circle at 50% 20%, #000 30%, transparent 78%);
}


a{color:var(--blue);text-decoration:none}
a:hover{color:var(--cyan)}

/* ---------------- 顶栏 */
.top{
  display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap;
  padding:13px 26px;position:sticky;top:0;z-index:60;
  background:linear-gradient(180deg, rgba(6,12,22,.94), rgba(6,12,22,.72));
  border-bottom:1px solid var(--line);
  backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);
}
.top::after{
  content:"";position:absolute;left:0;right:0;bottom:-1px;height:1px;
  background:linear-gradient(90deg,transparent,rgba(34,211,238,.85),rgba(167,139,250,.7),transparent);
  box-shadow:0 0 12px rgba(34,211,238,.45);
}
.brand{display:flex;align-items:center;gap:11px;font-size:16.5px;font-weight:600;letter-spacing:.4px}
.brand i{
  width:9px;height:9px;border-radius:50%;background:var(--cyan);
  box-shadow:0 0 0 4px rgba(34,211,238,.14),0 0 14px var(--cyan);
  animation:blip 2.4s ease-in-out infinite;
}
@keyframes blip{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.45;transform:scale(.82)}}
.top h1{
  margin:0;font-size:22px;font-weight:600;letter-spacing:.6px;
  background:linear-gradient(92deg,#eaf6ff,#7dd3fc 60%,#c4b5fd);
  -webkit-background-clip:text;background-clip:text;color:transparent;
  display:flex;align-items:center;gap:10px;
}
.top h1::before{
  content:"";width:4px;height:23px;border-radius:2px;
  background:linear-gradient(180deg,var(--cyan),var(--violet));
  box-shadow:0 0 12px rgba(34,211,238,.7);
}

/* ---------------- 导航 */
.nav{display:flex;align-items:center;gap:4px;flex-wrap:wrap}
.nav a{
  color:var(--dim);font-size:13px;padding:7px 13px;border-radius:8px;
  transition:.18s;border:1px solid transparent;position:relative;
}
.nav a:hover{color:var(--txt);background:rgba(56,189,248,.08);border-color:var(--line)}
.nav a.on{
  color:#03121b;background:linear-gradient(180deg,#67e8f9,#22d3ee);
  border-color:transparent;font-weight:600;
  box-shadow:0 0 18px rgba(34,211,238,.35);
}
.nav a.exit{color:var(--dim2);margin-left:8px}
.nav a.exit:hover{color:var(--red);border-color:rgba(239,68,68,.35);background:rgba(239,68,68,.08)}

/* ---------------- 容器 */
.wrap{max-width:1480px;margin:0 auto;padding:22px 26px 44px;position:relative;z-index:1}

/* ---------------- 卡片 */
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(196px,1fr));gap:14px;margin-bottom:18px}
.card{
  position:relative;overflow:hidden;
  background:linear-gradient(160deg, rgba(12,24,40,.86), rgba(8,16,28,.72));
  border:1px solid var(--line);border-radius:14px;padding:16px 18px;
  transition:.2s;backdrop-filter:blur(8px);
}
.card::before{
  content:"";position:absolute;inset:0 0 auto 0;height:1.5px;
  background:linear-gradient(90deg,transparent,rgba(34,211,238,.9),rgba(167,139,250,.7),transparent);
  background-size:220% 100%;
  animation:sweep 4.2s linear infinite;opacity:.85;
}
@keyframes sweep{0%{background-position:220% 0}100%{background-position:-220% 0}}
.card::after{
  content:"";position:absolute;right:-40px;top:-40px;width:110px;height:110px;border-radius:50%;
  background:radial-gradient(circle, rgba(34,211,238,.13), transparent 68%);
}
.card:hover{border-color:rgba(34,211,238,.6);transform:translateY(-3px);
  box-shadow:0 14px 38px rgba(0,0,0,.55),0 0 24px rgba(34,211,238,.20)}
.card .v{background:linear-gradient(180deg,#ffffff,#7dd3fc);
  -webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.card .k{color:var(--dim);font-size:12.5px;display:flex;align-items:center;gap:6px;letter-spacing:.3px}
.card .k svg{opacity:.95}
.card .v{
  font-family:var(--mono);font-size:27px;font-weight:600;letter-spacing:.5px;
  margin:7px 0 2px;color:#f2fbff;text-shadow:0 0 22px rgba(34,211,238,.35);
}
.card .u{font-size:12.5px;color:var(--dim);margin-left:4px;font-family:-apple-system,sans-serif}
.card .s{color:var(--dim2);font-size:11.5px;letter-spacing:.2px}
.card .spark{position:absolute;right:12px;bottom:10px;opacity:.45}
.kpi-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}

/* ---------------- 面板 */
.panel>h2::after,.panel>h3::after{
  content:"";position:absolute;left:18px;right:18px;top:0;height:1px;
  background:linear-gradient(90deg,transparent,rgba(34,211,238,.55),transparent);
  background-size:220% 100%;animation:sweep 6s linear infinite;opacity:.6;pointer-events:none;
}
.panel{
  position:relative;background:var(--panel);border:1px solid var(--line);
  border-radius:14px;padding:18px 20px;margin-bottom:16px;
  backdrop-filter:blur(9px);-webkit-backdrop-filter:blur(9px);
}
.panel::before,.panel::after{
  content:"";position:absolute;width:16px;height:16px;pointer-events:none;z-index:2;
  border-color:rgba(34,211,238,.85);border-style:solid;border-width:0;
  filter:drop-shadow(0 0 5px rgba(34,211,238,.55));
}
.panel::before{left:-1px;top:-1px;border-left-width:1px;border-top-width:1px;border-radius:14px 0 0 0}
.panel::after{right:-1px;bottom:-1px;border-right-width:1px;border-bottom-width:1px;border-radius:0 0 14px 0}
.panel h2,.panel h3{
  margin:0 0 13px;font-size:14.5px;font-weight:600;color:#dcecff;letter-spacing:.4px;
  display:flex;align-items:center;gap:9px;justify-content:space-between;
}
.panel h2::before,.panel h3::before{
  content:"";width:3px;height:13px;border-radius:2px;flex:none;
  background:linear-gradient(180deg,var(--cyan),var(--violet));
  box-shadow:0 0 10px rgba(34,211,238,.6);
}
.panel h2>span,.panel h3>span{flex:none}
.panel h2{justify-content:flex-start}
.panel h3 .r{margin-left:auto;font-weight:400;color:var(--dim);font-size:12px}

/* ---------------- 表格 */
table{width:100%;border-collapse:separate;border-spacing:0;font-size:13px}
th,td{padding:9px 11px;text-align:center;border-bottom:1px solid rgba(56,189,248,.09)}
th{
  color:var(--dim);font-weight:500;font-size:12px;letter-spacing:.5px;text-transform:none;
  background:rgba(56,189,248,.05);position:sticky;top:0;z-index:2;
  border-bottom:1px solid transparent;
  background-image:linear-gradient(rgba(56,189,248,.05),rgba(56,189,248,.05)),
    linear-gradient(90deg,transparent,rgba(34,211,238,.55),transparent);
  background-size:100% 100%, 100% 1px;background-position:0 0, 0 100%;
  background-repeat:no-repeat;
}
.card .v,.st-v,td.mono,.mono{font-variant-numeric:tabular-nums}
tbody tr{transition:.15s}
tbody tr:hover td{background:rgba(34,211,238,.09)}
tbody tr:hover td:first-child{box-shadow:inset 2px 0 0 var(--cyan)}
tbody tr:last-child td{border-bottom:none}
td .mono,.mono{font-family:var(--mono);letter-spacing:.3px;color:#bfe4ff}

/* ---------------- 徽标 / 标签 */
.badges{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.badge{
  display:inline-flex;align-items:center;gap:6px;padding:5px 11px;border-radius:20px;
  background:rgba(56,189,248,.07);border:1px solid var(--line);color:#a8c4e0;font-size:12px;
}
.badge i{width:7px;height:7px;border-radius:50%;box-shadow:0 0 8px currentColor}
.chips{display:flex;gap:8px;flex-wrap:wrap;justify-content:center;margin-top:12px}
.chip{
  display:inline-flex;align-items:center;gap:5px;padding:4px 11px;border-radius:20px;
  background:rgba(56,189,248,.06);border:1px solid var(--line);color:var(--dim);font-size:12px;
}
.chip b{color:var(--cyan);font-family:var(--mono)}
.tag{display:inline-block;padding:2px 8px;border-radius:6px;font-size:11.5px;letter-spacing:.3px}
.pill{display:inline-block;padding:3px 10px;border-radius:20px;font-size:12px;border:1px solid var(--line)}
.ax{display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;
  border-radius:6px;background:rgba(56,189,248,.1);color:var(--blue);font-size:11px;
  border:1px solid var(--line);transition:.15s}
tr:hover .ax{background:rgba(34,211,238,.22);color:#fff;border-color:var(--line2)}
.sdot{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:6px;vertical-align:middle}

/* ---------------- 按钮 / 表单 */
button{
  background:linear-gradient(180deg,rgba(34,211,238,.16),rgba(34,211,238,.06));
  color:#cdf3ff;border:1px solid var(--line2);border-radius:9px;padding:8px 15px;
  font-size:13px;cursor:pointer;transition:.18s;font-weight:500;letter-spacing:.3px;
}
button:hover{
  background:linear-gradient(180deg,rgba(34,211,238,.3),rgba(34,211,238,.12));
  border-color:var(--cyan);color:#fff;box-shadow:0 0 18px rgba(34,211,238,.28);
}
button.ghost{background:transparent;color:var(--dim);border-color:var(--line)}
button.ghost:hover{color:var(--cyan);border-color:var(--line2);box-shadow:none}
button.danger{background:rgba(239,68,68,.12);border-color:rgba(239,68,68,.42);color:#ffb4b4}
button.danger:hover{background:rgba(239,68,68,.22);box-shadow:0 0 16px rgba(239,68,68,.25)}
form.inline{display:inline-flex;gap:8px;align-items:center;flex-wrap:wrap}
select,input[type=text],input[type=number],input[type=password]{
  background:rgba(4,10,20,.85);border:1px solid var(--line);color:var(--txt);
  border-radius:9px;padding:8px 11px;font-size:13px;outline:none;transition:.18s;
}
select:focus,input:focus{border-color:var(--cyan);box-shadow:0 0 0 3px rgba(34,211,238,.12)}
.chk,.checkwrap{display:inline-flex;align-items:center;gap:6px;color:var(--dim);font-size:12.5px;
  background:rgba(56,189,248,.05);border:1px solid var(--line);border-radius:8px;padding:6px 11px;
  cursor:pointer;transition:.15s}
.chk:hover,.checkwrap:hover{border-color:var(--line2);color:var(--txt)}
.chk input{accent-color:var(--cyan);width:14px;height:14px}

/* ---------------- 头部 / 说明 */
.head{margin-bottom:16px;display:flex;justify-content:space-between;align-items:flex-start;
  gap:22px;flex-wrap:wrap}
.head-main{min-width:280px}
.statusbar{display:grid;grid-template-columns:repeat(4,minmax(104px,auto));gap:10px;
  align-content:start}
.st-item{position:relative;background:linear-gradient(160deg,rgba(12,24,40,.8),rgba(8,16,28,.55));
  border:1px solid var(--line);border-radius:10px;padding:9px 14px;min-width:104px;
  overflow:hidden}
.st-item::before{content:"";position:absolute;left:0;top:0;bottom:0;width:2px;
  background:linear-gradient(180deg,var(--cyan),transparent)}
.st-k{display:block;color:var(--dim2);font-size:11.5px;letter-spacing:.3px;margin-bottom:3px}
.st-k::before{content:"";display:inline-block;width:5px;height:5px;border-radius:50%;
  background:var(--cyan);margin-right:5px;vertical-align:middle;
  box-shadow:0 0 6px var(--cyan);animation:led 2.2s ease-in-out infinite}
@keyframes led{0%,100%{opacity:1}50%{opacity:.25}}
.st-v{font-family:var(--mono);font-size:20px;font-weight:600;letter-spacing:.5px;
  display:block;line-height:1.15;text-shadow:0 0 16px currentColor}
.st-v i{font-style:normal;font-size:11.5px;color:var(--dim2);opacity:.85;margin-left:1px}
.head h2{margin:0 0 5px;font-size:19px;font-weight:600;letter-spacing:.4px;
  display:flex;align-items:center;gap:10px}
.head h2::before{content:"";width:4px;height:19px;border-radius:2px;
  background:linear-gradient(180deg,var(--cyan),var(--violet));box-shadow:0 0 12px rgba(34,211,238,.6)}
.head .sub{color:var(--dim);font-size:13px}
.hint{color:var(--dim2);font-size:12px}
.empty{color:var(--dim2);text-align:center;padding:26px 0;font-size:13px}
.err{color:#ff9b9b;background:rgba(239,68,68,.1);border:1px solid rgba(239,68,68,.3);
  border-radius:9px;padding:9px 13px;font-size:13px;margin-bottom:12px}
.foot{margin-top:22px;padding-top:14px;border-top:1px solid var(--line);color:var(--dim2);
  font-size:12px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}
.split{display:grid;grid-template-columns:minmax(0,1.72fr) minmax(290px,.82fr);
  gap:16px;align-items:stretch;margin-bottom:16px}
.split .panel>h2::after,.panel>h3::after{
  content:"";position:absolute;left:18px;right:18px;top:0;height:1px;
  background:linear-gradient(90deg,transparent,rgba(34,211,238,.55),transparent);
  background-size:220% 100%;animation:sweep 6s linear infinite;opacity:.6;pointer-events:none;
}
.panel{margin-bottom:0}
.map-panel{display:flex;flex-direction:column}
.map-panel .map{aspect-ratio:16/10;height:auto;min-height:0;flex:none;width:100%}
.cards-col{display:flex;flex-direction:column}
.cards-col .cards{display:flex;flex-direction:column;gap:11px;height:100%;margin-bottom:0}
.cards-col .card{flex:1;display:flex;flex-direction:column;justify-content:center;padding:13px 16px}
.cards-col .card .v{font-size:23px;margin:4px 0 1px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:1180px){
  .split{grid-template-columns:1fr}
  .map-panel .map{aspect-ratio:16/10;min-height:0}
  .cards-col .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
}
.chart{width:100%;height:auto;max-height:400px;display:block;overflow:visible}
.split-stat{display:grid;grid-template-columns:1.1fr .9fr;gap:16px;margin-bottom:16px}
.split-stat .panel{margin-bottom:0}
.lvlbox{margin-top:6px}
.lvrow{display:flex;align-items:center;gap:10px;margin:7px 0;font-size:12.5px}
.lvtag{width:34px;color:#c7d5e8;font-size:12px}
.lvbar{flex:1;height:8px;border-radius:5px;background:rgba(56,189,248,.1);overflow:hidden}
.lvbar i{display:block;height:100%;border-radius:5px;transition:.4s}
.lvrow b{width:28px;text-align:right;font-family:var(--mono);color:#e8f2ff}
.daybox{display:flex;gap:10px;align-items:flex-end;height:90px;padding-top:8px}
.daybar{display:flex;flex-direction:column;align-items:center;gap:4px;flex:1;font-size:11px;
  color:var(--dim2)}
.daybar i{display:block;width:100%;max-width:26px;border-radius:4px 4px 0 0;
  background:linear-gradient(180deg,#38bdf8,rgba(56,189,248,.25))}
.daybar b{font-family:var(--mono);color:#bfe4ff}
@media(max-width:1180px){.split-stat{grid-template-columns:1fr}}
.qform{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.qform input[type=text],.qform select{min-width:150px;padding:9px 11px;font-size:13px}
.qform button{padding:9px 18px}
.ghost-link{color:var(--dim2);font-size:12.5px;padding:8px 10px}
.ghost-link:hover{color:var(--cyan)}
.tblwrap{max-height:340px;overflow:auto;border-radius:10px}
.tblwrap table{font-size:12.5px}
.chartgrid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.chart-cell{background:rgba(8,16,28,.5);border:1px solid rgba(56,189,248,.12);
  border-radius:10px;padding:10px 12px 4px}
.chart-cell .chart{max-height:220px}
.chart-cap{color:var(--dim);font-size:12px;margin-bottom:4px;display:flex;
  justify-content:space-between}
.chart-cap span{color:var(--dim2);font-family:var(--mono)}
@media(max-width:900px){.chartgrid{grid-template-columns:1fr}}
.chart .ax{fill:#7f93ad;font-size:11px;font-family:var(--mono)}
.panel .chart{padding:2px 0}

/* ---------------- 地图 */
.mapbox{position:relative}
.st-dot{animation:ping 3.4s ease-out infinite}
@keyframes ping{
  0%   {stroke-width:2px; stroke-opacity:.95}
  55%  {stroke-width:9px; stroke-opacity:.22}
  100% {stroke-width:13px; stroke-opacity:0}
}
.st-alarm{animation:pingFast 1.6s ease-out infinite}
@keyframes pingFast{
  0%   {stroke-width:2px; stroke-opacity:1}
  60%  {stroke-width:12px; stroke-opacity:.25}
  100% {stroke-width:16px; stroke-opacity:0}
}
.map::after{content:"";position:absolute;inset:0;pointer-events:none;z-index:401;
  background:radial-gradient(circle at 50% 48%, transparent 58%, rgba(2,6,12,.5) 100%);
  box-shadow:inset 0 0 70px rgba(0,0,0,.45)}
.map::before{content:"";position:absolute;inset:10px;pointer-events:none;z-index:402;opacity:.55;
  background:
    linear-gradient(#22d3ee,#22d3ee) left top/20px 1px no-repeat,
    linear-gradient(#22d3ee,#22d3ee) left top/1px 20px no-repeat,
    linear-gradient(#22d3ee,#22d3ee) right top/20px 1px no-repeat,
    linear-gradient(#22d3ee,#22d3ee) right top/1px 20px no-repeat,
    linear-gradient(#22d3ee,#22d3ee) left bottom/20px 1px no-repeat,
    linear-gradient(#22d3ee,#22d3ee) left bottom/1px 20px no-repeat,
    linear-gradient(#22d3ee,#22d3ee) right bottom/20px 1px no-repeat,
    linear-gradient(#22d3ee,#22d3ee) right bottom/1px 20px no-repeat}
.map{position:relative;width:100%;height:auto;aspect-ratio:16/10;
  border-radius:14px;overflow:hidden;background:#050b14;
  border:1px solid var(--line);box-shadow:0 10px 34px rgba(0,0,0,.55)}
.map img{display:block;width:100%}
.map-inner{position:absolute;inset:0;transform-origin:0 0;will-change:transform}
.legend{display:flex;gap:18px;font-size:12.5px;color:var(--dim);margin-top:12px;
  align-items:center;justify-content:center;flex-wrap:wrap}
.legend i{width:9px;height:9px;border-radius:50%;display:inline-block;margin-right:6px;
  box-shadow:0 0 8px currentColor;vertical-align:middle}
.legend .hint{color:var(--dim2)}

/* 站点标记 */
.dot{position:absolute;width:11px;height:11px;border-radius:50%;
  transform:translate(-50%,-50%) scale(var(--inv,1));
  border:2px solid #040a12;cursor:pointer;transition:.15s;
  box-shadow:0 0 10px currentColor}
.dot:hover{transform:translate(-50%,-50%) scale(calc(var(--inv,1) * 1.7));z-index:20}
.dot.alarm{animation:pulse 1.9s infinite}
@keyframes pulse{0%{box-shadow:0 0 0 0 rgba(239,68,68,.6)}70%{box-shadow:0 0 0 10px rgba(239,68,68,0)}
  100%{box-shadow:0 0 0 0 rgba(239,68,68,0)}}

/* ---------------- 弹窗 */
.pop{position:fixed;z-index:100;width:250px;background:rgba(8,16,28,.97);
  border:1px solid var(--line2);border-radius:12px;padding:14px 16px;font-size:13px;
  box-shadow:0 18px 48px rgba(0,0,0,.7),0 0 0 1px rgba(34,211,238,.08);
  backdrop-filter:blur(12px)}
.pop::before{content:"";position:absolute;left:0;right:0;top:0;height:1px;border-radius:12px 12px 0 0;
  background:linear-gradient(90deg,transparent,var(--cyan),transparent);opacity:.7}
.pop h4{margin:0 0 4px;font-size:15px;color:#eff8ff;display:flex;justify-content:space-between;
  align-items:center;gap:8px;font-family:var(--mono);letter-spacing:.5px}
.pop .sub{color:var(--dim);font-size:12px;margin-bottom:10px}
.pop .row{display:flex;justify-content:space-between;padding:3px 0;color:#c7d5e8}
.pop .row b{color:#eaf6ff;font-weight:600;font-family:var(--mono)}
.pop .go{display:inline-block;margin-top:10px;color:var(--cyan);font-size:12.5px}
.pop .x{cursor:pointer;color:var(--dim2);font-size:16px;line-height:1}
.pop .x:hover{color:var(--red)}
.pop .chip{display:inline-block;padding:2px 8px;border-radius:6px;font-size:11.5px}

/* ---------------- 传感器 / 站点详情 */
.sensor{display:flex;align-items:center;gap:10px;padding:9px 0;
  border-bottom:1px solid rgba(56,189,248,.08)}
.sensor:last-child{border-bottom:none}
.sensor .n{color:#cfe3f7;font-size:13px;min-width:110px}
.sensor .m{color:var(--dim);font-size:12px;font-family:var(--mono)}
.sensor .p{margin-left:auto;color:var(--dim2);font-size:12px}

/* ---------------- 登录页 */
.login-wrap{display:grid;grid-template-columns:1.15fr .85fr;gap:56px;align-items:center;
  max-width:1280px;margin:0 auto;padding:0 20px;
  min-height:calc(100vh - 150px)}
.login-side{padding:8px 6px}
.ls-badge{display:inline-block;font-family:var(--mono);font-size:11px;letter-spacing:2px;
  color:var(--cyan);border:1px solid rgba(34,211,238,.35);border-radius:20px;
  padding:4px 12px;margin-bottom:20px;background:rgba(34,211,238,.06)}
.login-side h1{margin:0 0 18px;font-size:42px;line-height:1.3;font-weight:600;
  letter-spacing:.5px;background:linear-gradient(100deg,#f2fbff,#7dd3fc 55%,#c4b5fd);
  -webkit-background-clip:text;background-clip:text;color:transparent}
.ls-desc{color:var(--dim);font-size:14.5px;line-height:2;margin:0 0 28px;max-width:480px}
.ls-feats{display:flex;flex-direction:column;gap:13px;max-width:480px}
.feat{display:flex;gap:12px;align-items:flex-start;background:linear-gradient(160deg,
  rgba(12,24,40,.72),rgba(8,16,28,.42));border:1px solid var(--line);border-radius:11px;
  padding:12px 14px;transition:.18s}
.feat:hover{border-color:var(--line2);transform:translateX(3px)}
.feat .fi{width:32px;height:32px;flex:none;border-radius:9px;display:flex;align-items:center;
  justify-content:center;background:rgba(34,211,238,.08);border:1px solid rgba(56,189,248,.2)}
.feat b{display:block;font-size:14.5px;color:#e8f2ff;margin-bottom:2px;letter-spacing:.3px}
.feat span{color:var(--dim2);font-size:12.8px;line-height:1.65}
.ls-chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:20px}
.ls-chips span{font-family:var(--mono);font-size:11px;color:var(--dim);
  border:1px solid var(--line);border-radius:6px;padding:3px 9px;background:rgba(56,189,248,.05)}
.ls-wave{width:100%;max-width:460px;height:60px;margin-top:18px;opacity:.9;
  animation:waveFloat 7s ease-in-out infinite alternate}
@keyframes waveFloat{from{transform:translateX(-6px)}to{transform:translateX(6px)}}

.login-card{position:relative;background:rgba(9,18,32,.93);border:1px solid var(--line2);
  border-radius:18px;padding:46px 44px;box-shadow:0 30px 80px rgba(0,0,0,.7),
  0 0 80px rgba(34,211,238,.08);width:100%;max-width:520px;justify-self:center}
.login-card::before{content:"";position:absolute;left:0;right:0;top:0;height:2px;
  border-radius:16px 16px 0 0;
  background:linear-gradient(90deg,transparent,var(--cyan),var(--violet),transparent)}
.lc-head{display:flex;align-items:center;gap:14px;margin-bottom:24px}
.lc-logo{width:52px;height:52px;border-radius:12px;display:flex;align-items:center;
  justify-content:center;background:rgba(34,211,238,.1);
  border:1px solid rgba(34,211,238,.3);box-shadow:0 0 22px rgba(34,211,238,.18)}
.lc-head h2{margin:0;font-size:23px;letter-spacing:.6px;color:#eaf6ff}
.lc-head .sub{color:var(--dim2);font-size:13px;margin-top:4px}
.login-card label{display:block;color:var(--dim);font-size:13.5px;margin:20px 0 8px}
.field{display:flex;align-items:center;gap:10px;background:rgba(4,10,20,.9);
  border:1px solid var(--line);border-radius:11px;padding:0 14px;transition:.18s}
.field:focus-within{border-color:var(--cyan);box-shadow:0 0 0 3px rgba(34,211,238,.12)}
.field svg{flex:none}
.field input{flex:1;background:transparent;border:none;outline:none;color:var(--txt);
  font-size:15px;padding:14px 0}
.lc-foot{display:flex;justify-content:space-between;align-items:center;gap:10px;
  margin-top:24px;padding-top:16px;border-top:1px solid rgba(56,189,248,.12);
  color:var(--dim2);font-size:12.5px;flex-wrap:wrap}
.lc-foot b{color:var(--cyan);font-family:var(--mono)}
.lc-sec{display:inline-flex;align-items:center;gap:4px;color:#7ee0a6}
@media(max-width:980px){
  .login-wrap{grid-template-columns:1fr;gap:26px;min-height:0;padding-top:4vh}
  .login-card{max-width:none;padding:32px 26px}
  .login-side h1{font-size:30px}
  .ls-desc{font-size:13px}
  .ls-feats{max-width:none}
}
.login{max-width:380px;margin:11vh auto;background:rgba(9,18,32,.9);
  border:1px solid var(--line2);border-radius:16px;padding:34px 30px;position:relative;
  box-shadow:0 24px 70px rgba(0,0,0,.7),0 0 60px rgba(34,211,238,.08)}
.login::before{content:"";position:absolute;left:0;right:0;top:0;height:2px;border-radius:16px 16px 0 0;
  background:linear-gradient(90deg,transparent,var(--cyan),var(--violet),transparent)}
.login h2{margin:0 0 6px;font-size:19px;letter-spacing:.5px;
  background:linear-gradient(92deg,#eaf6ff,#7dd3fc);-webkit-background-clip:text;
  background-clip:text;color:transparent}
.login .sub{color:var(--dim);font-size:12.5px;margin-bottom:20px}
.login-card form button[type=submit]{width:100%;padding:14px;font-size:15px;
  margin-top:12px;letter-spacing:3px;font-weight:600}
.login input{width:100%;margin-bottom:12px;padding:11px 13px;font-size:14px}
.login button{width:100%;padding:11px;font-size:14px;margin-top:4px}
.login .hint{margin-top:14px;text-align:center}

/* ---------------- Leaflet 主题 */
.leaflet-container{background:#04080f;font-family:inherit}
.leaflet-control-attribution{background:rgba(6,12,22,.78)!important;color:var(--dim2)!important;
  font-size:10.5px!important;border-radius:6px 0 0 0}
.leaflet-control-attribution a{color:var(--blue)!important}
.leaflet-bar a{background:rgba(8,16,28,.94)!important;color:#bfe4ff!important;
  border-color:var(--line)!important}
.leaflet-bar a:hover{background:rgba(34,211,238,.18)!important;color:#fff!important;border-color:var(--line2)!important}
.leaflet-control-layers{background:rgba(8,16,28,.95)!important;color:#c7d5e8!important;
  border:1px solid var(--line2)!important;border-radius:10px!important;font-size:12.5px!important;
  box-shadow:0 10px 30px rgba(0,0,0,.6)!important}
.leaflet-control-layers label{margin:3px 0}
.leaflet-popup-content-wrapper{background:rgba(8,16,28,.98);color:#c7d5e8;border:1px solid var(--line2);
  border-radius:11px;box-shadow:0 14px 40px rgba(0,0,0,.7)}
.leaflet-popup-tip{background:rgba(8,16,28,.98);border:1px solid var(--line2)}
.leaflet-tooltip{background:rgba(8,16,28,.97);color:#cfe3f7;border:1px solid var(--line2);
  font-size:12px;box-shadow:0 8px 22px rgba(0,0,0,.6);border-radius:8px}
.leaflet-tooltip-top:before{border-top-color:var(--line2)}
.lf-toggle{background:rgba(8,16,28,.95);border:1px solid var(--line2);border-radius:9px;
  padding:6px 10px;color:#c7d5e8;font-size:12px}
.lf-toggle input{accent-color:var(--cyan);vertical-align:middle}
.lpop h4{margin:0 0 3px;font-size:14.5px;color:#eaf6ff;font-family:var(--mono)}
.lpop .lsub{color:var(--dim);font-size:12px;margin-bottom:8px}
.lpop .lrow{display:flex;justify-content:space-between;padding:2px 0;font-size:12.5px}
.lpop .lrow b{font-family:var(--mono);color:#eaf6ff}
.lpop a{color:var(--cyan);font-size:12.5px;display:inline-block;margin-top:8px}
.map-ctrl{position:absolute;right:10px;top:10px;display:flex;flex-direction:column;
  gap:6px;z-index:40;align-items:flex-end}
.map-ctrl button{width:32px;height:32px;border-radius:9px;border:1px solid var(--line2);
  background:rgba(8,16,28,.9);color:#bfe4ff;font-size:17px;line-height:1;cursor:pointer;
  display:flex;align-items:center;justify-content:center;transition:.15s;backdrop-filter:blur(6px)}
.map-ctrl button:hover{background:rgba(34,211,238,.2);color:#fff}
.zoom-val{font-size:11px;color:var(--dim);background:rgba(8,16,28,.9);
  padding:2px 6px;border-radius:5px;font-family:var(--mono)}

/* ---------------- 滚动条 */
::-webkit-scrollbar{width:9px;height:9px}
::-webkit-scrollbar-track{background:rgba(4,10,20,.6)}
::-webkit-scrollbar-thumb{background:rgba(56,189,248,.22);border-radius:5px}
::-webkit-scrollbar-thumb:hover{background:rgba(56,189,248,.4)}

@media(max-width:900px){
  .wrap{padding:16px 14px 36px}
  .top{padding:11px 14px}
  .top h1{font-size:17px}
  .nav a{padding:6px 10px;font-size:12.5px}
  .grid2{grid-template-columns:1fr}
  .card .v{font-size:23px}
  th,td{padding:7px 6px;font-size:12px}
}
"""



EXT_LABEL = {"rain": "雨量计", "runoff": "径流站"}
EXT_COLS = {
    "rain": [("rain", "本轮雨量", "mm"), ("rain_day", "日累计", "mm"),
             ("rain_int", "雨强", "mm/h"), ("raining", "降雨", "")],
    "runoff": [("stage", "水位", "m"), ("velocity", "流速", "m/s"),
               ("area", "断面", "m²"), ("flow", "流量", "m³/s")],
}


def view_mqtt(user):
    """外部 MQTT 平台接入展示"""
    hub = getattr(MQ, "HUB", None)
    stats = hub.stats() if hub else []
    summ = db.ext_summary()
    rows = db.ext_stations()

    conn = "".join(
        f'<div class="card"><div class="k">{EXT_LABEL.get(c["kind"], c["kind"])}通道</div>'
        f'<div class="v" style="font-size:19px;color:{"#22c55e" if c["connected"] else "#ef4444"}">'
        f'{"已连接" if c["connected"] else "未连接"}</div>'
        f'<div class="s">{c["topic"]}　已收 {c["count"]} 条</div></div>'
        for c in stats)

    total = sum(v["stations"] for v in summ.values())
    last = max((v["last"] or "" for v in summ.values()), default="—")
    head = (f'<div class="cards">{conn}'
            f'<div class="card"><div class="k">接入站点</div>'
            f'<div class="v">{total}</div><div class="s">雨量计 + 径流站</div></div>'
            f'<div class="card"><div class="k">最后接收</div>'
            f'<div class="v" style="font-size:15px">{last or "—"}</div>'
            f'<div class="s">外部平台推送</div></div></div>')

    body = ""
    for kind in ("rain", "runoff"):
        sub = [r for r in rows if r["kind"] == kind]
        cols = EXT_COLS[kind]
        th = "".join(f"<th>{n}</th>" for _, n, _ in cols)
        trs = ""
        for r in sub:
            tds = ""
            for el, _, unit in cols:
                v = r["vals"].get(el)
                if v is None:
                    tds += "<td>—</td>"
                elif el == "raining":
                    tds += f'<td>{"是" if v >= 0.5 else "否"}</td>'
                elif unit == "mm" and el == "rain_day":
                    tds += f"<td>{v:.2f}</td>"
                else:
                    tds += f"<td>{v:.3f}</td>"
            trs += (f'<tr><td class="mono">{r["id"]}</td><td>{r["ts"] or "—"}</td>'
                    f'{tds}<td>{r["count"]}</td></tr>')
        if not sub:
            trs = f'<tr><td colspan="{len(cols)+3}" style="color:#7f93ad">暂无数据，等待平台推送…</td></tr>'
        body += (f'<div class="panel"><h2>{EXT_LABEL[kind]}（{len(sub)} 站）'
                 f'<span style="font-weight:400;color:#7f93ad;font-size:12.5px">'
                 f'　外部 MQTT 平台 · 只读订阅</span></h2>'
                 f'<table><thead><tr><th>站号</th><th>时间</th>{th}<th>累计条数</th></tr></thead>'
                 f'<tbody>{trs}</tbody></table></div>')

    note = ('<div class="panel"><h2>接入说明</h2><p style="color:#9fb2cc;line-height:1.9">'
            '本页数据来自外部 MQTT 平台（MQTT 3.1.1，QoS 1），系统以只读账号订阅 '
            '<code>Rain/#</code> 与 <code>Runoff/#</code> 两个主题，'
            '收到报文后解析入库并在本页展示。该链路与站内自建采集器相互独立，'
            '用于验证 MQTT 接入能力。</p></div>')
    return page("MQTT 接入", head + body + note, user, "/mqtt")


def _xlsx(sheet_name, header, rows):
    """用标准库生成最小可用的 xlsx（单表、文本/数值自适应）"""
    import zipfile

    def cell(ref, v):
        if isinstance(v, (int, float)):
            return f'<c r="{ref}"><v>{v}</v></c>'
        t = str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return f'<c r="{ref}" t="inlineStr"><is><t>{t}</t></is></c>'

    def col(i):
        s_ = ""
        i += 1
        while i:
            i, r = divmod(i - 1, 26)
            s_ = chr(65 + r) + s_
        return s_

    body = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
            "<sheetData>"]
    body.append("<row r=\"1\">" + "".join(
        cell(f"{col(i)}1", h) for i, h in enumerate(header)) + "</row>")
    for ri, row in enumerate(rows, start=2):
        body.append(f'<row r="{ri}">' + "".join(
            cell(f"{col(i)}{ri}", v) for i, v in enumerate(row)) + "</row>")
    body += ["</sheetData>", "</worksheet>"]
    sheet = "".join(body)

    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
          "</Types>")
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>")
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
          f'<sheets><sheet name="{sheet_name}" sheetId="1" r:id="rId1"/></sheets></workbook>')
    wbr = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
           '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
           "</Relationships>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wbr)
        z.writestr("xl/worksheets/sheet1.xml", sheet)
    return buf.getvalue()


FX_HTML = r"""
<script>
(function(){
  /* 鼠标跟随光晕 */
  var cg = document.getElementById('cg');
  if (cg) {
    window.addEventListener('mousemove', function(e){
      cg.style.transform = 'translate(' + e.clientX + 'px,' + e.clientY + 'px)';
    }, {passive: true});
  }

  /* 数字滚动 */
  function firstText(el){
    var w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null);
    var n;
    while ((n = w.nextNode())) if (/\d/.test(n.nodeValue)) return n;
    return null;
  }
  function run(el){
    var node = firstText(el);
    if (!node) return;
    var txt = node.nodeValue;
    var m = txt.match(/-?\d+(\.\d+)?/);
    if (!m) return;
    var target = parseFloat(m[0]);
    var dec = (m[0].split('.')[1] || '').length;
    var pre = txt.slice(0, m.index), suf = txt.slice(m.index + m[0].length);
    var t0 = null, dur = 850;
    function step(ts){
      if (!t0) t0 = ts;
      var p = Math.min(1, (ts - t0) / dur);
      var e = 1 - Math.pow(1 - p, 3);
      node.nodeValue = pre + (target * e).toFixed(dec) + suf;
      if (p < 1) requestAnimationFrame(step);
      else node.nodeValue = pre + target.toFixed(dec) + suf;
    }
    requestAnimationFrame(step);
  }
  document.querySelectorAll('.card .v, .st-v').forEach(run);
})();
</script>
"""

MAP_HTML = r"""
<script src="/static/leaflet.js"></script>
<script>
(function(){
  var el = document.getElementById('lfmap');
  if (!el || !window.L) return;
  var E = window.__EXT || {}, ST = window.__ST || [];
  var b = [[E.lat_min, E.lon_min], [E.lat_max, E.lon_max]];

  /* 最小缩放级：让左下角比例尺在整个缩到最小时正好显示 10 km。
     Leaflet 比例尺默认宽 100 px，所以目标分辨率 = 10000 m / 100 px = 100 m/px。 */
  var BAR_PX = 100, BAR_M = 10000;
  var _lat = (E.lat_min + E.lat_max) / 2;
  var _r0 = 156543.03392 * Math.cos(_lat * Math.PI / 180);   // 该纬度 zoom0 分辨率
  var MIN_Z = Math.max(2, Math.round(Math.log(_r0 / (BAR_M / BAR_PX)) / Math.LN2));

  var map = L.map(el, {
    center: [(E.lat_min + E.lat_max) / 2, (E.lon_min + E.lon_max) / 2],
    zoom: MIN_Z, minZoom: MIN_Z, maxZoom: 17,
    zoomControl: true, scrollWheelZoom: true, worldCopyJump: true
  });

  // 全球卫星影像（Esri World Imagery，无需密钥）
  var sat = L.tileLayer(
    'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    {maxZoom: 17, maxNativeZoom: 17,
     attribution: '影像 © Esri, Maxar, Earthstar Geographics'}).addTo(map);

  var labels = L.tileLayer(
    'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
    {maxZoom: 17, opacity: 0.85});

  L.control.scale({position: 'bottomleft', imperial: false}).addTo(map);

  // ---- 流域、子流域、水系（GeoJSON 叠加在卫星图上）
  var basinLG  = L.layerGroup().addTo(map);
  var subLG    = L.layerGroup();
  var rivLG    = L.layerGroup().addTo(map);
  var stLG     = L.layerGroup().addTo(map);

  function styleBasin(){ return {color:'#ff4d4f', weight:2.4, fill:false}; }
  function styleSub(){ return {color:'#9fb3c8', weight:1, fill:false, dashArray:'4 4', opacity:.85}; }
  function styleRiv(f){
    var o = f.properties.strahler || 3;
    return {color:'#3ba7f0', weight: Math.min(1.0 + o*0.32, 3.2), opacity:.95, lineCap:'round'};
  }

  fetch('/static/basin.geojson').then(r=>r.json())
    .then(d => L.geoJSON(d, {style: styleBasin}).addTo(basinLG)).catch(()=>{});

  fetch('/static/subbasins.geojson').then(r=>r.json())
    .then(d => L.geoJSON(d, {
      style: styleSub,
      onEachFeature: function(f, lyr){
        if (f.properties && f.properties.sub_id !== undefined)
          lyr.bindTooltip('子流域 S' + f.properties.sub_id, {sticky:true});
      }
    }).addTo(subLG)).catch(()=>{});

  fetch('/static/streams.geojson').then(r=>r.json())
    .then(d => L.geoJSON(d, {style: styleRiv}).addTo(rivLG)).catch(()=>{});

  // ---- 测站
  ST.forEach(function(s){
    var m = L.circleMarker([s.lat, s.lon], {
      radius: 6, color: s.col, weight: 2, fillColor: s.col, fillOpacity: .95,
      className: 'st-dot' + (s.s === '告警' ? ' st-alarm' : '')
    });
    m.bindTooltip('<b>'+s.c+'</b> '+s.n+'<br>'+s.s, {direction:'top', offset:[0,-6]});
    m.on('click', function(){
      fetch('/api/station?code=' + encodeURIComponent(s.c))
        .then(r=>r.json())
        .then(function(d){
          var rows = d.values.map(v =>
            '<div class="lrow"><span>'+v.label+'</span><b>'+v.value+' '+v.unit+'</b></div>'
          ).join('') || '<div class="lrow">暂无观测</div>';
          m.bindPopup(
            '<div class="lpop"><h4>'+d.code+'</h4>'+
            '<div class="lsub">'+d.name+'</div>'+rows+
            '<div class="lsub" style="margin-top:6px">海拔 '+d.elev+' m　控制 '+d.ctrl+' km²</div>'+
            '<a href="/station?code='+encodeURIComponent(d.code)+'">查看完整详情 →</a></div>',
            {maxWidth:260}).openPopup();
        })
        .catch(function(){ location.href = '/station?code=' + encodeURIComponent(s.c); });
    });
    m.addTo(stLG);
  });

  // ---- 图层开关
  L.control.layers(
    {"卫星影像": sat},
    {"流域边界": basinLG, "子流域": subLG, "水系": rivLG, "测站": stLG, "地名注记": labels},
    {position:'topright', collapsed:true}
  ).addTo(map);

  map.fitBounds(b, {padding: [12, 12]});
  if (map.getZoom() < MIN_Z) map.setZoom(MIN_Z);
})();
</script>
"""

POPUP_HTML = r"""
<div id="pop" class="pop" hidden></div>
<script>
(function(){
  var pop = document.getElementById('pop');
  function fmt(v){ return (Math.round(v*1000)/1000); }
  document.addEventListener('click', function(ev){
    var x = ev.target.closest('.pop .x');
    if (x) { pop.hidden = true; return; }
    var a = ev.target.closest('.dot');
    if (!a) { if (!ev.target.closest('.pop')) pop.hidden = true; return; }
    if (window.__mapMoved) return;
    var code = new URL(a.href, location.origin).searchParams.get('code');
    ev.preventDefault();
    fetch('/api/station?code=' + encodeURIComponent(code))
      .then(function(r){ if(!r.ok) throw new Error(); return r.json(); })
      .then(function(d){
        var rows = d.values.map(function(v){
          return '<div class="row"><span>' + v.label + '</span><b>' + fmt(v.value) +
                 ' <span style="color:#7f93ad;font-weight:400">' + v.unit + '</span></b></div>';
        }).join('') || '<div class="row" style="color:#7f93ad">暂无观测</div>';
        pop.innerHTML =
          '<h4>' + d.code + '<span class="x">×</span></h4>' +
          '<div class="sub">' + d.name + '　' +
            '<span class="chip" style="background:' + d.color + '22;color:' + d.color + '">' +
            d.status + '</span></div>' + rows +
          '<div class="row" style="margin-top:8px;color:#7f93ad;font-size:12px">' +
            '<span>海拔 ' + d.elev + ' m</span><span>控制 ' + d.ctrl + ' km²</span></div>' +
          '<a class="go" href="/station?code=' + encodeURIComponent(d.code) + '">查看完整详情 →</a>';
        pop.hidden = false;
        var w = 250, m = 12;
        var left = Math.min(ev.clientX + 14, window.innerWidth - w - m);
        var top = Math.min(ev.clientY + 14, window.innerHeight - 240);
        pop.style.left = Math.max(m, left) + 'px';
        pop.style.top = Math.max(m, top) + 'px';
      })
      .catch(function(){ location.href = a.href; });
  });
  document.addEventListener('keydown', function(e){ if (e.key === 'Escape') pop.hidden = true; });
})();
</script>
</body></html>"""



ROLE_CN = {"admin": "管理员", "operator": "值班员", "viewer": "查看员"}


def view_users(user, q):
    """用户管理：账号、密码、角色、启停"""
    me = db.user(user) or {}
    is_admin = me.get("role") == "admin"
    msg = (q.get("msg") or [""])[0]

    rows = ""
    for u in db.users():
        act = "启用" if u["active"] else "停用"
        acol = "#22c55e" if u["active"] else "#ef4444"
        role = ROLE_CN.get(u["role"], u["role"])
        self_tag = ' <span class="tag" style="background:#38bdf822;color:#38bdf8">当前</span>' \
            if u["username"] == user else ""
        ops = ""
        if is_admin:
            ops = (f'<form method="post" action="/users/pwd" class="inline" style="gap:6px">'
                   f'<input type="hidden" name="u" value="{u["username"]}">'
                   f'<input type="text" name="p" placeholder="新密码" style="width:110px;padding:5px 8px;font-size:12px">'
                   f'<button class="ghost" style="padding:5px 9px;font-size:12px">改密</button></form>')
            if u["username"] != user:
                ops += (f'<form method="post" action="/users/active" class="inline" style="gap:6px">'
                        f'<input type="hidden" name="u" value="{u["username"]}">'
                        f'<input type="hidden" name="v" value="{0 if u["active"] else 1}">'
                        f'<button class="ghost" style="padding:5px 9px;font-size:12px">'
                        f'{"停用" if u["active"] else "启用"}</button></form>')
                ops += (f'<form method="post" action="/users/del" class="inline">'
                        f'<input type="hidden" name="u" value="{u["username"]}">'
                        f'<button class="danger" style="padding:5px 9px;font-size:12px">删除</button></form>')
        rows += (f'<tr><td class="mono">{u["username"]}{self_tag}</td>'
                 f'<td>{u["display"] or "—"}</td><td>{role}</td>'
                 f'<td><span class="tag" style="background:{acol}22;color:{acol}">{act}</span></td>'
                 f'<td class="mono">{u["last_login"] or "—"}</td>'
                 f'<td style="text-align:left">{ops}</td></tr>')

    add = ""
    if is_admin:
        opts = "".join(f'<option value="{k}">{v}</option>' for k, v in ROLE_CN.items())
        add = f"""<div class="panel"><h3>新增用户 <span class="r">仅管理员可操作</span></h3>
        <form method="post" action="/users/add" class="inline" style="gap:10px;flex-wrap:wrap">
          <input type="text" name="u" placeholder="登录名" required style="width:150px">
          <input type="text" name="d" placeholder="姓名 / 岗位" style="width:170px">
          <input type="text" name="p" placeholder="初始密码" required style="width:150px">
          <select name="r" style="width:130px">{opts}</select>
          <button type="submit">添加</button>
        </form></div>"""

    chg = f"""<div class="panel"><h3>修改我的密码 <span class="r">当前账号：{user}</span></h3>
    <form method="post" action="/users/mypwd" class="inline" style="gap:10px;flex-wrap:wrap">
      <input type="password" name="old" placeholder="原密码" required style="width:170px">
      <input type="password" name="new" placeholder="新密码（不少于 6 位）" required style="width:220px">
      <button type="submit">修改</button>
    </form></div>"""

    tip = (f'<div class="err" style="border-color:rgba(34,197,94,.4);'
           f'background:rgba(34,197,94,.1);color:#7ee0a6">{msg}</div>') if msg else ""

    if not is_admin:
        body = f"""<div class="head"><div class="head-main"><h2>用户管理</h2>
          <div class="sub">当前角色为{ROLE_CN.get(me.get("role"), "查看员")}，仅可修改本人密码</div>
        </div></div>{tip}{chg}"""
        return page("用户管理", body, user, "/users")

    body = f"""<div class="head"><div class="head-main"><h2>用户管理</h2>
      <div class="sub">账号、密码与权限；角色分为管理员、值班员、查看员</div></div></div>
    {tip}
    <div class="panel"><h3>账号列表 <span class="r">共 {len(db.users())} 个账号</span></h3>
      <table><tr><th>登录名</th><th>姓名/岗位</th><th>角色</th><th>状态</th>
      <th>最后登录</th><th>操作</th></tr>{rows}</table></div>
    {add}{chg}"""
    return page("用户管理", body, user, "/users")



def view_query(user, q):
    """查询系统：站点检索 + 观测数据组合查询"""
    g = lambda k, d="": (q.get(k) or [d])[0].strip()
    kw, qtype, qstat, qel = g("kw"), g("type"), g("stat"), g("el")
    code, el = g("code"), g("element")
    t1 = g("t1") or (datetime.now() - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M")
    t2 = g("t2") or datetime.now().strftime("%Y-%m-%d %H:%M")

    sts = db.stations()
    act = active_alarm_codes()
    for x in sts:
        x["_st"] = station_status(x, act)

    hits = []
    for x in sts:
        if kw and kw.lower() not in (x["code"] + x["name"] + x["type"]).lower():
            continue
        if qtype and x["type"] != qtype:
            continue
        if qstat and STATUS_TEXT[x["_st"]] != qstat:
            continue
        if qel and not any(r["element"] == qel for r in db.sensors(x["code"]) or []):
            continue
        hits.append(x)

    tset = sorted({x["type"] for x in sts})
    eset = sorted(db.ELEMENTS.items(), key=lambda kv: kv[1]["label"])

    def opts(items, cur, blank):
        out = f'<option value="">{blank}</option>'
        for v, t in items:
            sel = " selected" if v == cur else ""
            out += f'<option value="{v}"{sel}>{t}</option>'
        return out

    th = ("<tr><th>站码</th><th>站名</th><th>类型</th><th>海拔/m</th>"
          "<th>控制面积/km²</th><th>状态</th><th></th></tr>")
    trs = ""
    for x in hits:
        c = STATUS_COLOR[x["_st"]]
        trs += (f'<tr><td class="mono">{x["code"]}</td><td style="text-align:left">{x["name"]}</td>'
                f'<td>{x["type"]}</td><td>{x["elev"]:.0f}</td>'
                f'<td>{(f"{x[chr(99)+chr(116)+chr(114)+chr(108)+chr(95)+chr(107)+chr(109)+chr(50)]:.1f}"
                     if x.get("ctrl_km2") else "—")}</td>'
                f'<td><span class="tag" style="background:{c}22;color:{c}">'
                f'{STATUS_TEXT[x["_st"]]}</span></td>'
                f'<td><a class="ax" href="/station?code={x["code"]}">›</a></td></tr>')
    if not trs:
        trs = '<tr><td colspan="7" class="empty">没有匹配的测站</td></tr>'

    # 观测数据查询
    detail = ""
    if code and el:
        rows, st = db.query_obs(code, el, t1, t2, 200)
        unit = db.ELEMENTS.get(el, {}).get("unit", "")
        label = db.ELEMENTS.get(el, {}).get("label", el)
        if st["n"]:
            detail = f"""<div class="cards" style="margin:14px 0 12px">
              <div class="card"><div class="k">记录数</div><div class="v">{st["n"]}</div></div>
              <div class="card"><div class="k">最小值</div><div class="v">{st["min"]:.3f}
                <span class="u">{unit}</span></div></div>
              <div class="card"><div class="k">最大值</div><div class="v">{st["max"]:.3f}
                <span class="u">{unit}</span></div></div>
              <div class="card"><div class="k">平均值</div><div class="v">{st["avg"]:.3f}
                <span class="u">{unit}</span></div></div></div>
            <div class="tblwrap"><table>
              <tr><th>时间</th><th>{label}</th><th>单位</th><th>质量</th><th>来源</th></tr>
              {''.join(f'<tr><td class="mono">{r["ts"]}</td><td class="mono">{r["value"]:.3f}</td>'
                       f'<td>{unit}</td><td>{r["quality"]}</td><td>{r["source"]}</td></tr>'
                       for r in rows)}
            </table></div>
            <div class="hint" style="margin-top:8px">最多显示 200 条；完整数据可
              <a href="/export?stations={code}&elements={el}&fmt=csv">导出 CSV</a> /
              <a href="/export?stations={code}&elements={el}&fmt=xlsx">导出 Excel</a></div>"""
        else:
            detail = '<div class="empty">该时段没有数据</div>'

    body = f"""<div class="head"><div class="head-main"><h2>查询系统</h2>
      <div class="sub">站点检索与观测数据组合查询</div></div></div>

    <div class="panel"><h3>站点检索 <span class="r">命中 {len(hits)} / {len(sts)} 个测站</span></h3>
      <form method="get" action="/query" class="qform">
        <input type="text" name="kw" value="{kw}" placeholder="站码或站名关键词">
        <select name="type">{opts([(t, t) for t in tset], qtype, "全部类型")}</select>
        <select name="stat">{opts([(k, k) for k in ("正常", "离线", "告警")], qstat, "全部状态")}</select>
        <select name="el">{opts([(k, v["label"]) for k, v in eset], qel, "全部要素")}</select>
        <button type="submit">检索</button>
        <a class="ghost-link" href="/query">重置</a>
      </form>
      <div class="tblwrap" style="margin-top:12px"><table>{th}{trs}</table></div>
    </div>

    <div class="panel"><h3>观测数据查询 <span class="r">按站点、要素与时段统计</span></h3>
      <form method="get" action="/query" class="qform">
        <select name="code">{opts([(x["code"], x["code"] + " " + x["name"]) for x in sts], code, "选择测站")}</select>
        <select name="element">{opts([(k, v["label"]) for k, v in eset], el, "选择要素")}</select>
        <input type="text" name="t1" value="{t1}" placeholder="起始 2026-12-10 00:00">
        <input type="text" name="t2" value="{t2}" placeholder="结束 2026-12-10 23:59">
        <button type="submit">查询</button>
      </form>
      {detail or '<div class="empty">请选择测站、要素与时间范围后查询</div>'}
    </div>"""
    return page("查询系统", body, user, "/query")



def view_forecast(user, q):
    """洪水预报：AR2 + 降雨修正，输出未来 6 小时水位过程"""
    g = lambda k, d="": (q.get(k) or [d])[0].strip()
    sts = [x for x in db.stations() if x["type"] in ("支流流量站", "干流控制站", "水位站")]
    code = g("code") or (sts[0]["code"] if sts else "")
    horizon = int(g("h") or "6")
    steps = max(12, min(144, horizon * 12))

    st = db.station(code) if code else None
    if not st:
        return page("洪水预报", '<div class="panel">测站不存在</div>', user, "/forecast")

    hist = [(r["ts"], r["value"]) for r in (db.series(code, "stage", 24) or [])]
    rain = [(r["ts"], r["value"]) for r in (db.series(code, "rain", 24) or [])]
    rmap = dict(rain)
    hist = [(t, v) for t, v in hist if v is not None]

    model = FC.fit(hist, [(t, rmap.get(t, 0.0)) for t, _ in hist]) if len(hist) > 30 else None
    fc = FC.predict(model, hist[-3:], [rmap.get(t, 0.0) for t, _ in hist[-3:]],
                    steps=steps) if model else None
    summ = FC.summary(hist, fc) if fc else {}

    if not model:
        return page("洪水预报", f"""<div class="head"><div class="head-main">
          <h2>洪水预报</h2><div class="sub">{st['name']}</div></div></div>
          <div class="panel"><div class="empty">该站水位数据不足（需 30 条以上），暂无法建立预报模型</div></div>""",
          user, "/forecast")

    # 按预测峰值对的四级阈值做预警预判
    lv, lc = "未达预警", "#22c55e"
    if summ:
        th = (db.thresholds() or {}).get("stage")
        peak = summ.get("peak", 0)
        if th:
            for name, key, color in (("红色", "red", "#ef4444"), ("橙色", "orange", "#f97316"),
                                     ("黄色", "yellow", "#eab308"), ("蓝色", "blue", "#3b82f6")):
                if peak >= (th.get(key) or 1e9):
                    lv, lc = name + "预警", color
                    break

    opts = "".join(
        f'<option value="{x["code"]}"{" selected" if x["code"] == code else ""}>'
        f'{x["code"]}　{x["name"]}</option>' for x in sts)
    hopts = "".join(f'<option value="{h}"{" selected" if h == horizon else ""}>{h} 小时</option>'
                    for h in (1, 3, 6, 12))

    c, a1, a2, b = model["params"]
    cards = f"""<div class="cards">
      <div class="card"><div class="k">当前水位</div><div class="v">{summ.get('h0', 0):.2f}
        <span class="u">m</span></div></div>
      <div class="card"><div class="k">{horizon} 小时预测</div>
        <div class="v">{summ.get('end', 0):.2f}<span class="u">m</span></div>
        <div class="s" style="color:#a78bfa">{summ.get('trend', '—')}</div></div>
      <div class="card"><div class="k">预测峰值</div>
        <div class="v">{summ.get('peak', 0):.2f}<span class="u">m</span></div>
        <div class="s">{summ.get('peak_ts', '')}</div></div>
      <div class="card"><div class="k">预警预判</div>
        <div class="v" style="font-size:19px;color:{lc}">{lv}</div>
        <div class="s">按预测峰值判定</div></div>
    </div>"""

    picks = []
    for hh in (1, 3, 6, 12):
        idx = min(len(fc) - 1, hh * 12 - 1)
        t, v, lo_, hi_ = fc[idx]
        picks.append(f"<tr><td>{hh} 小时</td><td class='mono'>{t}</td>"
                     f"<td class='mono'>{v:.3f} m</td>"
                     f"<td class='mono'>{lo_:.2f} ~ {hi_:.2f} m</td></tr>")

    info = (f"模型参数　c={c:.4f}　a₁={a1:.4f}　a₂={a2:.4f}　b={b:.5f}"
            f"　｜　拟合 R²={model['r2']:.4f}　RMSE={model['rmse']:.4f} m"
            f"　｜　样本 {model['n']} 条")

    body = f"""<div class="head"><div class="head-main"><h2>洪水预报</h2>
      <div class="sub">{st['name']}　{st['type']}　自回归 + 降雨修正模型　未来 {horizon} 小时</div></div></div>

    <div class="panel"><h3>预报设置</h3>
      <form method="get" action="/forecast" class="qform">
        <select name="code">{opts}</select>
        <select name="h">{hopts}</select>
        <button type="submit">重新预报</button>
      </form>
    </div>

    {cards}

    <div class="panel"><h3>水位过程与预测 <span class="r">实测 24 小时 + 预测 {horizon} 小时</span></h3>
      {charts.svg_forecast(hist[-72:], fc, unit='m', label='水位')}
      <div class="hint" style="margin-top:8px">实线为实测，紫色虚线为预报，阴影为 95% 置信区间</div>
    </div>

    <div class="panel"><h3>分时段预测值</h3>
      <table><tr><th>预报时效</th><th>时刻</th><th>预测水位</th><th>95% 置信区间</th></tr>
      {''.join(picks)}</table>
      <div class="hint" style="margin-top:10px">{info}</div>
    </div>

    <div class="panel"><h3>模型说明</h3>
      <p class="mtext">采用一阶自回归扩展模型（AR(2) + 降雨项）：
      <b>H(t) = c + a₁·H(t−1) + a₂·H(t−2) + b·R(t−1)</b>，其中 H 为水位、R 为面雨量。
      参数由最近 24 小时序列最小二乘拟合，向前递推得到未来水位过程；
      置信区间按残差标准差随时间放大（σ√(n/24)）。</p>
      <p class="mtext">未观测降雨按“当前雨强持续 1 小时后转无雨”假定，因此长期预报仅供参考；
      若接入天气预报接口，可把预报雨量代入 R 项进一步提高精度。</p>
    </div>"""
    return page("洪水预报", body, user, "/forecast")


def page(title, body, user="", active=""):
    nav = ""
    if user:
        items = [("/", "驾驶舱"), ("/analysis", "数据分析"),
                 ("/alarms", "预警"), ("/forecast", "洪水预报"),
                 ("/collector", "实时监控"),
                 ("/mqtt", "MQTT 接入"), ("/query", "查询系统"),
                 ("/users", "用户管理")]
        nav = '<div class="nav">' + "".join(
            f'<a href="{u}" class="{"on" if u == active else ""}">{t}</a>' for u, t in items)
        nav += f'<a href="/logout">退出（{user}）</a></div>'
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · {SITE}</title><link rel="stylesheet" href="/static/leaflet.css"><style>{CSS}</style></head><body>
<div class="aurora"></div>
<div class="cursor-glow" id="cg"></div>
<div class="top"><h1>{SITE}</h1>{nav}</div>
<div class="wrap">{body}</div>{FX_HTML}{MAP_HTML}{POPUP_HTML}</body></html>"""


# ---------------------------------------------------------------- 一张图
def view_dashboard(user):
    sts = db.stations()
    act = active_alarm_codes()
    rec = {r["station_code"]: r for r in db.latest()}
    ext = json.load(open(os.path.join(STATIC, "map_extent.json"), encoding="utf-8"))
    rt = RT.status()

    n = len(sts)
    online = sum(1 for s in sts if station_status(s, act) != "offline")
    rate = online / n * 100 if n else 0
    stage_vals = [r["value"] for r in db.latest(element="stage") or []]
    max_stage = max(stage_vals) if stage_vals else 0

    today = datetime.now().strftime("%Y-%m-%d")
    con = db.connect()
    rows_ = con.execute("SELECT station_code, SUM(value) v FROM obs WHERE element='rain' "
                        "AND ts>=? GROUP BY station_code", (today + " 00:00",)).fetchall()
    rain_today = (sum(r["v"] for r in rows_) / len(rows_)) if rows_ else 0
    con.close()

    ico = {
        "st": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#7cb3ff" '
              'stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" '
              'y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" '
              'rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>',
        "on": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#22c55e" '
              'stroke-width="2"><path d="M4 17h3v-5H4zM10.5 17h3V8h-3zM17 17h3V4h-3z"/></svg>',
        "wl": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#38bdf8" '
              'stroke-width="2"><path d="M2 12c2.5-3 4.5-3 7 0s4.5 3 7 0 4.5-3 6 0"/>'
              '<path d="M2 18c2.5-3 4.5-3 7 0s4.5 3 7 0 4.5-3 6 0" opacity=".55"/></svg>',
        "rn": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#a78bfa" '
              'stroke-width="2"><path d="M12 3s5.5 6.2 5.5 10A5.5 5.5 0 0 1 12 18.5 5.5 5.5 0 '
              '0 1 6.5 13C6.5 9.2 12 3 12 3z"/></svg>',
    }
    src_txt = src_label(rt["source"]) if rt["ok"] else "未获取"
    net_dot = "#22c55e" if rt["ok"] else "#ef4444"
    # 运行状态条
    online_n = sum(1 for x in sts if station_status(x, act) != "offline")
    alarm_n = len(act)
    try:
        _ext = db.ext_summary()
        mqtt_n = sum(v["stations"] for v in _ext.values())
    except Exception:
        mqtt_n = 0
    _hub = getattr(MQ, "HUB", None)
    mqtt_ok = bool(_hub and all(c.connected for c in _hub.channels)) if _hub else False
    _ts = max((x.get("last_ts") or "" for x in sts), default="")
    delay_s = 0
    try:
        delay_s = max(0, int((datetime.now() -
                    datetime.strptime(_ts, "%Y-%m-%d %H:%M")).total_seconds()))
    except Exception:
        delay_s = 0
    delay_txt = (f"{delay_s} 秒" if delay_s < 90 else f"{delay_s//60} 分")
    c_on = "#22c55e" if online_n == n else "#eab308"
    c_al = "#ef4444" if alarm_n else "#22c55e"
    c_mq = "#22c55e" if mqtt_ok else "#5d7791"
    c_dl = "#22c55e" if delay_s < 180 else ("#eab308" if delay_s < 600 else "#ef4444")
    statusbar = f"""<div class="statusbar">
      <div class="st-item"><span class="st-k">在线站点</span>
        <b class="st-v" style="color:{c_on}">{online_n}<i>/{n}</i></b></div>
      <div class="st-item"><span class="st-k">活动告警</span>
        <b class="st-v" style="color:{c_al}">{alarm_n}<i> 条</i></b></div>
      <div class="st-item"><span class="st-k">MQTT 接入</span>
        <b class="st-v" style="color:{c_mq}">{mqtt_n}<i> 站</i></b></div>
      <div class="st-item"><span class="st-k">数据延迟</span>
        <b class="st-v" style="color:{c_dl}">{delay_txt}</b></div>
    </div>"""

    badges = f"""<div class="badges">
      <span class="badge"><i style="background:{net_dot}"></i>气象站 · 和风天气</span>
      <span class="badge"><i style="background:#f59e0b"></i>水文站 采集器模拟</span>
      <form method="post" action="/refresh" style="margin:0">
        <button class="ghost" type="submit">刷新实时数据</button></form>
    </div>"""

    cards = f"""
    <div class="cards">
      <div class="card"><div class="k">{ico['rn']}今日流域面雨量</div>
        <div class="v">{rain_today:.1f}<span class="u">mm</span></div></div>
      <div class="card"><div class="k">{ico['on']}在线率</div>
        <div class="v">{rate:.0f}<span class="u">%</span></div></div>
      <div class="card"><div class="k">{ico['wl']}当前最高水位</div>
        <div class="v">{max_stage:.2f}<span class="u">m</span></div></div>
      <div class="card"><div class="k">{ico['st']}测站总数</div>
        <div class="v">{n}<span class="u">处</span></div></div>
      <div class="card"><div class="k">{ico['wl']}水库蓄水量</div>
        <div class="v" style="font-size:17px">—</div>
        <div class="s">本流域上游无水库</div></div>
    </div>"""

    raw = [((s["lon"] - ext["lon_min"]) / (ext["lon_max"] - ext["lon_min"]) * 100,
            (ext["lat_max"] - s["lat"]) / (ext["lat_max"] - ext["lat_min"]) * 100) for s in sts]
    pos = spread(raw)
    dots = []
    for s, (x, y) in zip(sts, pos):
        st = station_status(s, act)
        r = rec.get(s["code"])
        val = f"{r['value']:.2f} {db.ELEMENTS[r['element']]['unit']}" if r else ""
        dots.append(
            f'<a class="dot{" alarm" if st == "alarm" else ""}" href="/station?code={s["code"]}" '
            f'style="left:{x:.2f}%;top:{y:.2f}%;'
            f'background:{STATUS_COLOR[st]};box-shadow:0 0 7px {STATUS_COLOR[st]}">'
            f'<span class="tip"><b>{s["code"]}</b> {s["name"]}<br>{STATUS_TEXT[st]} · {val}</span></a>')

    TYPE_CNT = {}
    for s in sts:
        TYPE_CNT[s["type"]] = TYPE_CNT.get(s["type"], 0) + 1
    tchips = "".join(f'<span class="chip">{k} <b>{v}</b></span>' for k, v in TYPE_CNT.items())

    # Leaflet 用的站点数据
    lf = []
    for s in sts:
        st = station_status(s, act)
        lf.append({"c": s["code"], "n": s["name"], "t": s["type"],
                   "lon": round(s["lon"], 5), "lat": round(s["lat"], 5),
                   "s": STATUS_TEXT[st], "col": STATUS_COLOR[st]})
    stations_json = json.dumps(lf, ensure_ascii=False)
    extent_json = json.dumps(ext)

    mp = f"""<div class="mapbox">
      <div class="map" id="lfmap"></div>
      <script>
        window.__ST = {stations_json};
        window.__EXT = {extent_json};
      </script>
      <div class="legend">
        <span><i style="background:#22c55e"></i>正常</span>
        <span><i style="background:#eab308"></i>离线</span>
        <span><i style="background:#ef4444"></i>告警</span>
        <span class="hint">卫星影像底图；滚轮缩放、拖动平移；右上角可开关流域、水系、测站</span>
      </div>
      <div class="chips">{tchips}</div>
    </div>"""

    rows = []
    for s in sts:
        st = station_status(s, act)
        rows.append(f"""<tr>
          <td><a href="/station?code={s['code']}">{s['code']}</a></td>
          <td style="text-align:left">{s['name']}</td><td>{s['type']}</td>
          <td>{s['lon']:.4f}</td><td>{s['lat']:.4f}</td><td>{s['elev']:.0f}</td>
          <td>{s['comm']}</td><td class="mono">{s.get('last_ts') or '—'}</td>
          <td>{(f'<span class="sdot" style="background:{STATUS_COLOR[st]}"></span>'
                if st == "online" else
                f'<span class="tag" style="background:{STATUS_COLOR[st]}22;'
                f'color:{STATUS_COLOR[st]}">{STATUS_TEXT[st]}</span>')}</td></tr>""")

    upd = f"数据更新于 {datetime.now():%Y-%m-%d %H:%M}"
    rows2 = rows
    body = f"""
    <div class="head">
      <div class="head-main"><h2>驾驶舱</h2><div class="sub">{upd}</div>{badges}</div>
      {statusbar}
    </div>
    <div class="split">
      <div class="panel map-panel"><h3>测站分布 <span class="r">卫星影像 · 流域 · 水系 · {n} 个测站</span></h3>{mp}</div>
      <div class="cards-col">{cards}</div>
    </div>
    <div class="panel"><h3>测站列表 <span class="r">共 {n} 处</span></h3><table>
      <tr><th>编号</th><th>站名</th><th>类型</th><th>经度</th><th>纬度</th>
      <th>海拔/m</th><th>通信</th><th>最新数据</th><th>状态</th></tr>
      {''.join(rows2)}</table></div>
    <div class="foot">
      <span>环境数据：和风天气（联网） · 水文数据：采集器模拟（Modbus RTU）</span>
      <span>页面生成于 {datetime.now():%Y-%m-%d %H:%M:%S}</span>
    </div>"""
    return page("驾驶舱", body, user, "/")


# ---------------------------------------------------------------- 站点详情
def view_station(user, code):
    s = db.station(code)
    if not s:
        return page("未找到", '<div class="panel">测站不存在</div>', user, "/")
    act = active_alarm_codes()
    st = station_status(dict(s), act)

    # 传感器卡片
    sc = ""
    for x in db.sensors(code):
        el = db.ELEMENTS[x["element"]]
        sc += f"""<div class="sensor"><div class="n">{el['label']}</div>
          <div class="m">{x['model']} · {x['element']}</div>
          <div class="p">量程 {x['range_min']:.0f}～{x['range_max']:.0f} {x['unit']}<br>
          精度 {x['accuracy']}　率定系数 {x['coeff']}<br>安装 {x['install_date']}</div></div>"""

    # 图表
    def ser(el):
        return [(r["ts"], r["value"]) for r in db.series(code, el, 48)]

    # 每个要素单独一张图，各有自己的纵轴（避免量级差异导致曲线被压平）
    PLAN = {
        "雨量站": [("rain", "雨量", "mm", "#38bdf8", True, "bar"),
                   ("rain_int", "降雨强度", "mm/h", "#a78bfa", True, "line")],
        "水位站": [("stage", "水位", "m", "#38bdf8", True, "line"),
                   ("wtemp", "水温", "℃", "#f97316", False, "line")],
        "水质站": [("ph", "pH", "", "#22c55e", False, "line"),
                   ("do", "溶解氧", "mg/L", "#38bdf8", True, "line"),
                   ("cod", "高锰酸盐指数", "mg/L", "#f59e0b", True, "line"),
                   ("nh3n", "氨氮", "mg/L", "#a78bfa", True, "line")],
        "支流流量站": [("stage", "水位", "m", "#38bdf8", False, "line"),
                   ("flow", "流量", "m³/s", "#f59e0b", True, "line"),
                   ("velocity", "流速", "m/s", "#22c55e", True, "line")],
        "干流控制站": [("stage", "水位", "m", "#38bdf8", False, "line"),
                   ("flow", "流量", "m³/s", "#f59e0b", True, "line"),
                   ("velocity", "流速", "m/s", "#22c55e", True, "line")],
        "气象站": [("temp", "气温", "℃", "#f97316", False, "line"),
                ("humidity", "湿度", "%", "#38bdf8", True, "line"),
                ("wind", "风速", "m/s", "#22c55e", True, "line"),
                ("pressure", "气压", "hPa", "#a78bfa", False, "line"),
                ("visibility", "能见度", "km", "#f472b6", True, "line"),
                ("radiation", "太阳辐射", "W/m²", "#fbbf24", True, "line"),
                ("evap", "蒸发量", "mm/d", "#34d399", True, "line")],
    }
    cells = []
    for el, lab, unit, color, zero, kind in PLAN.get(s["type"], []):
        pts = ser(el)
        if kind == "bar":
            inner = charts.svg_bar(pts, unit=unit)
        else:
            inner = charts.svg_line([(lab, pts, color)], ylabel=lab, unit=unit,
                                    min_zero=zero)
        cells.append(f'<div class="chart-cell"><div class="chart-cap">{lab}'
                     f'<span>{unit}</span></div>{inner}</div>')
    svg = f'<div class="chartgrid">{"".join(cells)}</div>' if cells else ""
    svg2 = ""

    # 最新值
    last = db.latest(code=code)
    lr = ""
    for r in sorted(last, key=lambda x: x["element"]):
        el = db.ELEMENTS[r["element"]]
        qc = r["quality"]
        color = "#22c55e" if qc == "正常" else ("#eab308" if qc == "可疑" else "#ef4444")
        src = r["source"]
        scolor = "#38bdf8" if src == "联网" else "#94a3b8"
        lr += (f"<tr><td style='text-align:left'>{el['label']}</td>"
               f"<td><b>{r['value']:.2f}</b> {el['unit']}</td><td>{r['ts']}</td>"
               f"<td><span class='tag' style='background:{color}22;color:{color}'>{qc}</span></td>"
               f"<td><span class='tag' style='background:{scolor}22;color:{scolor}'>{src}</span></td></tr>")

    rt = RT.status()
    is_wx = s["type"] == "气象站"
    srcb = (f'<span class="badge"><i style="background:#22c55e"></i>和风天气 · 实时</span>'
            if is_wx else '<span class="badge"><i style="background:#f59e0b"></i>采集器模拟</span>')

    body = f"""
    <div class="head"><div><h2>{s['code']}　{s['name']}</h2>
      <div class="sub">{s['type']} · {s['lon']:.4f}°E, {s['lat']:.4f}°N · 海拔 {s['elev']:.0f} m</div></div>
      <div class="badges">{srcb}
        <a class="badge" href="/export?stations={code}">导出 CSV</a>
        <a class="badge" href="/export?stations={code}&fmt=xlsx">导出 Excel</a></div></div>

    <div class="panel"><h3>实时值 <span class="r">{s.get('comm')} · 控制面积
      {s['ctrl_km2'] or '—'} km²</span></h3>
      <table><tr><th>要素</th><th>数值</th><th>时间</th><th>质量</th><th>来源</th></tr>{lr}</table>
    </div>

    <div class="panel"><h3>近 24 小时过程线</h3>{svg}{svg2}</div>

    <div class="panel"><h3>已部署传感器 <span class="r">{len(db.sensors(code))} 支</span></h3>
      <div class="grid2" style="grid-template-columns:repeat(auto-fill,minmax(240px,1fr))">{sc}</div>
    </div>"""
    return page(s["name"], body, user, "/")


# ---------------------------------------------------------------- 分析
def view_analysis(user, q):
    element = (q.get("element") or ["stage"])[0]
    if element not in db.ELEMENTS:
        element = "stage"
    want = {"rain": ("雨量站",), "stage": ("支流流量站", "干流控制站", "水位站"),
            "flow": ("支流流量站", "干流控制站"), "wtemp": ("水位站",),
            "ph": ("水质站",), "do": ("水质站",), "cod": ("水质站",), "nh3n": ("水质站",),
            "temp": ("气象站",), "humidity": ("气象站",), "wind": ("气象站",),
            "pressure": ("气象站",), "visibility": ("气象站",)}.get(element, ())

    allst = db.stations()
    eligible = [s for s in allst if s["type"] in want]
    codes = q.get("st")
    if codes:
        codes = [c for c in codes if c in {s["code"] for s in eligible}]
    if not codes:
        codes = [s["code"] for s in eligible][:5]

    colors = ["#38bdf8", "#f59e0b", "#22c55e", "#ef4444", "#a78bfa", "#f472b6", "#14b8a6"]
    series = []
    for i, c in enumerate(codes):
        pts = [(r["ts"], r["value"]) for r in db.series(c, element, 48)]
        if pts:
            series.append((c, pts, colors[i % len(colors)]))
    svg = charts.svg_line(series, ylabel=db.ELEMENTS[element]["label"],
                          unit=db.ELEMENTS[element]["unit"],
                          min_zero=element not in ("temp", "wtemp", "ph", "pressure"))

    elsel = "".join(f'<option value="{k}"{" selected" if k == element else ""}>{v["label"]}</option>'
                    for k, v in db.ELEMENTS.items())
    boxes = ""
    for s in eligible:
        ck = " checked" if s["code"] in codes else ""
        boxes += (f'<label class="chk"><input type="checkbox" name="st" value="{s["code"]}"{ck}> '
                  f'{s["code"]} {s["name"]}</label>')
    legend = " ".join(f'<span><i style="background:{c}"></i>{n}</span>' for n, _, c in series)

    body = f"""
    <div class="panel"><h3>多站对比 <span class="r">{len(eligible)} 个测站监测该要素</span></h3>
      <form method="get" action="/analysis">
        <div class="inline" style="margin-bottom:12px">
          <span>要素</span>
          <select name="element" onchange="this.form.submit()">{elsel}</select>
          <button type="submit">更新图表</button>
          <a href="/export?element={element}">导出 CSV</a>
          <a href="/export?element={element}&fmt=xlsx">导出 Excel</a>
        </div>
        <div class="checkwrap">{boxes}</div>
      </form>
      <div class="legend" style="margin-top:12px">{legend}</div>
    </div>
    <div class="panel">{svg}</div>
    <div class="panel" style="color:#8aa0bb;font-size:12.5px">
      提示：勾选多个测站可叠加对比；数据为近 24 小时，实时采集 5 min 一条。系统只保留最近 24 小时观测。
    </div>"""
    return page("数据分析", body, user, "/analysis")


# ---------------------------------------------------------------- 预警
def view_alarms(user, q):
    act = db.alerts(active_only=True)
    hist = db.alerts(limit=100)
    th = db.thresholds()
    stat = db.alarm_stats(7)

    LV_COL = {"蓝": "#3b82f6", "黄": "#eab308", "橙": "#f97316", "红": "#ef4444"}
    lv_rows = ""
    lv_max = max(list(stat["by_level"].values()) + [1])
    for name in ("蓝", "黄", "橙", "红"):
        cnt = stat["by_level"].get(name, 0)
        pct = int(cnt / lv_max * 100)
        lv_rows += (f'<div class="lvrow"><span class="lvtag" style="color:{LV_COL[name]}">'
                    f'{name}色</span><span class="lvbar"><i style="width:{pct}%;'
                    f'background:{LV_COL[name]}"></i></span><b>{cnt}</b></div>')
    st_rows = "".join(
        f'<tr><td class="mono">{a}</td><td style="text-align:left">{b or "—"}</td>'
        f'<td>{c}</td></tr>' for a, b, c in stat["by_station"]) or \
        '<tr><td colspan="3" class="empty">近 7 天无告警</td></tr>'

    day_rows = ""
    days = stat["by_day"] or []
    dmax = max([d[1] for d in days] + [1])
    for d, c in days:
        day_rows += (f'<div class="daybar"><span>{d[5:]}</span>'
                     f'<i style="height:{max(4, int(c / dmax * 54))}px"></i>'
                     f'<b>{c}</b></div>')
    if not day_rows:
        day_rows = '<div class="empty">近 7 天无告警</div>'

    stats_block = f"""<div class="split-stat">
      <div class="panel"><h3>告警统计 <span class="r">近 {stat['days']} 天</span></h3>
        <div class="cards" style="grid-template-columns:repeat(2,1fr);margin-bottom:14px">
          <div class="card"><div class="k">告警总数</div><div class="v">{stat['total']}</div></div>
          <div class="card"><div class="k">未解除</div>
            <div class="v" style="color:{'#ef4444' if stat['active'] else '#22c55e'}">
            {stat['active']}</div></div>
        </div>
        <div class="lvlbox">{lv_rows}</div>
        <h3 style="margin-top:18px">按日分布</h3>
        <div class="daybox">{day_rows}</div>
      </div>
      <div class="panel"><h3>告警最多的测站 <span class="r">TOP 10</span></h3>
        <table><tr><th>站码</th><th>站名</th><th>次数</th></tr>{st_rows}</table>
      </div>
    </div>"""

    def rows(items, with_clear):
        out = ""
        for a in items:
            c = LEVEL_COLOR.get(a["level"], "#94a3b8")
            clr = a["cleared_ts"] or "—"
            org = a.get("origin") or "实测"
            oc = "#a78bfa" if org == "演示" else "#38bdf8"
            out += (f"<tr><td><span class='tag' style='background:{c}22;color:{c}'>"
                    f"{a['level']}</span></td><td>{a['station_code']}</td>"
                    f"<td>{a['name'] or ''}</td><td>{db.ELEMENTS[a['element']]['label']}</td>"
                    f"<td>{a['value']:.2f}</td><td>{a['threshold']:.2f}</td><td>{a['ts']}</td>"
                    f"<td>{clr if with_clear else '—'}</td>"
                    f"<td><span class='tag' style='background:{oc}22;color:{oc}'>{org}</span></td></tr>")
        return out

    th_rows = ""
    for el, r in th.items():
        th_rows += f"""<tr><td>{db.ELEMENTS[el]['label']}</td>
          <td><input type="number" step="0.1" name="{el}_blue" value="{r['blue']}" style="width:80px"></td>
          <td><input type="number" step="0.1" name="{el}_yellow" value="{r['yellow']}" style="width:80px"></td>
          <td><input type="number" step="0.1" name="{el}_orange" value="{r['orange']}" style="width:80px"></td>
          <td><input type="number" step="0.1" name="{el}_red" value="{r['red']}" style="width:80px"></td>
          </tr>"""

    body = f"""
    <div class="panel"><h2>当前告警 <span style="font-weight:400;color:#7f93ad;font-size:12.5px">
      共 {len(act)} 条</span></h2>
      <table><tr><th>级别</th><th>站码</th><th>站名</th><th>要素</th><th>实测</th>
      <th>阈值</th><th>发生时间</th><th>解除</th><th>类型</th></tr>
      {rows(act, False) or '<tr><td colspan="9" class="empty">当前无告警</td></tr>'}</table>
      <div style="margin-top:10px;color:#7f93ad;font-size:12.5px">
        <span class="tag" style="background:#a78bfa22;color:#a78bfa">演示</span> 为初始化时预置的样例数据；
        <span class="tag" style="background:#38bdf822;color:#38bdf8">实测</span> 为采集数据实际超阈触发。
      </div>
    </div>
    <div class="panel"><h2>阈值配置</h2>
      <form method="post" action="/thresholds">
        <table><tr><th>要素</th><th>蓝色</th><th>黄色</th><th>橙色</th><th>红色</th></tr>
        {th_rows}</table>
        <div style="margin-top:12px"><button type="submit">保存阈值</button></div>
      </form>
    </div>
    <div class="panel"><h2>历史告警</h2>
      <table><tr><th>级别</th><th>站码</th><th>站名</th><th>要素</th><th>实测</th>
      <th>阈值</th><th>发生时间</th><th>解除时间</th><th>类型</th></tr>
      {rows(hist, True)}</table>
    </div>"""
    body = stats_block + body
    return page("预警", body, user, "/alarms")


# ---------------------------------------------------------------- 采集传输
def view_collector(user):
    st = C.COLLECTOR.status()
    logs = db.recent_logs(25)
    lr = "".join(f"<tr><td>{l['ts']}</td><td>{l['kind']}</td>"
                 f"<td style='text-align:left'>{l['message']}</td></tr>" for l in logs)
    net = "网络正常" if st["online"] else "网络中断"
    ncolor = "#22c55e" if st["online"] else "#ef4444"

    body = f"""
    <div class="head"><div class="head-main"><h2>实时监控</h2>
      <div class="sub">采集链路 · 网络状态 · 断点续传 · 系统日志</div></div></div>
    <div class="cards">
      <div class="card"><div class="k">网络状态</div>
        <div class="v" style="color:{ncolor};font-size:20px">{net}</div></div>
      <div class="card"><div class="k">本地缓存</div><div class="v">{st['buffered']}
        <span class="u">条</span></div></div>
      <div class="card"><div class="k">累计上送</div><div class="v">{st['sent']}
        <span class="u">条</span></div></div>
      <div class="card"><div class="k">累计补传</div><div class="v">{st['resend']}
        <span class="u">条</span></div></div>
    </div>
    <div class="panel"><h2>采集链路 <span style="font-weight:400;color:#7f93ad;font-size:12.5px">
      水文站：传感器 → RS485/Modbus RTU → RTU → MQTT/北斗 → 中心站；气象站：联网 API 直采</span></h2>
      <div style="margin:6px 0 12px;color:#8aa0bb">最新一帧（Modbus RTU，功能码 0x03，CRC16 校验）</div>
      <div class="mono">{st['last_frame'] or '尚未采集'}</div>
      <div style="margin-top:8px;color:#7f93ad;font-size:12.5px">采集时间：{st['last_ts'] or '—'}</div>
      <div style="margin-top:16px;display:flex;gap:10px;flex-wrap:wrap">
        <form method="post" action="/collector/tick"><button type="submit">立即采集一次</button></form>
        <form method="post" action="/collector/net">
          <input type="hidden" name="online" value="{'0' if st['online'] else '1'}">
          <button type="submit" class="{'danger' if st['online'] else 'ghost'}">
            {'模拟断网' if st['online'] else '恢复网络并补传'}</button>
        </form>
      </div>
    </div>
    <div class="panel"><h2>系统日志</h2>
      <table><tr><th>时间</th><th>类型</th><th>内容</th></tr>{lr}</table>
    </div>
    <div class="panel" style="color:#8aa0bb;font-size:12.5px;line-height:1.8">
      <b>断点续传说明</b><br>
      点击「模拟断网」后，RTU 不再上送数据，观测值写入本地缓存（上表"本地缓存"计数增加）。<br>
      点击「恢复网络并补传」，缓存数据一次性上送，按「站码 + 时间戳 + 要素」去重后入库，
      已存在的记录不会重复写入。<br>
      每次采集都会生成一帧 Modbus RTU 报文，服务端按 CRC16 校验后解析，校验失败的数据丢弃并记录日志。
    </div>"""
    return page("实时监控", body, user, "/collector")


# ---------------------------------------------------------------- 登录
def view_login(err=""):
    """登录页：左侧品牌与功能介绍，右侧登录表单。
    不查询数据库、不展示任何监测数据与统计数字。"""
    return page("登录", f"""
    <div class="login-wrap">
      <div class="login-side">
        <div class="ls-badge">HYDRO TELEMETRY SYSTEM</div>
        <h1>玛纳斯河流域<br>水文自动测报系统</h1>
        <p class="ls-desc">面向山区流域的水情自动监测平台，实现雨量、水位、流量、
          水质与气象要素的自动采集、实时传输、规范存储与可视化展示。</p>

        <div class="ls-feats">
          <div class="feat">
            <span class="fi">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none"
                   stroke="#22d3ee" stroke-width="2"><path d="M3 17l5-6 4 3 4-6 5 5"/>
                   <path d="M3 21h18" opacity=".5"/></svg>
            </span>
            <div><b>实时监测</b><span>雨量、水位、流量、水质与气象要素连续采集</span></div>
          </div>
          <div class="feat">
            <span class="fi">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none"
                   stroke="#f59e0b" stroke-width="2"><path d="M12 3l9 16H3z"/>
                   <path d="M12 9v4M12 16h.01"/></svg>
            </span>
            <div><b>分级预警</b><span>蓝、黄、橙、红四级阈值，超限自动告警</span></div>
          </div>
          <div class="feat">
            <span class="fi">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none"
                   stroke="#a78bfa" stroke-width="2"><ellipse cx="12" cy="6" rx="8" ry="3"/>
                   <path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/></svg>
            </span>
            <div><b>数据管理</b><span>三级质控、按站点与时段的检索与导出</span></div>
          </div>
        </div>

        <div class="ls-chips">
          <span>Modbus RTU</span><span>MQTT 3.1.1</span>
          <span>SQLite</span><span>Leaflet</span>
        </div>

        <svg class="ls-wave" viewBox="0 0 600 90" preserveAspectRatio="none" aria-hidden="true">
          <path d="M0,52 C90,22 150,74 240,48 C330,22 390,70 480,44 C540,28 570,44 600,38"
                fill="none" stroke="rgba(34,211,238,.45)" stroke-width="1.4"/>
          <path d="M0,66 C110,40 170,86 260,62 C350,38 410,80 500,58 C545,47 575,56 600,52"
                fill="none" stroke="rgba(167,139,250,.35)" stroke-width="1.2"/>
          <path d="M0,78 C100,60 180,94 270,74 C360,54 430,88 520,70 C560,62 585,66 600,64"
                fill="none" stroke="rgba(56,189,248,.22)" stroke-width="1"/>
        </svg>
      </div>

      <div class="login-card">
        <div class="lc-head">
          <div class="lc-logo">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none"
                 stroke="#22d3ee" stroke-width="2" stroke-linecap="round">
              <path d="M12 3c3.5 4 6 7.2 6 10a6 6 0 0 1-12 0c0-2.8 2.5-6 6-10z"/>
              <path d="M9 13.5a3 3 0 0 0 6 0" opacity=".6"/>
            </svg>
          </div>
          <div>
            <h2>系统登录</h2>
            <div class="sub">请使用分配的账号进入监测平台</div>
          </div>
        </div>
        {f'<div class="err">{err}</div>' if err else ''}
        <form method="post" action="/login">
          <label>用户名</label>
          <div class="field">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#5d7791"
                 stroke-width="2"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/></svg>
            <input name="u" autofocus autocomplete="username" placeholder="请输入登录名">
          </div>
          <label>密码</label>
          <div class="field">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#5d7791"
                 stroke-width="2"><rect x="4" y="10" width="16" height="11" rx="2"/>
                 <path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>
            <input name="p" type="password" autocomplete="current-password" placeholder="请输入密码">
          </div>
          <button type="submit">登 录</button>
        </form>
        <div class="lc-foot">
          <span>忘记密码请联系系统管理员</span>
          <span class="lc-sec">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#22c55e"
                 stroke-width="2"><path d="M12 2l7 4v6c0 5-3 8-7 10-4-2-7-5-7-10V6z"/></svg>
            加密传输
          </span>
        </div>
      </div>
    </div>""", active="")


# ---------------------------------------------------------------- 服务
class Handler(BaseHTTPRequestHandler):
    def _html(self, body, code=200, cookie=None, location=None):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if cookie:
            self.send_header("Set-Cookie", cookie)
        if location:
            self.send_header("Location", location)
        self.end_headers()
        self.wfile.write(data)

    def _bytes(self, data, ctype, fname=None):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if fname:
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
        self.end_headers()
        self.wfile.write(data)

    def _user(self):
        raw = self.headers.get("Cookie", "")
        for part in raw.split(";"):
            k, _, v = part.strip().partition("=")
            if k == "sid" and v in SESSIONS:
                return SESSIONS[v]
        return None

    def _q(self):
        if "?" not in self.path:
            return {}
        return urllib.parse.parse_qs(self.path.split("?", 1)[1])

    def do_GET(self):
        path = self.path.split("?")[0]
        q = self._q()

        if path == "/login":
            return self._html(view_login())
        if path == "/logout":
            return self._html("", 302, cookie="sid=; Path=/; Max-Age=0", location="/login")
        if path.startswith("/static/"):
            fn = os.path.join(STATIC, os.path.basename(path))
            if not os.path.exists(fn):
                return self._html("not found", 404)
            ct = ("image/png" if fn.endswith(".png") else
                  "text/css; charset=utf-8" if fn.endswith(".css") else
                  "application/javascript; charset=utf-8" if fn.endswith(".js") else
                  "application/json")
            return self._bytes(open(fn, "rb").read(), ct, None)

        user = self._user()
        if not user:
            return self._html(view_login())

        if path == "/export":
            return self._export(q)
        if path == "/station":
            return self._html(view_station(user, (q.get("code") or [""])[0]))
        if path == "/analysis":
            return self._html(view_analysis(user, q))
        if path == "/alarms":
            return self._html(view_alarms(user, q))
        if path == "/collector":
            return self._html(view_collector(user))
        if path == "/mqtt":
            return self._html(view_mqtt(user))
        if path == "/forecast":
            return self._html(view_forecast(user, q))
        if path == "/query":
            return self._html(view_query(user, q))
        if path == "/users":
            return self._html(view_users(user, q))
        if path == "/api/station":
            return self._api_station((q.get("code") or [""])[0])
        if path == "/refresh":
            return self._html("", 302, location="/")
        return self._html(view_dashboard(user))

    def _api_station(self, code):
        """站点摘要 JSON，供地图点击弹窗使用"""
        st = db.station(code)
        if not st:
            return self._bytes(b'{"error":"not found"}',
                               "application/json; charset=utf-8")
        rows = db.latest(code) or []
        if rows:
            st = dict(st, last_ts=max(r["ts"] for r in rows))
        key = station_status(st, active_alarm_codes())
        vals = []
        for rec in rows:
            el = rec["element"]
            meta = db.ELEMENTS.get(el, {})
            vals.append({"label": meta.get("label", el),
                         "value": rec["value"],
                         "unit": meta.get("unit", "")})
        data = {"code": code, "name": st["name"], "type": st["type"],
                "status": STATUS_TEXT[key], "color": STATUS_COLOR[key],
                "elev": (f"{st['elev']:.0f}" if st.get("elev") else "—"),
                "ctrl": (f"{st['ctrl_km2']:.0f}" if st.get("ctrl_km2") else "—"),
                "values": vals}
        return self._bytes(json.dumps(data, ensure_ascii=False).encode(),
                           "application/json; charset=utf-8")

    def _export(self, q):
        codes = [c for c in (q.get("stations") or []) if c]
        if not codes and q.get("element"):
            codes = [s["code"] for s in db.stations()]
        el = [e for e in (q.get("elements") or q.get("element") or []) if e]
        t2 = datetime.now()
        t1 = t2 - timedelta(hours=int((q.get("hours") or ["48"])[0]))
        rows = db.export_rows(codes, el, t1.strftime("%Y-%m-%d %H:%M"),
                             t2.strftime("%Y-%m-%d %H:%M"))
        buf = io.StringIO()
        w = csv.writer(buf)
        table = [["站码", "时间", "要素", "数值", "质量"]]
        for r in rows:
            table.append([r[0], r[1], db.ELEMENTS.get(r[2], {}).get("label", r[2]), r[3], r[4]])
        fmt = (q.get("fmt") or ["csv"])[0]
        stamp = f"{datetime.now():%Y%m%d_%H%M}"
        if fmt == "xlsx":
            data = _xlsx("监测数据", table[0], table[1:])
            return self._bytes(data,
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               f"hydro_{stamp}.xlsx")
        for r in table:
            w.writerow(r)
        data = ("\ufeff" + buf.getvalue()).encode("utf-8")
        return self._bytes(data, "text/csv; charset=utf-8", f"hydro_{stamp}.csv")

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        form = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8"))
        path = self.path.split("?")[0]

        if path == "/login":
            u = (form.get("u") or [""])[0]
            p = (form.get("p") or [""])[0]
            acc = db.check_login(u, p)
            if acc:
                token = os.urandom(16).hex()
                SESSIONS[token] = u
                db.log("auth", f"{u} 登录成功")
                return self._html("", 302, cookie=f"sid={token}; Path=/; HttpOnly",
                                  location="/")
            return self._html(view_login("用户名或密码错误"))

        user = self._user()
        if not user:
            return self._html("", 302, location="/login")

        # ---------------- 用户管理
        if path.startswith("/users/"):
            me = db.user(user) or {}
            if me.get("role") != "admin" and path != "/users/mypwd":
                return self._html("", 302, location="/users?msg=" + urllib.parse.quote("无权限"))
            f = lambda k: (form.get(k) or [""])[0].strip()

            if path == "/users/add":
                u, p, d, r = f("u"), f("p"), f("d"), f("r") or "viewer"
                if not u or len(p) < 4:
                    return self._html("", 302, location="/users?msg=" + urllib.parse.quote("用户名或密码过短"))
                ok, why = db.add_user(u, p, d or u, r if r in ROLE_CN else "viewer")
                db.log("auth", f"{user} 新增账号 {u}（{why}）")
                return self._html("", 302, location="/users?msg=" + urllib.parse.quote(why))

            if path == "/users/pwd":
                u, p = f("u"), f("p")
                if len(p) < 4:
                    return self._html("", 302, location="/users?msg=" + urllib.parse.quote("密码不能少于 4 位"))
                db.set_password(u, p)
                db.log("auth", f"{user} 重置 {u} 的密码")
                return self._html("", 302, location="/users?msg=" + urllib.parse.quote("密码已重置"))

            if path == "/users/active":
                u, v = f("u"), f("v")
                if u == user:
                    return self._html("", 302, location="/users?msg=" + urllib.parse.quote("不能停用自己"))
                db.set_active(u, v == "1")
                db.log("auth", f"{user} {'启用' if v == '1' else '停用'} {u}")
                return self._html("", 302, location="/users?msg=" + urllib.parse.quote("状态已更新"))

            if path == "/users/del":
                u = f("u")
                if u == user:
                    return self._html("", 302, location="/users?msg=" + urllib.parse.quote("不能删除自己"))
                db.del_user(u)
                db.log("auth", f"{user} 删除账号 {u}")
                return self._html("", 302, location="/users?msg=" + urllib.parse.quote("账号已删除"))

            if path == "/users/mypwd":
                old, new = f("old"), f("new")
                if not db.check_login(user, old):
                    return self._html("", 302, location="/users?msg=" + urllib.parse.quote("原密码不正确"))
                if len(new) < 6:
                    return self._html("", 302, location="/users?msg=" + urllib.parse.quote("新密码不能少于 6 位"))
                db.set_password(user, new)
                db.log("auth", f"{user} 修改了自己的密码")
                return self._html("", 302, location="/users?msg=" + urllib.parse.quote("密码已修改"))

        if path == "/collector/net":
            online = (form.get("online") or ["1"])[0] == "1"
            C.COLLECTOR.set_online(online)
            return self._html("", 302, location="/collector")
        if path == "/collector/tick":
            C.COLLECTOR.tick()
            return self._html("", 302, location="/collector")
        if path == "/refresh":
            RT.refresh(force=True)
            return self._html("", 302, location="/")
        if path == "/thresholds":
            for el in ("rain", "stage", "flow"):
                try:
                    db.set_threshold(
                        el,
                        float((form.get(f"{el}_blue") or [0])[0]),
                        float((form.get(f"{el}_yellow") or [0])[0]),
                        float((form.get(f"{el}_orange") or [0])[0]),
                        float((form.get(f"{el}_red") or [0])[0]))
                except (TypeError, ValueError):
                    pass
            db.log("config", "预警阈值已更新")
            return self._html("", 302, location="/alarms")
        return self._html("not found", 404)

    def log_message(self, *a):
        pass


def _on_mqtt(kind, topic, msg):
    try:
        db.save_ext(kind, msg)
    except Exception as e:
        db.log("mqtt", f"{topic} 入库失败：{e}")


def _on_mqtt_state(kind, ok, msg):
    db.log("mqtt", f"{kind} 通道 {'连接' if ok else '断开'}：{msg}")


def bootstrap():
    db.init()
    db.init_users()
    db.init_wq_view()
    db.init_ext()
    csv_path = os.path.join(HERE, "stations.csv")
    if os.path.exists(csv_path):
        db.seed(csv_path, days=1)
    db.init_demo_alarms()
    dropped = db.purge_old()
    if dropped:
        db.log("clean", f"启动清理：删除 {dropped} 条 24 小时以前的观测")
    C.COLLECTOR.reload()
    C.background_loop(interval=60)

    hub = MQ.Hub(_on_mqtt, _on_mqtt_state)
    hub.start()
    MQ.HUB = hub

    def _rt_loop():
        import time as _t
        while True:
            try:
                RT.refresh()
            except Exception as e:
                db.log("net", f"实时刷新异常：{e}")
            _t.sleep(30)
    threading.Thread(target=_rt_loop, daemon=True).start()


if __name__ == "__main__":
    bootstrap()
    print(f"{SITE} 启动于 http://{HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
