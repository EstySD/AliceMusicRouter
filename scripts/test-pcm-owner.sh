#!/bin/sh
set -eu
cd /data/alicespotify-plum
r=/tmp/alicespotify-plum
owner=$PWD/vpn-only/pcm-owner
test -x "$owner"
test -x "$r/alsa-check" || test -f "$r/alsa-check"
test -z "$(pidof pcm-owner || true)"
test -z "$(pidof aplay || true)"
! grep -q '^state: RUNNING' /proc/asound/card0/pcm0p/sub0/status || exit 2
export ALSA_CONFIG_PATH=$1
lib=$PWD/share/horohi.soloist/lib64
export ALSA_PLUGIN_DIR="$lib/alsa-lib"
probe(){
    vpn-only/relay run "$lib/ld-linux-aarch64.so.1" --library-path "$lib" "$r/alsa-check"
}
native(){
    env -i PATH=/usr/bin:/bin aplay -q -t raw -D speakers -f S16_LE -c2 -r 48000 -d 1 /dev/zero
}
source_pcm(){
    dd if=/dev/zero bs=3840 count="$1" 2>/dev/null | "$owner"
}
expect(){
    set -- "$1" $(pidof aplay || true)
    n=$1; shift
    if [ "$#" != "$n" ]; then echo "FAIL expected $n got $#"; exit 1; fi
}
start=$(wc -l < "$r/pcm-events")
probe & a=$!
sleep 0.30; expect 1
grep -q '^state: RUNNING' /proc/asound/card0/pcm0p/sub0/status
wait "$a"; expect 0
echo 'PASS real Soloist PCM path'
source_pcm 115 & a=$!
sleep 0.24; expect 1
old=$(pidof aplay)
source_pcm 40 & b=$!
sleep 0.45; expect 1
test "$(pidof aplay)" != "$old"
wait "$b"; sleep 0.15; expect 0
wait "$a"; expect 0
echo 'PASS replacement and no stale resumption'
native & a=$!
sleep 0.24; expect 1
source_pcm 85 & b=$!
sleep 0.4; expect 1
wait "$a"; sleep 0.36; expect 1
wait "$b"; expect 0
echo 'PASS native writer first'
source_pcm 120 & a=$!
sleep 0.3; expect 1
native & b=$!
sleep 0.44; expect 1
wait "$b"; sleep 0.35; expect 1
wait "$a"; expect 0
echo 'PASS native writer late and recovery'
for delay in 0.01 0.12 0.35; do
    probe & a=$!
    sleep "$delay"
    probe & b=$!
    sleep "$delay"
    probe & c=$!
    sleep 0.45; expect 1
    wait "$a"; wait "$b"; wait "$c"; expect 0
    echo "PASS triple switch $delay"
done
tail -n "+$((start+1))" "$r/pcm-events" | awk '
 $3=="opened" {if(current)bad=1;current=$2;cnt++}
 $3=="released" {if(current!=$2)bad=1;current=0}
 $3=="superseded" {old++}
 $3=="probe" {probes++}
 $3=="output-error" {bad=1}
 END {print "opened",cnt,"superseded",old,"external probes",probes; if(current||bad||old<5||!probes)exit 1}'
echo 'PASS no concurrent owners'
