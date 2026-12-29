#!/bin/sh
set -eu
base=$(mktemp -d)
trap 'rm -rf "$base"' EXIT
sed "s|/data/alicespotify-plum|$base|;s|/tmp/alicespotify-plum|$base/run|;s/sleep 5/sleep 0.1/" health.sh > "$base/watch"
cd "$base"
p=share/horohi.soloist
mkdir -p "$p/lib64" "$p/bin" run var/horohi.soloist
printf '#!/bin/sh\ncat session\n' > "$p/lib64/ld-linux-aarch64.so.1"
printf '#!/bin/sh\ncat network\n' > "$p/bin/curl"
chmod +x "$p/lib64/ld-linux-aarch64.so.1" "$p/bin/curl"
echo $$ > var/horohi.soloist/soloist.pid
echo $$ > run/hy.pid
echo 'logged in: no' > session
echo 401 > network
sh watch &
watch=$!
expect() {
    for i in $(seq 1 50); do
        if [ "$(cat run/health 2>/dev/null)" = "$1" ]; then
            if [ "$1" = ready ]; then test -s run/ready; else test ! -f run/ready; fi
            echo "$1 verified"
            return
        fi
        sleep .1
    done
    exit 1
}
expect offline
echo 'logged in: yes' > session
expect ready
echo 503 > network
expect network
echo 401 > network
expect ready
echo 'logged in: no' > session
expect offline
rm run/health.pid
wait "$watch"
