#!/usr/bin/env bash
set -euo pipefail

: "${DEPLOY_HOST:?Set production secret DEPLOY_HOST}"
: "${DEPLOY_USER:?Set production secret DEPLOY_USER}"
: "${DEPLOY_PORT:?Set production secret DEPLOY_PORT}"

# Reject option-like SSH targets before passing them to the client.
[[ "$DEPLOY_HOST" =~ ^[a-zA-Z0-9][a-zA-Z0-9.-]*$ ]]
[[ "$DEPLOY_USER" =~ ^[a-z_][a-z0-9_-]*$ ]]
[[ "$DEPLOY_PORT" =~ ^[0-9]{1,5}$ ]]
(( 10#$DEPLOY_PORT >= 1 && 10#$DEPLOY_PORT <= 65535 ))

python3 -c 'import json,os; print(json.dumps({"api":os.environ.get("API_TAG",""),"web":os.environ.get("WEB_TAG","")}))' |
  ssh -T -p "$DEPLOY_PORT" \
    -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes \
    -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 \
    "$DEPLOY_USER@$DEPLOY_HOST" \
    'sudo -n /usr/local/sbin/deploy-mdshare' |
  tee deployment-summary.md
