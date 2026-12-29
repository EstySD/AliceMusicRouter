from pathlib import Path
import hashlib,sys
src=Path(sys.argv[1]).read_bytes()
if hashlib.sha256(src).hexdigest()!='69985a7bf65023aa8638f43b890ec92ad58302caf7feb46573b38ab2716c1b1a':
    raise SystemExit('Unknown request dispatcher')
old=b'''        sleep 0.3 # Allow Alice to release ALSA dmix, as in the bridge's previous play path.'''
new=b'''        if [ -n "${2:-}" ]; then
            . "$BASE_DIR/scripts/switch.sh" || return 1
            if ! spotify_switch; then
                request_report "$action" handoff 1
                flock -u 8
                return 1
            fi
            request_report "$action" handoff 0
        fi'''
if src.count(old)!=1:
    raise SystemExit('Missing handoff hook')
Path('.local/request_state.sh').write_bytes(src.replace(old,new))
