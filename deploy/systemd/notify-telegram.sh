#!/bin/sh
# Send one Telegram message using secrets from the tmpfs written by tradeassist-secrets.sh.
# Never echoes the token. Failure to alert must not fail the calling unit.
set -u
dir=/run/tradeassist-secrets
token_file="$dir/TRADEASSIST_TELEGRAM_BOT_TOKEN"
chat_file="$dir/TRADEASSIST_TELEGRAM_CHAT_ID"
[ -r "$token_file" ] && [ -r "$chat_file" ] || exit 0
# The URL (which contains the token) goes through a curl config on stdin, not argv, so it
# never shows up in `ps`.
printf 'url = "https://api.telegram.org/bot%s/sendMessage"\n' "$(cat "$token_file")" |
  curl -fsS --max-time 10 -o /dev/null -K - \
    --data-urlencode "chat_id=$(cat "$chat_file")" \
    --data-urlencode "text=$1" || true
