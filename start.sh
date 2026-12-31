#!/bin/sh
set -eu

for key in "${PUBLISH_KEY:-}" "${SNAPSHOT_KEY:-}"; do
    case "$key" in
        *[!a-zA-Z0-9_-]*) echo "Use only letters, digits, - or _ in keys." >&2; exit 1 ;;
    esac
    if [ "${#key}" -lt 16 ] || [ "${#key}" -gt 64 ]; then
        echo "Use a key length between 16 and 64 characters." >&2
        exit 1
    fi
done
if [ "$PUBLISH_KEY" = "$SNAPSHOT_KEY" ]; then
    echo "Use a different key for publishing and reading snapshots." >&2
    exit 1
fi

umask 077
sed "s/PUBLISH_KEY/$PUBLISH_KEY/" /app/mediamtx.yml > /tmp/mediamtx.yml
exec mediamtx /tmp/mediamtx.yml
