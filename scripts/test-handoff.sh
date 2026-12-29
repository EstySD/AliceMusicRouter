#!/bin/sh
set -eu
umask 077
tmp=$(mktemp -d /tmp/handoff.XXXXXX)
trap 'rm -rf "$tmp"' EXIT
sed '/^case "\$1" in/,$d' router.sh > "$tmp/functions"
. "$tmp/functions"
run=$tmp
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
