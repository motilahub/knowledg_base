#!/usr/bin/env bash

ENV_FILE="${PROJECT_ROOT}/.env"

initialize_env_reader() {
    if ! command -v node >/dev/null 2>&1; then
        printf '[env] 缺少 node 命令，无法读取 .env。\n' >&2
        return 1
    fi
    if [[ ! -f "${ENV_FILE}" ]]; then
        printf '[env] 配置文件不存在：%s\n' "${ENV_FILE}" >&2
        return 1
    fi
}

load_env_value() {
    local key="$1"

    node --env-file="${ENV_FILE}" -e '
const key = process.argv[1]
const value = process.env[key]
if (value === undefined || value === "") {
  process.stderr.write(`[env] 缺少环境变量：${key}\n`)
  process.exit(1)
}
process.stdout.write(value)
' "${key}"
}

load_positive_integer() {
    local key="$1"
    local value

    value="$(load_env_value "${key}")"
    if [[ ! "${value}" =~ ^[1-9][0-9]*$ ]]; then
        printf '[env] %s 必须是正整数。\n' "${key}" >&2
        return 1
    fi
    printf '%s' "${value}"
}

load_positive_number() {
    local key="$1"
    local value

    value="$(load_env_value "${key}")"
    if [[ ! "${value}" =~ ^[0-9]+([.][0-9]+)?$ ]] \
        || [[ "${value}" =~ ^0+([.]0+)?$ ]]; then
        printf '[env] %s 必须是正数。\n' "${key}" >&2
        return 1
    fi
    printf '%s' "${value}"
}

load_boolean() {
    local key="$1"
    local value

    value="$(load_env_value "${key}")"
    if [[ "${value}" != 'true' && "${value}" != 'false' ]]; then
        printf '[env] %s 必须是 true 或 false。\n' "${key}" >&2
        return 1
    fi
    printf '%s' "${value}"
}

resolve_project_path() {
    local configured_path="$1"

    if [[ "${configured_path}" = /* ]]; then
        printf '%s' "${configured_path}"
    else
        printf '%s/%s' "${PROJECT_ROOT}" "${configured_path}"
    fi
}
