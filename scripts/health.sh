#!/bin/sh
set -u
umask 077
cd /data/alicespotify-plum || exit 1
r=/tmp/alicespotify-plum
p=share/horohi.soloist
state=var/horohi.soloist
player=$(cat "$state/soloist.pid") || exit 1
echo $$ > "$r/health.pid"
rm -f "$r/ready"
ttl=0
while kill -0 "$player" 2>/dev/null && [ "$(cat "$state/soloist.pid" 2>/dev/null)" = "$player" ] &&
      [ "$(cat "$r/health.pid" 2>/dev/null)" = "$$" ]; do
    status=$("$p/lib64/ld-linux-aarch64.so.1" --library-path "$p/lib64" "$p/bin/soloist" ctl -w 127.0.0.1:9090 status 2>/dev/null)
    reason=offline
    case "$status" in
        *'logged in: yes'*)
            reason=network
            if [ "$ttl" -le 0 ]; then
                code=$("$p/bin/curl" --cacert /etc/ssl/certs/ca-certificates.crt --proxy socks5h://127.0.0.1:28081 -s -m 5 -o /dev/null -w '%{http_code}' https://api.spotify.com/v1/me)
                [ "$code" = 401 ] && ttl=10
            fi
            if [ "$ttl" -gt 0 ] && kill -0 "$(cat "$r/hy.pid" 2>/dev/null)" 2>/dev/null; then
                ttl=$((ttl-1))
                reason=ready
            fi
            ;;
        *) ttl=0 ;;
    esac
    [ "$(cat "$r/health.pid" 2>/dev/null)" = "$$" ] || exit
    if [ "$reason" = ready ]; then
        cut -d. -f1 /proc/uptime > "$r/ready.new" && mv "$r/ready.new" "$r/ready"
    else
        rm -f "$r/ready"
    fi
    echo "$reason" > "$r/health"
    sleep 5
done
