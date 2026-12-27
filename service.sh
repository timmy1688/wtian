#!/usr/bin/env bash
# 开发环境脚本：Redis + MySQL 开发容器、后端 API（8000）、前端开发服务器（8080）
# 用法：./service.sh start|stop|restart|status|logs|check|eval|dianji
# 后台登录入口：http://<本机IP>:8080/admin （开发默认管理员 admin / admin123，可用环境变量覆盖）
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${PYTHON:-python}"
RUN_DIR="$ROOT/.service"
LOG_DIR="$RUN_DIR/logs"
# 开发容器数据目录放在本地，容器重建 / 升级镜像也不丢数据
DATA_DIR="$RUN_DIR/data"
REDIS_DATA_DIR="${REDIS_DATA_DIR:-$DATA_DIR/redis}"
MYSQL_DATA_DIR="${MYSQL_DATA_DIR:-$DATA_DIR/mysql}"

API_PORT="${API_PORT:-8000}"
UI_PORT="${UI_PORT:-8080}"

REDIS_CONTAINER="${REDIS_CONTAINER:-wtian-redis-dev}"
MYSQL_CONTAINER="${MYSQL_CONTAINER:-wtian-mysql-dev}"

export RD_HOST="${RD_HOST:-127.0.0.1}"
export RD_PORT="${RD_PORT:-16666}"
export RD_DB="${RD_DB:-0}"
export RD_PASSWORD="${RD_PASSWORD:-123456}"
export MYSQL_HOST="${MYSQL_HOST:-127.0.0.1}"
export MYSQL_PORT="${MYSQL_PORT:-13306}"
export MYSQL_USER="${MYSQL_USER:-root}"
export MYSQL_PASSWORD="${MYSQL_PASSWORD:-wtian_dev_pw}"
export MYSQL_DB="${MYSQL_DB:-wtian}"
export COOKIE_SECURE="${COOKIE_SECURE:-0}"
export WHITELIST_IPS="${WHITELIST_IPS:-127.0.0.1}"
export ACCESS_LIMIT_PER_DAY="${ACCESS_LIMIT_PER_DAY:-10}"
export APP_NAME="${APP_NAME:-wtian}"
# 开发默认管理员（生产在 .env 中配置 ADMIN_USER / ADMIN_PASSWORD_HASH）
export ADMIN_USER="${ADMIN_USER:-admin}"
if [ -z "${ADMIN_PASSWORD_HASH:-}" ]; then
  ADMIN_PASSWORD_HASH="$(cd "$ROOT/api" && "$PYTHON" -m apps.auth.mima "${ADMIN_PASSWORD:-admin123}")"
  export ADMIN_PASSWORD_HASH
fi

mkdir -p "$LOG_DIR"

# 本机已设置的 http_proxy 会让 curl 访问 127.0.0.1 走到代理，检测时绕开
local_curl() { curl --noproxy '*' -s -m 2 -o /dev/null -w '%{http_code}' "$@"; }

pid_file() { echo "$RUN_DIR/$1.pid"; }

is_running() {
  local file
  file="$(pid_file "$1")"
  [ -f "$file" ] && kill -0 "$(cat "$file")" 2>/dev/null
}

port_busy() {
  ss -ltn 2>/dev/null | grep -qE "[:.]$1\b"
}

container_exists() {
  docker ps -a --format '{{.Names}}' | grep -qx "$1"
}

container_running() {
  docker ps --format '{{.Names}}' | grep -qx "$1"
}

