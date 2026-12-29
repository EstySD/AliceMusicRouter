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
(root/'.local/search_and_play.sh').write_bytes(src.replace(anchor,hook+anchor).replace(term,alias+term))
