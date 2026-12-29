#!/bin/sh
# Match first, then request the native handoff before starting playback.
set -u
umask 077
base=/data/alicespotify-plum
r=/tmp/alicespotify-plum
run=$r/youtube
client=$run/bin/ytm-alice
export YTM_ALICE_DATA="$run/state" YTM_ALICE_WEB_ADDR=off YTM_ALICE_CAST=0
export HTTPS_PROXY=socks5://127.0.0.1:28081 NO_PROXY=127.0.0.1,localhost
export SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt GOMAXPROCS=1
mode=$base/var/horohi.soloist/requests/mode_state
eligible() {
    [ ! -e "$r/ready" ] && [ ! -e "$base/router-disabled" ] &&
    [ "$(cat "$mode" 2>/dev/null)" = spotify ] &&
    kill -0 "$(cat "$r/hy.pid" 2>/dev/null)" 2>/dev/null
}
alive() {
    child=$(cat "$run/player.pid" 2>/dev/null) || return 1
    [ "$(readlink "/proc/$child/exe")" = "$client" ]
}
shutdown() {
    rm -f "$run/available" "$run/confirmed" "$run/active"
    if alive; then kill "$child" 2>/dev/null || true; fi
}
watch() {
    mkdir -p "$run" "$base/router/ytm-state" || exit 1
    if [ ! -e "$run/state" ]; then
        ln -s "$base/router/ytm-state" "$run/state" || exit 1
    fi
    [ "$(readlink "$run/state")" = "$base/router/ytm-state" ] || exit 1
    echo $$ > "$run/watch.pid"
    trap 'shutdown; exit 0' TERM INT
    next=0
    while [ "$(cat "$run/watch.pid")" = "$$" ] && kill -0 "$1" 2>/dev/null; do
        now=$(cut -d. -f1 /proc/uptime)
        if ! eligible; then
            shutdown
            next=0
        elif ! alive; then
            rm -f "$run/available" "$run/active"
            if ! pidof ytm-alice >/dev/null && awk '/MemAvailable:/{exit ($2<54000)}' /proc/meminfo; then
                if [ ! -x "$client" ]; then
                    gzip -dc "$base/router/client.tgz" | tar -xof - -C "$run" || exit 1
                fi
                echo '{"web_addr":"off","announce_text":"","announce_errors":false,"playback_led":false,"youtube_only":false}' > "$run/state/settings.json"
                "$client" serve </dev/null >/dev/null 2>&1 &
                echo $! > "$run/player.pid"
                next=0
            fi
        elif [ "$now" -ge "$next" ]; then
            next=$((now+45))
            code=$("$base/share/horohi.soloist/bin/curl" --proxy "$HTTPS_PROXY" --cacert "$SSL_CERT_FILE" -s -m 5 -o /dev/null -w '%{http_code}' https://music.youtube.com/)
            if [ "$code" = 200 ] && "$client" --json status >/dev/null 2>&1 && eligible; then
                echo "$now" > "$run/available.new"
                mv "$run/available.new" "$run/available"
            else
                rm -f "$run/available"
            fi
        fi
        sleep 2 &
        wait $! || :
    done
    if [ "$(cat "$run/watch.pid" 2>/dev/null)" = "$$" ]; then shutdown; fi
}
# Parse only the pinned client's compact track format. Unknown formats fail closed.
match_track() {
    QUERY="$1" awk '
    function norm(s, i) {
        s=tolower(s)
        for(i=1;i<=n;i++) gsub(up[i],lo[i],s)
        gsub(/ё/,"е",s)
        gsub(/[[:space:],.!?():_-]+|—|–/," ",s)
        gsub(/^ +| +$/,"",s)
        return s
    }
    BEGIN {
        n=split("А Б В Г Д Е Ё Ж З И Й К Л М Н О П Р С Т У Ф Х Ц Ч Ш Щ Ъ Ы Ь Э Ю Я",up," ")
        split("а б в г д е е ж з и й к л м н о п р с т у ф х ц ч ш щ ъ ы ь э ю я",lo," ")
        q=norm(ENVIRON["QUERY"])
        if(!length(q)) exit
    }
    {
        count=split($0,rows,/[{]"id":"/)
        for(j=2;j<=count;j++) {
            split(rows[j],f,/"/)
            if(length(f[1])!=11 || f[1]~/[^A-Za-z0-9_-]/ || f[3]!="title" || f[7]!="artists") continue
            t=norm(f[5]); a=norm(f[9])
            if(t=="" || a=="") continue
            if(a=="face" && q~/^фейс | фейс$/) a="фейс"
            if(q==a " " t || q==t " " a) {print f[1];exit}
            if(!best && q==t) best=f[1]
            if(!artist && q==a && t!~/remix|phonk|фонк|cover|slowed|sped up|ремикс/) artist=f[1]
        }
    }
    END {if(!j || j>count) print (best ? best : artist)}'
}
lookup() {
    result=$("$client" --json search "$1" 2>/dev/null | match_track "$1")
    if [ -n "$result" ]; then printf '%s' "$result"; return; fi
    video=$base/router/video
    [ -x "$video" ] || return 1
    "$video" request "$1" |
        "$base/share/horohi.soloist/bin/curl" --proxy "$HTTPS_PROXY" --cacert "$SSL_CERT_FILE" -fs -m 3 \
            -A Mozilla/5.0 -H 'Content-Type: application/json' --data-binary @- https://www.youtube.com/youtubei/v1/search |
        "$video" select "$1"
}
do_action() {
    alive || return 1
    if [ "$1" != stop ]; then eligible && [ -f "$run/available" ] || return 1; fi
    case "$1" in
        play)
            [ -n "$2" ] || return 1
            echo "$3" > "$run/request"
            if [ -f "$run/active" ]; then
                "$client" stop >/dev/null 2>&1 || return 1
                rm -f "$run/active"
            fi
            id=$(lookup "$2")
            eligible && [ "$(cat "$run/request")" = "$3" ] || return 1
            if [ -z "$id" ]; then
                if [ -f "$run/active" ]; then "$client" stop >/dev/null 2>&1; rm -f "$run/active"; fi
                return 1
            fi
            set -- play "https://music.youtube.com/watch?v=$id" "$3" ;;
        pause|stop) echo "$3" > "$run/request"; [ -f "$run/active" ] || return 1 ;;
        resume|previous|next) [ -f "$run/active" ] || return 1 ;;
        *) return 1 ;;
    esac
    echo "$3" > "$run/request"
    case "$1" in
        play|resume|next|previous)
            echo "$3" > "$run/pending.new"
            mv "$run/pending.new" "$run/pending"
            tries=0
            while [ -e "$run/pending" ]; do
                [ "$tries" -lt 20 ] && [ "$(cat "$run/request")" = "$3" ] || return 1
                sleep 0.1
                tries=$((tries+1))
            done
            if [ "$1" = play ] || [ "$1" = resume ]; then
                . "$base/share/horohi.soloist/scripts/switch.sh" || return 1
                wait_quiet || return 1
            fi
            eligible && [ "$(cat "$run/request")" = "$3" ] || return 1 ;;
    esac
    "$client" "$1" "$2" >/dev/null 2>&1 || return 1
    i=0
    while [ "$i" -lt 24 ] && eligible && [ "$(cat "$run/request")" = "$3" ]; do
        state=$("$client" --json status 2>/dev/null | cut -c1-120)
        case "$1:$state" in
            stop:*'"status":"stopped"'*) rm -f "$run/active"; return 0 ;;
            pause:*'"status":"paused"'*) return 0 ;;
            *:*'"status":"playing"'*)
                [ "$(cat "$run/request")" = "$3" ] || return 1
                touch "$run/active"
                echo "$3" > "$run/confirmed.new"
                mv "$run/confirmed.new" "$run/confirmed"
                return 0 ;;
            *:*'"status":"error"'*) rm -f "$run/active" "$run/available"; return 1 ;;
        esac
        sleep 0.3
        i=$((i+1))
    done
    if [ "$(cat "$run/request")" = "$3" ]; then "$client" stop >/dev/null 2>&1; rm -f "$run/active"; fi
}
case "$1" in
    lookup) lookup "$2" ;;
    match) match_track "$2" ;;
    watch) watch "$2" ;;
    action) do_action "$2" "$3" "$4" ;;
    *) exit 2 ;;
esac
