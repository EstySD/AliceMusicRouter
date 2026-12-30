#!/bin/sh
# Require two quiet PCM observations. A submitted pause is not a completed pause.
pcm_quiet() {
    IFS= read -r line < /proc/asound/card0/pcm0p/sub0/status || return 1
    case "$line" in
        closed|'state: PREPARED'|'state: SETUP'|'state: OPEN') return 0 ;;
    esac
    return 1
}
wait_quiet() {
    quiet=0
    for pass in $(seq 1 32); do
        if pcm_quiet; then
            quiet=$((quiet+1))
            [ "$quiet" -lt 2 ] || return 0
        else
            quiet=0
        fi
        sleep 0.06
    done
    return 1
}
spotify_switch() {
    request_current || return 1
    if [ -f /tmp/alicespotify-plum/youtube/active ]; then
        sh /data/alicespotify-plum/router/router.sh action stop '' "switch-$GENERATION" || return 1
    fi
    snapshot=$(request_cli now --json) || return 1
    case "$snapshot" in
        *'"is_active":true'*)
            case "$snapshot" in
                *'"status":"paused"'*|*'"status":"stopped"'*) ;;
                *) request_cli pause >/dev/null || return 1
                   paused=0
                   for attempt in 1 2 3 4 5 6; do
                       snapshot=$(request_cli now --json) || return 1
                       case "$snapshot" in
                           *'"status":"paused"'*|*'"status":"stopped"'*) paused=1; break ;;
                       esac
                       sleep 0.05
                   done
                   [ "$paused" = 1 ] || return 1 ;;
            esac ;;
        *'"is_active":false'*) ;;
        *) return 1 ;;
    esac
    wait_quiet && request_current
}
