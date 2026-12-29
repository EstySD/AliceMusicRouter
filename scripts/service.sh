#!/bin/sh
cd /data/alicespotify-plum || exit 1
r=/tmp/alicespotify-plum
init=share/horohi.soloist/scripts/yam-init.sh
case "$1" in
    start|restart)
        rm -f "$r/ready"
        sh "$init" "$1" || exit 1
        if [ -f router/router.sh ]; then
            setsid sh /data/alicespotify-plum/router/router.sh watch "$(cat var/horohi.soloist/soloist.pid)" </dev/null >/dev/null 2>&1 &
        fi
        setsid sh /data/alicespotify-plum/health.sh </dev/null >/dev/null 2>&1 &
        sleep 1
        ;;
    stop)
        rm -f "$r/ready" "$r/health.pid"
        watcher=$(cat "$r/youtube/watch.pid" 2>/dev/null)
        if [ -n "$watcher" ] && grep -Fq /data/alicespotify-plum/router/router.sh "/proc/$watcher/cmdline" 2>/dev/null; then
            kill "$watcher" 2>/dev/null || true
        fi
        exec sh "$init" stop ;;
    *) exec sh "$init" "$@" ;;
esac
