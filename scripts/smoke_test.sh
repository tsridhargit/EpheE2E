#!/usr/bin/env bash
# Smoke-test a running Pulse deployment using only bash + curl (no Python needed).
#   ./scripts/smoke_test.sh https://abc123.execute-api.us-east-1.amazonaws.com pulse-demo
set -uo pipefail
BASE="${1:?usage: smoke_test.sh <base-url> [expected-env]}"; BASE="${BASE%/}"
EXPECT_ENV="${2:-}"
TMP="$(mktemp)"; trap 'rm -f "$TMP"' EXIT

req() { # method path [json] -> sets CODE, BODY; retries while a fresh API warms up
  local m="$1" p="$2" d="${3:-}" i
  for i in 1 2 3 4 5 6; do
    if [ -n "$d" ]; then CODE=$(curl -s -m 15 -o "$TMP" -w '%{http_code}' -X "$m" -H 'content-type: application/json' -d "$d" "$BASE$p")
    else CODE=$(curl -s -m 15 -o "$TMP" -w '%{http_code}' -X "$m" "$BASE$p"); fi
    [ "$CODE" != "000" ] && [ "$CODE" -lt 500 ] && break
    sleep $((i * 2))
  done
  BODY="$(cat "$TMP")"
}
check() { if [ "$1" = "ok" ]; then echo "PASS $2"; else echo "FAIL $2 :: ${3:-}"; exit 1; fi; }

# On GitHub-hosted runners the shared security group does not allow inbound traffic, so we cannot call
# the app from there. Verify the instance booted instead; the full HTTP checks run from a laptop.
if [ -n "${GITHUB_ACTIONS:-}" ]; then
  IID=$(aws cloudformation describe-stacks --stack-name "${EXPECT_ENV:?stack name required}" \
        --query "Stacks[0].Outputs[?OutputKey=='InstanceId'].OutputValue" --output text)
  echo "CI mode: waiting for instance $IID to pass status checks (HTTP checks run from your laptop)"
  aws ec2 wait instance-status-ok --instance-ids "$IID" && echo "PASS instance $IID is healthy" && exit 0
  echo "FAIL instance did not become healthy"; exit 1
fi

# A new EC2 environment needs 1-3 minutes (boot, install Docker, pull the image): wait up to 6 minutes.
echo "Waiting for $BASE to come up..."
for i in $(seq 1 72); do
  c=$(curl -s -m 5 -o /dev/null -w '%{http_code}' "$BASE/api/health" || true)
  [ "$c" = 200 ] && break; sleep 5
done

req GET /api/health
[ "$CODE" = 200 ] && [[ "$BODY" == *'"status": "ok"'* ]] && r=ok || r=bad
check $r "health endpoint" "$CODE $BODY"
if [ -n "$EXPECT_ENV" ]; then
  [[ "$BODY" == *"\"env\": \"$EXPECT_ENV\""* ]] && r=ok || r=bad
  check $r "environment name is $EXPECT_ENV" "$BODY"
fi

req GET /
[ "$CODE" = 200 ] && [[ "$BODY" == *Pulse* ]] && r=ok || r=bad
check $r "home page renders"

TOKEN="smoke-$RANDOM$RANDOM"
req POST /api/entries "{\"name\":\"smoke\",\"message\":\"$TOKEN\"}"
[ "$CODE" = 201 ] && r=ok || r=bad
check $r "POST /api/entries creates" "$CODE $BODY"

req GET /api/entries
[ "$CODE" = 200 ] && [[ "$BODY" == *"$TOKEN"* ]] && r=ok || r=bad
check $r "created entry is listed (persisted in DynamoDB)"

req POST /api/entries '{"name":"","message":"x"}'
[ "$CODE" = 400 ] && r=ok || r=bad
check $r "invalid input rejected with 400" "$CODE"

echo; echo "All smoke checks passed against $BASE"