# 容器里 dest 挂在本地 want 目录上才算持久化到本地
mounted_at() {
  local cur
  cur="$(docker inspect -f "{{range .Mounts}}{{if eq .Destination \"$2\"}}{{.Type}}:{{.Source}}{{end}}{{end}}" "$1" 2>/dev/null || true)"
  [ "$cur" = "bind:$3" ]
}

# 旧容器数据在匿名卷里：停下后拷到本地目录，稍后按本地目录重建
migrate_container_data() {
  local name="$1" dest="$2" local_dir="$3" tmp
  echo "==> 将 $name 的数据迁移到本地目录 $local_dir" >&2
  if [ "$(docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null)" = "true" ]; then
    docker stop "$name" >/dev/null
  fi
  mkdir -p "$local_dir"
  tmp="$(mktemp -d)"
  docker cp "$name:$dest/." "$tmp/"
  cp -a "$tmp/." "$local_dir/"
  rm -rf "$tmp"
  docker rm "$name" >/dev/null
}

wait_mysql_ready() {
  local i
  for i in $(seq 1 60); do
    if docker exec "$MYSQL_CONTAINER" mysqladmin ping -h 127.0.0.1 --silent >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  echo "mysql 启动超时，查看日志：docker logs $MYSQL_CONTAINER" >&2
  exit 1
}

ensure_redis() {
  mkdir -p "$REDIS_DATA_DIR"
  if container_exists "$REDIS_CONTAINER"; then
    if mounted_at "$REDIS_CONTAINER" /data "$REDIS_DATA_DIR"; then
      container_running "$REDIS_CONTAINER" || { echo "==> 启动容器 $REDIS_CONTAINER"; docker start "$REDIS_CONTAINER" >/dev/null; }
      return 0
    fi
    migrate_container_data "$REDIS_CONTAINER" /data "$REDIS_DATA_DIR"
  fi
  echo "==> 创建容器 $REDIS_CONTAINER（数据目录 $REDIS_DATA_DIR）"
  docker run -d --name "$REDIS_CONTAINER" -p "127.0.0.1:${RD_PORT}:6379" \
    -v "$REDIS_DATA_DIR:/data" redis:7-alpine redis-server --requirepass "$RD_PASSWORD" >/dev/null
}

ensure_mysql() {
  mkdir -p "$MYSQL_DATA_DIR"
  if container_exists "$MYSQL_CONTAINER"; then
    if mounted_at "$MYSQL_CONTAINER" /var/lib/mysql "$MYSQL_DATA_DIR"; then
      container_running "$MYSQL_CONTAINER" || { echo "==> 启动容器 $MYSQL_CONTAINER"; docker start "$MYSQL_CONTAINER" >/dev/null; }
      wait_mysql_ready
      return 0
    fi
    migrate_container_data "$MYSQL_CONTAINER" /var/lib/mysql "$MYSQL_DATA_DIR"
  fi
  echo "==> 创建容器 $MYSQL_CONTAINER（数据目录 $MYSQL_DATA_DIR）"
  docker run -d --name "$MYSQL_CONTAINER" -p "127.0.0.1:${MYSQL_PORT}:3306" \
    -v "$MYSQL_DATA_DIR:/var/lib/mysql" \
    -e MYSQL_ROOT_PASSWORD="$MYSQL_PASSWORD" -e MYSQL_DATABASE="$MYSQL_DB" \
    mysql:8.0 --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci --default-time-zone=+08:00 >/dev/null
  wait_mysql_ready
}

load_api_env() {
  if [ -f "$ROOT/api/.env" ]; then
    set -a
    . "$ROOT/api/.env"
    set +a
  fi
}

start_api() {
  if is_running api; then
    echo "api 已在运行 (pid $(cat "$(pid_file api)"))"
    return 0
  fi
  if port_busy "$API_PORT"; then
    echo "端口 $API_PORT 已被占用" >&2
    exit 1
  fi
  load_api_env
  echo "==> 启动后端 API http://0.0.0.0:$API_PORT"
  (
    cd "$ROOT/api"
    setsid nohup "$PYTHON" -m uvicorn main:app --reload --host 0.0.0.0 --port "$API_PORT" \
      >>"$LOG_DIR/api.log" 2>&1 &
    echo $! >"$(pid_file api)"
  )
  wait_for "http://127.0.0.1:$API_PORT/docs" "api"
}

start_ui() {
  if is_running ui; then
    echo "ui 已在运行 (pid $(cat "$(pid_file ui)"))"
    return 0
  fi
  if port_busy "$UI_PORT"; then
    echo "端口 $UI_PORT 已被占用" >&2
    exit 1
  fi
  if [ ! -d "$ROOT/ui/node_modules" ]; then
    echo "==> 安装前端依赖"
    (cd "$ROOT/ui" && npm install --registry="${NPM_REGISTRY:-https://registry.npmmirror.com}")
  fi
  echo "==> 启动前端开发服务器 http://0.0.0.0:$UI_PORT（/api 代理到 127.0.0.1:$API_PORT）"
  (
    cd "$ROOT/ui"
    API_PROXY_TARGET="http://127.0.0.1:$API_PORT" setsid nohup npm run serve -- --port "$UI_PORT" \
      >>"$LOG_DIR/ui.log" 2>&1 &
    echo $! >"$(pid_file ui)"
  )
  wait_for "http://127.0.0.1:$UI_PORT/" "ui"
}

wait_for() {
  local url="$1" name="$2" i code
  for i in $(seq 1 60); do
    code="$(local_curl "$url" || true)"
    if [ "$code" != "000" ] && [ "$code" != "502" ] && [ "$code" != "503" ]; then
      echo "    $name 就绪 ($url -> $code)"
      return 0
    fi
    if ! is_running "$name"; then
      echo "    $name 启动失败，查看日志：$LOG_DIR/$name.log" >&2
      tail -n 30 "$LOG_DIR/$name.log" >&2 || true
      exit 1
    fi
    sleep 1
  done
  echo "    $name 启动超时，查看日志：$LOG_DIR/$name.log" >&2
  exit 1
}

stop_one() {
  local name="$1" file pid
  file="$(pid_file "$name")"
  [ -f "$file" ] || { echo "$name 未运行"; return 0; }
  pid="$(cat "$file")"
  if kill -0 "$pid" 2>/dev/null; then
    # setsid 起在独立进程组，负 pid 结束整组（uvicorn --reload / npm run serve 会再起子进程）
    kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
    for _ in $(seq 1 20); do
      kill -0 "$pid" 2>/dev/null || break
      sleep 0.2
    done
    kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
  fi
  rm -f "$file"
  echo "==> 已停止 $name"
}

show_status() {
  for name in redis mysql api ui; do
    case "$name" in
      redis) if docker ps --format '{{.Names}}' | grep -qx "$REDIS_CONTAINER"; then echo "redis  运行中 ($REDIS_CONTAINER)"; else echo "redis  未运行"; fi ;;
      mysql) if docker ps --format '{{.Names}}' | grep -qx "$MYSQL_CONTAINER"; then echo "mysql  运行中 ($MYSQL_CONTAINER)"; else echo "mysql  未运行"; fi ;;
      api) if is_running api; then echo "api    运行中 (pid $(cat "$(pid_file api)"), http://127.0.0.1:$API_PORT)"; else echo "api    未运行"; fi ;;
      ui) if is_running ui; then echo "ui     运行中 (pid $(cat "$(pid_file ui)"), http://127.0.0.1:$UI_PORT)"; else echo "ui     未运行"; fi ;;
    esac
  done
  echo "前端（开发）  本机 http://127.0.0.1:$UI_PORT/   局域网 http://$(hostname -I 2>/dev/null | awk '{print $1}'):$UI_PORT/"
  echo "后端（接口）  本机 http://127.0.0.1:$API_PORT/   文档 http://127.0.0.1:$API_PORT/docs"
  echo "管理后台      http://$(hostname -I 2>/dev/null | awk '{print $1}'):$UI_PORT/admin   开发默认管理员 ${ADMIN_USER:-admin} / ${ADMIN_PASSWORD:-admin123}"
}

