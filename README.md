# 玛纳斯河流域水文自动测报系统

课程设计成果：基于 Copernicus GLO-30 DEM 的流域分析、26 个遥测站布设、Modbus RTU 采集模拟、
SQLite 数据管理，以及一个零第三方依赖的 Web 展示系统。

## 目录结构

| 目录 | 内容 |
|---|---|
| `报告书/` | 设计报告（62 页）、需求分析、遥测站点、数据传输、项目概况，以及插图 |
| `气象站服务/` | Web 系统源码：采集、数据库、图表、页面、用户管理 |
| `程序/` | 流域分析、制图、报告生成的 Python 脚本 |
| `vector/` | 流域、子流域、河网、等高线、测站（GeoPackage / Shapefile） |
| `统计表/` | 测站清单与统计结果 |
| `manas_hydro.qgz` | QGIS 工程（26 个测站、6 类符号） |

> `原始数据/` 与 `raster/` 为 DEM 原始瓦片与中间栅格，体积数百 MB，未纳入仓库；
> 用 `程序/` 下的脚本可从原始 DEM 重新生成。

## 运行 Web 系统

```bash
cd 气象站服务
cp .env.example .env      # 填入自己的 MQTT / 天气 API 参数（可留空）
docker compose up -d
```

浏览器打开 <http://localhost:8000>，默认账号 `MNSsystem` / `MNS123`（登录后可在“用户管理”中修改）。

> **在线演示**：<http://43.136.45.139:8000>（已部署至腾讯云，账号同上）

也可以用 Python 直接运行，不需要 Docker：

```bash
cd 气象站服务
python3 app.py
```

## 技术栈

- Python 3.12 标准库（无第三方依赖）：`http.server`、`sqlite3`、`socket`、`csv`、`zipfile`
- SQLite 数据库；Modbus RTU（CRC16）采集模拟；MQTT 3.1.1 客户端为手写实现
- 前端：Leaflet 1.9.4 + Esri 全球卫星影像 + GeoJSON 矢量叠加；图表为服务端生成的 SVG
- QGIS 3.44 / GDAL 完成流域分析与制图

## 说明

- 气象要素为联网实采（wttr.in），水文要素为按规范生成的模拟数据
- 外部 MQTT 平台为只读订阅，用于验证跨网络接入；链路真实、数据为对方模拟
- 数据库只保留最近 24 小时观测，启动时自动清理
