#!/usr/bin/env bash
# 一次性补跑（安全版）
#
# 与 51 号工单原稿的差异：
# 1) 不读取 ~/.omniroute 密钥库；AGENT_API_KEY 必须已经由外部环境提供。
# 2) 就绪检查用免认证的 /healthz，而不是需要客户端 key 的 /v1/models。
#
# 用法：
#   export AGENT_API_KEY=...   # 由本人在当前 shell 设置，不落盘
#   bash run_real.sh
set -uo pipefail
cd "$(dirname "$0")"

BASE="http://127.0.0.1:20128"

if ! curl -sf -m 2 "$BASE/healthz" >/dev/null 2>&1; then
  omniroute serve --no-open --daemon >/dev/null 2>&1 || true
  for i in $(seq 1 60); do
    curl -sf -m 2 "$BASE/healthz" >/dev/null 2>&1 && break
    sleep 2
  done
fi
if ! curl -sf -m 3 "$BASE/healthz" >/dev/null 2>&1; then
  echo "STOP: 网关 20128 起不来。原因可能是 omniroute 未安装或端口被占。"
  exit 2
fi

if [ -z "${AGENT_API_KEY:-}" ]; then
  echo "STOP: 环境变量里没有 AGENT_API_KEY。脚本不读取密钥库；请在当前 shell 里设置后再跑。"
  exit 3
fi

python run_cross_model.py
echo "DONE: 结果在 out/，把最新 cross_model_*.json 的 models.status 汇总即可。"