show_logs() {
  local name="${1:-}"
  case "$name" in
    api) tail -n 50 -f "$LOG_DIR/api.log" ;;
    ui) tail -n 50 -f "$LOG_DIR/ui.log" ;;
    *) echo "用法：./service.sh logs [api|ui]" >&2; exit 1 ;;
  esac
}

cmd_check() {
  cd "$ROOT/api"
  exec "$PYTHON" -m evals.check_engine
}

cmd_eval() {
  load_api_env
  cd "$ROOT/api"
  exec "$PYTHON" -m evals.run_llm_eval "$@"
}

cmd_dianji() {
  cd "$ROOT/api"
  exec "$PYTHON" -m dianji.zhengli "$@"
}

case "${1:-}" in
  start)
    ensure_redis
    ensure_mysql
    start_api
    start_ui
    show_status
    ;;
  stop)
    stop_one ui
    stop_one api
    ;;
  restart)
    stop_one ui
    stop_one api
    "$0" start
    ;;
  status)
    show_status
    ;;
  logs)
    shift || true
    show_logs "${1:-}"
    ;;
  check)
    cmd_check
    ;;
  eval)
    shift || true
    cmd_eval "$@"
    ;;
  dianji)
    shift || true
    cmd_dianji "$@"
    ;;
  ""|-h|--help|help)
    cat <<'USAGE'
用法：./service.sh <命令> [参数]

  start              启动 Redis/MySQL 开发容器、后端 API（8000）、前端开发服务器（8080）
  stop               停止后端与前端（开发容器保持运行）
  restart            重启后端与前端
  status             查看各服务状态与访问地址
  logs [api|ui]      跟踪后端或前端日志
  check              离线检查（排盘算法、典籍数据、规则、提示词）
  eval [--judge]     在线评测（需 api/.env 中的 DEEPSEEK_API_KEY）
  dianji [书目...]   重新整理典籍数据（dianji/zhengli 下各书）；需 opencc-python-reimplemented
USAGE
    ;;
  *)
    echo "未知命令：$cmd（./service.sh help 查看用法）" >&2
    exit 1
    ;;
esac
