#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
RUNTIME_DIR="${PROJECT_ROOT}/.runtime"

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
    for attempt in {1..20}; do
        if ! kill -0 "${pid}" 2>/dev/null; then
            rm -f "${pid_file}"
            log "${service_name} 已停止。"
            return 0
        fi
        sleep 0.5
    done

    log "${service_name} 未及时退出，发送强制停止信号。"
    kill -KILL "${pid}" 2>/dev/null || true
    rm -f "${pid_file}"
}

stop_service '前端' "${FRONTEND_PID_FILE}"
stop_service '后端' "${BACKEND_PID_FILE}"
log '系统已停止。'

