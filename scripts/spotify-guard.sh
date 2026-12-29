#!/bin/sh
set -eu
base=/data/alicespotify-plum
run=/tmp/alicespotify-plum
guard=$base/vpn-only/relay
umask 077
export PATH=/usr/sbin:/sbin:/usr/bin:/bin
add() {
    tool=$1; table=$2; shift 2
    "$tool" -t "$table" -C OUTPUT -m owner --gid-owner 42881 "$@" 2>/dev/null ||
        "$tool" -t "$table" -I OUTPUT 1 -m owner --gid-owner 42881 "$@"
}
for tool in iptables ip6tables; do
    if ! "$tool" -S SPOTIFY_ONLY >/dev/null 2>&1; then
        "$tool" -N SPOTIFY_ONLY
        "$tool" -A SPOTIFY_ONLY -p udp --dport 53 -j DROP
        "$tool" -A SPOTIFY_ONLY -p tcp --dport 53 -j DROP
        if [ "$tool" = iptables ]; then
            "$tool" -A SPOTIFY_ONLY -d 127.0.0.1 -p tcp --dport 28082 -j RETURN
        fi
        "$tool" -A SPOTIFY_ONLY -o lo -j RETURN
        if [ "$tool" = iptables ]; then
            "$tool" -A SPOTIFY_ONLY -p udp -d 224.0.0.251 --dport 5353 -j RETURN
            lan=$(cat "$base/lan.cidr")
            "$tool" -A SPOTIFY_ONLY -p tcp -d "$lan" -m conntrack --ctdir REPLY -j RETURN
        fi
        "$tool" -A SPOTIFY_ONLY -j DROP
    fi
    "$tool" -C SPOTIFY_ONLY -j DROP
    add "$tool" filter -j SPOTIFY_ONLY
done
add iptables nat -p tcp ! -d 127.0.0.0/8 -j REDIRECT --to-ports 28082
add iptables nat -p tcp -d 127.0.0.0/8 --dport 53 -j REDIRECT --to-ports 28082
add iptables nat -p udp --dport 53 -j REDIRECT --to-ports 28083
pid=$(cat "$run/relay.pid" 2>/dev/null || true)
if [ "$(readlink "/proc/$pid/exe" 2>/dev/null)" != "$(readlink -f "$guard")" ]; then
    setsid "$guard" </dev/null >"$run/relay.log" 2>&1 &
    echo $! > "$run/relay.pid"
fi
export ALSA_CONFIG_PATH="$base/vpn-only/spotify-alsa.conf"
export APULSE_PLAYBACK_DEVICE=soloist48
exec "$guard" run /bin/sh "$base/share/horohi.soloist/scripts/soloist-original.sh" "$@"
