#!/bin/bash
# ============================================================
#  玛纳斯河流域水文自动测报系统 —— 服务器一键部署脚本
#  用法：把本脚本和 manas-hydro.tar.gz 传到服务器同一目录，然后
#        bash 服务器部署.sh
# ============================================================
set -e
PKG="manas-hydro.tar.gz"
DIR="/opt/manas-hydro"

echo "① 安装 Docker…"
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
  systemctl enable docker && systemctl start docker
else
  echo "   已安装，跳过"
fi

echo "② 配置镜像加速（国内拉取基础镜像需要）…"
mkdir -p /etc/docker
cat > /etc/docker/daemon.json <<'JSON'
{
  "registry-mirrors": [
    "https://docker.m.daocloud.io",
    "https://docker.1ms.run",
    "https://hub.rat.dev"
  ]
}
JSON
systemctl restart docker || true
sleep 2

echo "③ 解压程序到 ${DIR}…"
mkdir -p "$DIR"
tar -xzf "$PKG" -C "$DIR" --strip-components=1
cd "$DIR/气象站服务"

echo "④ 生成配置文件（密钥留空，按需自行填写）…"
[ -f .env ] || cp .env.example .env 2>/dev/null || cat > .env <<'ENV'
SITE_NAME=玛纳斯河流域水文自动测报系统
TZ=Asia/Shanghai
ENV

echo "⑤ 构建并启动…"
if docker compose version >/dev/null 2>&1; then
  docker compose up -d --build
else
  docker-compose up -d --build
fi

echo "⑥ 等待启动…"
sleep 8
IP=$(curl -s ifconfig.me 2>/dev/null || echo "服务器公网IP")
echo
echo "=============================================="
echo " 部署完成"
echo " 访问地址： http://${IP}:8000"
echo " 默认账号： MNSsystem / MNS123"
echo "=============================================="
echo " 提示："
echo "   · 云服务器安全组需放行 8000 端口"
echo "   · 首次登录后请到「用户管理」修改密码"
echo "   · 数据存于 ${DIR}/气象站服务/data，重启不丢"
