#!/usr/bin/env bash
# DIH 助教一键部署（腾讯云 Ubuntu 22.04/24.04、OpenCloudOS、TencentOS 均可）
# 用法：在服务器上以 root 运行  bash setup.sh
# 再次运行即更新：拉取最新仓库、重建知识库、重启服务。
set -euo pipefail
REPO_URL="${REPO_URL:-https://github.com/richiesh/DIH.git}"

if command -v apt-get >/dev/null; then
  apt-get update -y && apt-get install -y git nginx python3
else
  (dnf install -y git nginx python3 || yum install -y git nginx python3)
fi

id dih >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin dih

if [ -d /opt/dih/.git ]; then
  git -C /opt/dih pull --ff-only
else
  git clone --depth 1 "$REPO_URL" /opt/dih   # GitHub 访问慢时，可先把仓库 zip 上传后解压到 /opt/dih
fi
chmod -R a+rX /opt/dih
APP=/opt/dih/chapter15/code/dih_assistant

# 配置文件：第一次部署时生成，之后不覆盖
if [ ! -f /etc/dih-assistant.env ]; then
  install -m 600 "$APP/deploy/dih-assistant.env.example" /etc/dih-assistant.env
  FIRST_RUN=1
fi
chown root:dih /etc/dih-assistant.env && chmod 640 /etc/dih-assistant.env

# 建库：数据库放在网站目录之外
mkdir -p /var/lib/dih-assistant
(cd /var/lib/dih-assistant && python3 "$APP/ingest.py" /opt/dih)
chown -R dih:dih /var/lib/dih-assistant

install -m 644 "$APP/deploy/dih-assistant.service" /etc/systemd/system/dih-assistant.service
install -m 644 "$APP/deploy/nginx-dih.conf" /etc/nginx/conf.d/dih.conf
rm -f /etc/nginx/sites-enabled/default 2>/dev/null || true
nginx -t
systemctl daemon-reload
systemctl enable --now dih-assistant nginx
systemctl restart dih-assistant
systemctl reload nginx

IP=$(curl -s --max-time 3 http://metadata.tencentyun.com/latest/meta-data/public-ipv4 || hostname -I | awk '{print $1}')
echo
echo "部署完成。"
echo "  教材网页：http://$IP/chapter14/web/"
echo "  DIH 助教：http://$IP/   （域名生效后：https://dih.dhshubs.com/）"
if [ "${FIRST_RUN:-0}" = 1 ]; then
  echo
  echo "下一步：填写 DeepSeek 密钥和教师口令"
  echo "  sudo nano /etc/dih-assistant.env"
  echo "  sudo systemctl restart dih-assistant"
fi
echo "腾讯云控制台的防火墙（安全组）需放行 TCP 80 和 443 端口；域名 dih.dhshubs.com 需解析到 $IP。"
