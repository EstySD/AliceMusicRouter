#!/bin/sh
set -e
umask 077
[ "${1:-}" = --hardware ] || { echo 'Requires --hardware on an idle test station'; exit 2; }
BASE_DIR=/data/alicespotify-plum/share/horohi.soloist
pcm=/proc/asound/card0/pcm0p/sub0/status
grep -Eq '^(closed|state: (PREPARED|SETUP|OPEN))$' "$pcm" || exit 1
tmp=$(mktemp -d /tmp/amr-test.XXXXXX)
SOLOIST_STATE_DIR=$tmp
. "$BASE_DIR/scripts/request_state.sh"
trap 'request_cleanup; rm -rf "$tmp"' EXIT
GENERATION=1
echo 1 > "$tmp/generation"
silent(){
    aplay -q -D speakers -t raw -c 2 -r 48000 -f S16_LE -d "$1" /dev/zero &
    output=$!
    sleep 0.18
    grep -q '^state: RUNNING' "$pcm" || return 1
}
request_cli(){
    case "$1" in
        activate) return 0 ;;
        now) printf '{"status":"%s","is_active":true}\n' "$(cat "$tmp/state")" ;;
        pause)
            echo pause >> "$tmp/trace"
            [ "$scenario" != refuse ] || return 1
            [ "$scenario" = stale ] || echo paused > "$tmp/state"
            if [ "$scenario" = cancel ]; then echo 2 > "$tmp/generation"; fi ;;
        play)
            grep -q '^state: RUNNING' "$pcm" && { echo overlap >> "$tmp/trace"; return 1; }
            echo play >> "$tmp/trace"
            if [ "$scenario" = delayed ]; then
                wait "$output" || return 1
                silent 1 || return 1
                wait "$output" || return 1
            fi ;;
        *) return 1 ;;
    esac
}
for scenario in delayed refuse stale cancel busy paused; do
    echo 1 > "$tmp/generation"
    echo playing > "$tmp/state"
    : > "$tmp/trace"
    case "$scenario" in
        delayed) silent 1 ;;
        busy) silent 3 ;;
        paused) echo paused > "$tmp/state" ;;
    esac
    rc=0
    request_dispatch play fixture || rc=$?
    case "$scenario" in
        delayed) test "$rc" = 0; test "$(tr '\n' ' ' < "$tmp/trace")" = 'pause play ' ;;
        paused) test "$rc" = 0; test "$(cat "$tmp/trace")" = play ;;
        *) test "$rc" != 0; test "$(cat "$tmp/trace")" = pause ;;
    esac
    if [ "$scenario" = busy ]; then wait "$output"; fi
    echo "PASS $scenario"
done
