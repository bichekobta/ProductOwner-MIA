#!/usr/bin/env bash

set -euo pipefail

CMD=("$@")
if [ ${#CMD[@]} -eq 0 ]; then
    CMD=("uvicorn" "app.main:app" "--host" "0.0.0.0" "--port" "8202")
fi

CODEX_HOME_DIR="${CODEX_HOME:-/root/.codex}"
CONFIG_FILE="${CODEX_HOME_DIR}/config.toml"
OPENAI_API_KEY="${OPENAI_API_KEY:-}"

# Create workspace directory with proper permissions
WORKSPACE_DIR="${WORKSPACE_DIR:-/workspace}"
mkdir -p "${WORKSPACE_DIR}"
chmod 777 "${WORKSPACE_DIR}"
echo "✓ Workspace directory initialized: ${WORKSPACE_DIR}"

mkdir -p "${CODEX_HOME_DIR}"

if [ -n "${OPENAI_API_KEY}" ]; then
    if ! command -v codex >/dev/null 2>&1; then
        echo "Warning: Codex CLI not found in PATH; skipping auto-login." >&2
    else
        if [ -f "${CONFIG_FILE}" ]; then
            if grep -q '^preferred_auth_method' "${CONFIG_FILE}"; then
                sed -i 's/^preferred_auth_method\s*=.*/preferred_auth_method = "apikey"/' "${CONFIG_FILE}"
            else
                printf 'preferred_auth_method = "apikey"\n' >> "${CONFIG_FILE}"
            fi
        else
            printf 'preferred_auth_method = "apikey"\n' > "${CONFIG_FILE}"
        fi

        status_file=$(mktemp)
        codex login status >"${status_file}" 2>&1 || true
        if ! grep -q 'Logged in' "${status_file}"; then
            if printf '%s' "${OPENAI_API_KEY}" | codex login --with-api-key >>"${status_file}" 2>&1; then
                echo "Codex CLI authenticated with provided API key."
            else
                echo "Warning: Codex CLI automatic login failed." >&2
                cat "${status_file}" >&2
            fi
        else
            echo "Codex CLI already authenticated."
        fi
        rm -f "${status_file}"
    fi
fi

exec "${CMD[@]}"
