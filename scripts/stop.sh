#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
source "${SCRIPT_DIR}/_env.sh"

initialize_env_reader
RUNTIME_DIR="$(resolve_project_path "$(load_env_value 'RUNTIME_DIRECTORY')")"
STOP_WAIT_ATTEMPTS="$(load_positive_integer 'STOP_WAIT_ATTEMPTS')"
STOP_WAIT_INTERVAL_SECONDS="$(load_positive_number 'STOP_WAIT_INTERVAL_SECONDS')"
STOP_FORCE_KILL="$(load_boolean 'STOP_FORCE_KILL')"

BACKEND_PID_FILE="${RUNTIME_DIR}/backend.pid"
FRONTEND_PID_FILE="${RUNTIME_DIR}/frontend.pid"

log() {
    printf '[stop] %s\n' "$1"
}

stop_service() {
    local service_name="$1"
    local pid_file="$2"
    local pid
    local attempt

    if [[ ! -f "${pid_file}" ]]; then
        log "${service_name} 未由管理脚本启动。"
        return 0
    fi

    pid="$(<"${pid_file}")"
    if [[ ! "${pid}" =~ ^[0-9]+$ ]]; then
        log "${service_name} PID 文件无效，已清理。"
        rm -f "${pid_file}"
        return 0
    fi

    if ! kill -0 "${pid}" 2>/dev/null; then
        log "${service_name} 已停止，清理过期 PID 文件。"
        rm -f "${pid_file}"
        return 0
    fi

    kill "${pid}"
    for ((attempt = 1; attempt <= STOP_WAIT_ATTEMPTS; attempt++)); do
        if ! kill -0 "${pid}" 2>/dev/null; then
            rm -f "${pid_file}"
            log "${service_name} 已停止。"
            return 0
        fi
        sleep "${STOP_WAIT_INTERVAL_SECONDS}"
    done

    if [[ "${STOP_FORCE_KILL}" == 'true' ]]; then
        log "${service_name} 未及时退出，发送强制停止信号。"
        kill -KILL "${pid}" 2>/dev/null || true
        rm -f "${pid_file}"
        return 0
    fi
    log "${service_name} 未及时退出，保留 PID 文件。"
    return 1
}

stop_service '前端' "${FRONTEND_PID_FILE}"
stop_service '后端' "${BACKEND_PID_FILE}"
log '系统已停止。'
