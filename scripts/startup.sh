#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
source "${SCRIPT_DIR}/_env.sh"

initialize_env_reader
CONDA_ENV_NAME="$(load_env_value 'CONDA_ENV_NAME')"
BACKEND_HOST="$(load_env_value 'APP_HOST')"
BACKEND_PORT="$(load_positive_integer 'APP_PORT')"
FRONTEND_HOST="$(load_env_value 'FRONTEND_HOST')"
FRONTEND_PORT="$(load_positive_integer 'FRONTEND_PORT')"
API_V1_PREFIX="$(load_env_value 'API_V1_PREFIX')"
RUNTIME_DIR="$(resolve_project_path "$(load_env_value 'RUNTIME_DIRECTORY')")"
STARTUP_WAIT_ATTEMPTS="$(load_positive_integer 'STARTUP_WAIT_ATTEMPTS')"
STARTUP_HEALTH_TIMEOUT_SECONDS="$(load_positive_number 'STARTUP_HEALTH_TIMEOUT_SECONDS')"
STARTUP_LOG_TAIL_LINES="$(load_positive_integer 'STARTUP_LOG_TAIL_LINES')"
LOG_DIR="${RUNTIME_DIR}/logs"

BACKEND_PID_FILE="${RUNTIME_DIR}/backend.pid"
FRONTEND_PID_FILE="${RUNTIME_DIR}/frontend.pid"
BACKEND_LOG_FILE="${LOG_DIR}/backend.log"
FRONTEND_LOG_FILE="${LOG_DIR}/frontend.log"
DAEMON_PYTHON=''

mkdir -p "${LOG_DIR}"

log() {
    printf '[startup] %s\n' "$1"
}

require_command() {
    if ! command -v "$1" >/dev/null 2>&1; then
        log "缺少命令：$1"
        exit 1
    fi
}

read_running_pid() {
    local pid_file="$1"
    local pid

    if [[ ! -f "${pid_file}" ]]; then
        return 1
    fi
    pid="$(<"${pid_file}")"
    if [[ ! "${pid}" =~ ^[0-9]+$ ]] || ! kill -0 "${pid}" 2>/dev/null; then
        rm -f "${pid_file}"
        return 1
    fi
    printf '%s' "${pid}"
}

ensure_port_available() {
    local service_name="$1"
    local port="$2"

    if lsof -nP -iTCP:"${port}" -sTCP:LISTEN >/dev/null 2>&1; then
        log "${service_name} 启动失败：端口 ${port} 已被其他进程占用。"
        exit 1
    fi
}

wait_for_url() {
    local service_name="$1"
    local url="$2"
    local log_file="$3"
    local attempt

    for ((attempt = 1; attempt <= STARTUP_WAIT_ATTEMPTS; attempt++)); do
        if curl --fail --silent --show-error \
            --max-time "${STARTUP_HEALTH_TIMEOUT_SECONDS}" \
            "${url}" >/dev/null 2>&1; then
            return 0
        fi
        sleep 1
    done

    log "${service_name} 未在预期时间内就绪，最近日志如下："
    tail -n "${STARTUP_LOG_TAIL_LINES}" "${log_file}" 2>/dev/null || true
    return 1
}

start_detached() {
    local pid_file="$1"
    local log_file="$2"
    local working_directory="$3"
    shift 3

    "${DAEMON_PYTHON}" - "${pid_file}" "${log_file}" "${working_directory}" "$@" <<'PY'
import os
import sys

pid_file, log_file, working_directory, *command = sys.argv[1:]

if os.fork() > 0:
    raise SystemExit(0)

os.setsid()
if os.fork() > 0:
    os._exit(0)

os.chdir(working_directory)
os.umask(0o027)

stdin_fd = os.open(os.devnull, os.O_RDONLY)
log_fd = os.open(log_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
os.dup2(stdin_fd, sys.stdin.fileno())
os.dup2(log_fd, sys.stdout.fileno())
os.dup2(log_fd, sys.stderr.fileno())

with open(pid_file, 'w', encoding='ascii') as file_handle:
    file_handle.write(f'{os.getpid()}\n')

os.execvpe(command[0], command, os.environ)
PY
}

start_backend() {
    local running_pid

    if running_pid="$(read_running_pid "${BACKEND_PID_FILE}")"; then
        log "后端已运行，PID=${running_pid}。"
        return 0
    fi

    ensure_port_available '后端' "${BACKEND_PORT}"
    start_detached \
        "${BACKEND_PID_FILE}" \
        "${BACKEND_LOG_FILE}" \
        "${PROJECT_ROOT}" \
        "${DAEMON_PYTHON}" -m uvicorn app.main:app \
        --app-dir backend \
        --host "${BACKEND_HOST}" \
        --port "${BACKEND_PORT}"

    if ! wait_for_url '后端' "http://${BACKEND_HOST}:${BACKEND_PORT}${API_V1_PREFIX}/health" "${BACKEND_LOG_FILE}"; then
        exit 1
    fi
    log "后端启动成功：http://${BACKEND_HOST}:${BACKEND_PORT}"
}

start_frontend() {
    local running_pid
    local vite_bin="${PROJECT_ROOT}/frontend/node_modules/.bin/vite"

    if running_pid="$(read_running_pid "${FRONTEND_PID_FILE}")"; then
        log "前端已运行，PID=${running_pid}。"
        return 0
    fi

    ensure_port_available '前端' "${FRONTEND_PORT}"
    if [[ ! -x "${vite_bin}" ]]; then
        log '前端依赖尚未安装，请先执行：cd frontend && npm install'
        exit 1
    fi

    start_detached \
        "${FRONTEND_PID_FILE}" \
        "${FRONTEND_LOG_FILE}" \
        "${PROJECT_ROOT}/frontend" \
        "${vite_bin}"

    if ! wait_for_url '前端' "http://${FRONTEND_HOST}:${FRONTEND_PORT}" "${FRONTEND_LOG_FILE}"; then
        exit 1
    fi
    log "前端启动成功：http://${FRONTEND_HOST}:${FRONTEND_PORT}"
}

require_command conda
require_command curl
require_command lsof

DAEMON_PYTHON="$(conda run -n "${CONDA_ENV_NAME}" python -c 'import sys; print(sys.executable)')"
if [[ ! -x "${DAEMON_PYTHON}" ]]; then
    log "无法获取 Conda 环境 ${CONDA_ENV_NAME} 的 Python。"
    exit 1
fi

start_backend
start_frontend
log "系统启动完成。日志目录：${LOG_DIR}"
