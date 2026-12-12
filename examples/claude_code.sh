#!/usr/bin/env bash
# 让 Claude Code 走本地网关（Anthropic 兼容端点）
# 前置：weirgate up && weirgate check deepseek
set -euo pipefail

export ANTHROPIC_BASE_URL="http://127.0.0.1:8199"
export ANTHROPIC_AUTH_TOKEN="local"
export ANTHROPIC_MODEL="${ANTHROPIC_MODEL:-deepseek}"
export ANTHROPIC_DEFAULT_SONNET_MODEL="$ANTHROPIC_MODEL"
export ANTHROPIC_SMALL_FAST_MODEL="$ANTHROPIC_MODEL"
export ANTHROPIC_DEFAULT_HAIKU_MODEL="$ANTHROPIC_MODEL"

echo "ANTHROPIC_BASE_URL=$ANTHROPIC_BASE_URL  ANTHROPIC_MODEL=$ANTHROPIC_MODEL"
exec claude "$@"
