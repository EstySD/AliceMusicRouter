#!/bin/sh
set -eu
umask 077
tmp=$(mktemp -d /tmp/handoff.XXXXXX)
trap 'rm -rf "$tmp"' EXIT
sed '/^case "\$1" in/,$d' router.sh > "$tmp/functions"
. "$tmp/functions"
run=$tmp
base=$tmp
mkdir -p "$base/share/horohi.soloist/scripts"
sed "s|/proc/asound/card0/pcm0p/sub0/status|$tmp/pcm|" switch.sh > "$base/share/horohi.soloist/scripts/switch.sh"
echo 'state: RUNNING' > "$tmp/pcm"
client=mock
alive(){ return 0; }
eligible(){ return 0; }
lookup(){ echo fake; }
mock(){
    case "$1" in
        --json) echo '{"status":"playing"}' ;;
        *) echo "$1" >> "$run/events" ;;
    esac
}
touch "$run/available" "$run/active"
do_action play test 101 &
job=$!
sleep 0.4
test "$(cat "$run/events")" = stop
test "$(cat "$run/pending")" = 101
rm "$run/pending"
sleep 0.3
test "$(cat "$run/events")" = stop
echo closed > "$tmp/pcm"
wait "$job"
test "$(tail -1 "$run/events")" = play
test "$(cat "$run/confirmed")" = 101
echo 'PASS ordered handoff'
do_action play test 102 &
job=$!
sleep 0.4
do_action stop '' 103 || :
if wait "$job"; then exit 1; fi
test "$(grep -c '^play$' "$run/events")" = 1
echo 'PASS cancellation'

. "$base/share/horohi.soloist/scripts/switch.sh"
request_current(){ test ! -f "$tmp/cancel"; }
request_cli(){
    case "$1" in
        now) printf '{"status":"%s","is_active":true}\n' "$(cat "$tmp/state")" ;;
        pause)
            echo pause >> "$tmp/trace"
            [ "$scenario" != refuse ] || return 1
            [ "$scenario" = stale ] || echo paused > "$tmp/state"
            if [ "$scenario" = cancel ]; then touch "$tmp/cancel"; fi ;;
        *) return 1 ;;
    esac
}
for scenario in delayed refuse stale cancel busy paused; do
    rm -f "$tmp/cancel"
    : > "$tmp/trace"
    echo playing > "$tmp/state"
    echo closed > "$tmp/pcm"
    case "$scenario" in
        delayed) echo 'state: RUNNING' > "$tmp/pcm"; (sleep 0.4; echo closed > "$tmp/pcm") & ;;
        busy) echo 'state: RUNNING' > "$tmp/pcm" ;;
        paused) echo paused > "$tmp/state" ;;
    esac
    rc=0
    spotify_switch || rc=$?
    case "$scenario" in
        delayed) test "$rc" = 0; test "$(cat "$tmp/trace")" = pause; grep -qx closed "$tmp/pcm" ;;
        paused) test "$rc" = 0; test ! -s "$tmp/trace" ;;
        *) test "$rc" != 0; test "$(cat "$tmp/trace")" = pause ;;
    esac
    echo "PASS Spotify $scenario"
done
