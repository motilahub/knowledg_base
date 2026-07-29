#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
source "${SCRIPT_DIR}/_env.sh"

initialize_env_reader
CONDA_ENV_NAME="$(load_env_value 'CONDA_ENV_NAME')"
SQL_OUTPUT_DIR="$(resolve_project_path "$(load_env_value 'MIGRATION_SQL_OUTPUT_DIRECTORY')")"
APP_TIMEZONE="$(load_env_value 'APP_TIMEZONE')"
PYTHON_BIN=''

log() {
    printf '[migrate] %s\n' "$1"
}

usage() {
    cat <<'EOF'
用法：
  ./scripts/migrate.sh                         应用全部未执行迁移
  ./scripts/migrate.sh upgrade [revision]      升级到指定版本，默认 head
  ./scripts/migrate.sh create "变更说明"       根据 SQLAlchemy 模型生成迁移文件
  ./scripts/migrate.sh check                   检查模型与迁移是否一致
  ./scripts/migrate.sh current                 查看数据库当前版本
  ./scripts/migrate.sh history                 查看迁移历史
  ./scripts/migrate.sh sql [target] [file]      生成离线 SQL，默认 target=head
  ./scripts/migrate.sh downgrade <revision>    回退到明确指定的版本

示例：
  ./scripts/migrate.sh
  ./scripts/migrate.sh create "add document title"
  ./scripts/migrate.sh sql base:head
  ./scripts/migrate.sh downgrade 20260729_001
EOF
}

run_alembic() {
    (
        cd "${PROJECT_ROOT}"
        "${PYTHON_BIN}" -m alembic "$@"
    )
}

resolve_output_file() {
    local requested_file="$1"

    if [[ -z "${requested_file}" ]]; then
        mkdir -p "${SQL_OUTPUT_DIR}"
        printf '%s/alembic_%s.sql' \
            "${SQL_OUTPUT_DIR}" \
            "$(TZ="${APP_TIMEZONE}" date '+%Y%m%d_%H%M%S')"
    elif [[ "${requested_file}" = /* ]]; then
        printf '%s' "${requested_file}"
    else
        printf '%s/%s' "${PROJECT_ROOT}" "${requested_file}"
    fi
}

generate_sql() {
    local target="${1:-head}"
    local output_file
    local temporary_file

    output_file="$(resolve_output_file "${2:-}")"
    if [[ "${output_file}" != *.sql ]]; then
        log 'SQL 输出文件必须使用 .sql 扩展名。'
        exit 1
    fi
    if [[ -e "${output_file}" ]]; then
        log "拒绝覆盖已有文件：${output_file}"
        exit 1
    fi

    mkdir -p "$(dirname -- "${output_file}")"
    temporary_file="${output_file}.part"
    trap 'rm -f "${temporary_file}"' EXIT
    run_alembic upgrade "${target}" --sql >"${temporary_file}"
    mv "${temporary_file}" "${output_file}"
    trap - EXIT
    log "SQL 已生成：${output_file}"
}

if ! command -v conda >/dev/null 2>&1; then
    log '缺少 conda 命令。'
    exit 1
fi

PYTHON_BIN="$(conda run -n "${CONDA_ENV_NAME}" python -c 'import sys; print(sys.executable)')"
if [[ ! -x "${PYTHON_BIN}" ]]; then
    log "无法获取 Conda 环境 ${CONDA_ENV_NAME} 的 Python。"
    exit 1
fi

command_name="${1:-upgrade}"
case "${command_name}" in
    upgrade)
        revision="${2:-head}"
        run_alembic upgrade "${revision}"
        run_alembic current
        if ! run_alembic check; then
            log '数据库已升级，但模型与迁移不一致，请执行 create 生成并检查迁移。'
            exit 1
        fi
        ;;
    create)
        if [[ -z "${2:-}" ]]; then
            log 'create 命令必须提供变更说明。'
            usage
            exit 1
        fi
        run_alembic revision --autogenerate -m "$2"
        log '迁移文件已生成，请检查 upgrade/downgrade 内容后执行 migrate.sh。'
        ;;
    check)
        run_alembic check
        ;;
    current)
        run_alembic current
        ;;
    history)
        run_alembic history
        ;;
    sql)
        generate_sql "${2:-head}" "${3:-}"
        ;;
    downgrade)
        if [[ -z "${2:-}" ]]; then
            log 'downgrade 命令必须明确指定目标版本。'
            usage
            exit 1
        fi
        run_alembic downgrade "$2"
        run_alembic current
        ;;
    help|-h|--help)
        usage
        ;;
    *)
        log "未知命令：${command_name}"
        usage
        exit 1
        ;;
esac
