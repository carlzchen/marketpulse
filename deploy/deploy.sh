#!/usr/bin/env bash
# ============================================================
# A股行情监控系统 - 一键部署脚本（Ubuntu/CentOS 通用）
# 用法：
#   1. 将项目上传到服务器（如 /opt/stock）
#      rsync -av --exclude node_modules --exclude .venv --exclude .env ./ root@<ip>:/opt/stock/
#   2. 执行：cd /opt/stock && bash deploy/deploy.sh
# 流程：检查依赖 → 后端 venv+依赖 → .env 生成 → 数据库迁移 →
#       前端构建 → systemd 安装 → Nginx 配置 → 健康自检（AC-1~AC-9 部署侧）
# ============================================================
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/stock}"
BACKEND_DIR="$APP_DIR/backend"
FRONTEND_DIR="$APP_DIR/frontend"
DEPLOY_DIR="$APP_DIR/deploy"
PYTHON="${PYTHON:-python3}"
PORT="${PORT:-8000}"
SERVICE_NAME="stock-market"

log()  { echo -e "\033[1;32m[deploy]\033[0m $*"; }
warn() { echo -e "\033[1;33m[deploy]\033[0m $*"; }
fail() { echo -e "\033[1;31m[deploy]\033[0m $*" >&2; exit 1; }

[[ -d "$BACKEND_DIR" && -d "$FRONTEND_DIR" ]] || fail "未找到 backend/frontend（期望项目位于 $APP_DIR）"

# ── 1. 检查依赖 ──────────────────────────────────────────
log "检查依赖（python3 / node / npm / nginx）..."
for cmd in "$PYTHON" node npm nginx; do
  command -v "$cmd" >/dev/null 2>&1 || fail "缺少依赖: $cmd（请先安装，Ubuntu: sudo apt install python3 nodejs npm nginx）"
done

# ── 2. 后端：虚拟环境 + 依赖 ─────────────────────────────
cd "$BACKEND_DIR"
if [[ ! -d .venv ]]; then
  log "创建 Python 虚拟环境 .venv ..."
  "$PYTHON" -m venv .venv
fi
log "安装后端依赖（pip install -r requirements.txt）..."
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -r requirements.txt -q

# ── 3. .env 生成（AC-9：敏感配置不落代码库）──────────────
if [[ ! -f .env ]]; then
  log "生成 .env（含随机 APP_SECRET）..."
  cp .env.example .env
  # 随机应用密钥
  SECRET="$("$PYTHON" -c 'import secrets; print(secrets.token_urlsafe(32))')"
  sed -i.bak "s|^APP_SECRET=.*|APP_SECRET=$SECRET|" .env && rm -f .env.bak
  warn "请务必修改 .env 中的 ADMIN_PASSWORD（管理员登录密码）后重启服务！"
else
  warn ".env 已存在，跳过生成（如需更换 APP_SECRET 请手动修改）"
fi

# ── 4. 数据库迁移 ────────────────────────────────────────
log "执行数据库迁移（alembic upgrade head）..."
.venv/bin/alembic upgrade head

# ── 5. 前端：依赖 + 构建 ─────────────────────────────────
log "构建前端（npm ci && npm run build）..."
cd "$FRONTEND_DIR"
if [[ -f package-lock.json ]]; then npm ci -q; else npm install -q; fi
npm run build -s

# ── 6. 安装 systemd 服务（替换脚本中的项目路径）──────────
log "安装 systemd 服务 $SERVICE_NAME ..."
sed "s|/opt/stock|$APP_DIR|g" "$DEPLOY_DIR/stock-market.service" > /etc/systemd/system/$SERVICE_NAME.service
systemctl daemon-reload
systemctl enable $SERVICE_NAME >/dev/null 2>&1 || true
systemctl restart $SERVICE_NAME
log "后端已启动（systemctl status $SERVICE_NAME 查看）"

# ── 7. 安装 Nginx 配置并重载 ─────────────────────────────
log "安装 Nginx 配置 ..."
sed "s|/opt/stock|$APP_DIR|g" "$DEPLOY_DIR/nginx.conf" > /etc/nginx/conf.d/stock.conf
if ! nginx -t 2>/dev/null; then
  warn "Nginx 配置校验失败，请检查 /etc/nginx/conf.d/stock.conf"
else
  systemctl reload nginx || service nginx reload || true
fi

# ── 8. 健康自检 ──────────────────────────────────────────
log "等待服务就绪并健康自检..."
for i in $(seq 1 15); do
  if curl -fsS "http://127.0.0.1:$PORT/api/v1/health" >/dev/null 2>&1; then
    break
  fi
  [[ $i -eq 15 ]] && fail "后端 15 秒内未就绪，请查看日志: journalctl -u $SERVICE_NAME -f"
  sleep 1
done
HEALTH=$(curl -fsS "http://127.0.0.1:$PORT/api/v1/health")
log "健康检查通过: $HEALTH"
log "后端进程: OK | 前端静态: $FRONTEND_DIR/dist | Nginx: /api/ 与 /ws/ 已代理"

echo
log "✅ 部署完成！"
warn "  1. 修改 /etc/nginx/conf.d/stock.conf 的 server_name 与证书（可选 HTTPS）"
warn "  2. 确认 .env 中 ADMIN_PASSWORD 已修改"
warn "  3. 浏览器访问 http://<服务器IP>/ （Nginx 80 端口）"
