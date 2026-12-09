#!/usr/bin/env bash
# Refresh data/ from BenchRouter (read-only) and OpenRouter's public model list.
# Needs the BenchRouter CLI (npm @benchrouter/cli, tested with 0.2.16) and an account token in
# BENCHROUTER_ACCOUNT_TOKEN. The token is read from the environment only; never commit it.
set -euo pipefail
: "${BENCHROUTER_ACCOUNT_TOKEN:?set BENCHROUTER_ACCOUNT_TOKEN}"
BR=${BENCHROUTER_CLI:-benchrouter}
cd "$(dirname "$0")"
mkdir -p data
for task in ../../tasks/*/task.json; do
  rk=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['route_id'])" "$task")
  r=${rk#*/}
  $BR routes show "$rk" --json    > "data/show_$r.json"
  $BR routes catalog "$rk" --json > "data/catalog_$r.json"
  $BR evals list "$rk" --json     > "data/evals_$r.json"
done
# keep only id + pricing (the build uses nothing else)
curl -fsS https://openrouter.ai/api/v1/models | python3 -c "import json,sys;d=json.load(sys.stdin);json.dump({'data':[{'id':m['id'],'pricing':m.get('pricing')} for m in d['data']]},sys.stdout,indent=0,separators=(',',':'))" > data/openrouter_models.json
