from pathlib import Path
import hashlib
root = Path(__file__).resolve().parents[1]
src = (root/'.local/stage/share/horohi.soloist/scripts/search_and_play.sh').read_bytes()
assert hashlib.sha256(src).hexdigest() == 'e48d823b7df10e0d8ad71673e10674a47a09420070cf23796705000a123f8809'
anchor = b"    printf '%s' \"$response\" |\n        LC_ALL=C SOLOIST_SEARCH_TERM="
assert src.count(anchor) == 1
hook = b'''    if [ "$TYPE" = track ]; then
        response=$(printf '%s' "$response" | "$BASE_DIR/bin/spotify-filter" "$TERM") || return 1
    fi
'''
term = b'SEARCH_QUERY=$TERM\n'
assert src.count(term) == 1
alias = '''if [ "$TYPE" = track ]; then
    case "$TERM" in
        "фейс "*) TERM="face ${TERM#* }" ;;
        *" фейс") TERM="${TERM% *} face" ;;
    esac
fi
'''.encode()
miss=b'    echo "[search] No usable match; playback unchanged" >> "$LOG"'
assert src.count(miss)==1
fallback=b'''    if [ "$TYPE:$QUEUE:$REMOTE:$RADIO:$CENSORSHIP" = track:0:0:0:0 ] && request_current; then
        echo "[router] Spotify miss; searching YouTube Music songs" >> "$LOG"
        if sh /data/alicespotify-plum/router/router.sh miss "${ARTIST:+$ARTIST }$TERM" "$GENERATION"; then
            echo "[router] YouTube Music: playing" >> "$LOG"
            exit 0
        else
            rc=$?
            if [ "$rc" = 44 ]; then
                signal_error_tts "missing:$GENERATION"
            else
                signal_error_tts "failed:$GENERATION"
            fi
        fi
    elif [ "$TYPE:$QUEUE:$REMOTE:$RADIO" = track:0:0:0 ]; then
        signal_error_tts "missing:$GENERATION"
    fi
    echo "[search] No usable match or handoff failed" >> "$LOG"'''
(root/'.local/search_and_play.sh').write_bytes(src.replace(anchor,hook+anchor).replace(term,alias+term).replace(miss,fallback))
