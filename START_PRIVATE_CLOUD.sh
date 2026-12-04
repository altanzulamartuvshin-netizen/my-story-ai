#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ "${CODESPACES:-}" != true || "${1:-}" != --confirmed-zero-cost ]]; then
  echo 'Stop: first verify remaining personal included Codespaces quota and no additional spending; then pass --confirmed-zero-cost.' >&2; exit 1
fi
[[ -n "${CODESPACE_NAME:-}" && -n "${GITHUB_REPOSITORY:-}" && "${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-}" == app.github.dev ]] || { echo 'Codespaces identity missing'; exit 1; }
command -v gh >/dev/null
# Fail closed: no remote writes besides restricting the existing forwarded port.
gh api "repos/$GITHUB_REPOSITORY" --jq '.private and (.owner.type == "User")' | grep -qx true
gh codespace ports visibility 8770:private -c "$CODESPACE_NAME"
gh codespace ports -c "$CODESPACE_NAME" --json sourcePort,visibility --jq 'any(.[]; .sourcePort == 8770 and .visibility == "private")' | grep -qx true
[[ -x .venv/bin/python ]] || { echo 'Run bash CLOUD_SETUP.sh first'; exit 1; }
export STORY_CODESPACE_PILOT=1 STORY_DATA_DIR="$PWD/.story-cloud-pilot" STORY_BIND=127.0.0.1
export STORY_ENABLE_AI=0 STORY_FREE_PLANS_CONFIRMED=0 STORY_PAYMENT_SANDBOX=1 STORY_DESCRIPTION_ONLY=1
export STORY_CODESPACE_FLUX_PILOT=0
export STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED=0 STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED=0 STORY_CLOUD_PRIVACY_REVIEWED=0
export STORY_PREVIEW=0 STORY_PREVIEW_ADMIN_PASSWORD='' STORY_BANK_INSTRUCTIONS=''
export PYTHONDONTWRITEBYTECODE=1
unset GEMINI_API_KEY GROQ_API_KEY OPENAI_API_KEY STORY_QWEN_MODEL_DIR STORY_FLUX_MODEL_DIR
umask 077
if [[ "${2:-}" == --cloud-illustrations ]]; then
  export STORY_CODESPACE_FLUX_PILOT=1 STORY_ENABLE_AI=1 STORY_FREE_PLANS_CONFIRMED=1
  export STORY_EXTENDED_CLOUD_PILOT_CONFIRMED=1 STORY_IMAGE_LIMIT=20 STORY_TEXT_LIMIT=1
  printf 'Private FLUX manuscript illustrations, sandbox payments only.\n'
else
  unset CLOUDFLARE_API_TOKEN CLOUDFLARE_ACCOUNT_ID
  printf 'Private synthetic fixture pilot, sandbox payments only.\n'
fi
printf 'Open https://%s-8770.%s/\n' "$CODESPACE_NAME" "$GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN"
case "${2:-}" in
  --init-admin) exec .venv/bin/python studio.py --bind 127.0.0.1 --port 8770 --init-admin pilot_admin ;;
  ''|--cloud-illustrations) exec .venv/bin/python studio.py --bind 127.0.0.1 --port 8770 ;;
  *) echo 'Unknown argument'; exit 1 ;;
esac
