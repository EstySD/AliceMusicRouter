"""Alice Music Router: offline by default, explicit device selection for ADB."""
import argparse
import getpass
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / '.local'
BASE = '/data/alicespotify-plum'
RUN = '/tmp/alicespotify-plum'
MARK = 'alice-music-router-beta1'
MODEL = r"""test "$(id -u)" = 0
tr '\000' '\n' </proc/device-tree/compatible | grep -qx yandex,plum
test "$(uname -m)" = aarch64
"""
CHECK = MODEL + f"""
for x in {BASE} {RUN} /data/opt/soloist /data/yam/bin/soloist /etc/init.d/S98alicespotify /etc/init.d/S98soloist /etc/init.d/S99spotify-connect; do
    test ! -L "$x" && test ! -e "$x" || exit 1
done
for x in iptables ip6tables aplay setsid sha256sum gzip tar; do command -v "$x" >/dev/null; done
if pidof soloist-bridge >/dev/null || pidof ytm-alice >/dev/null; then exit 1; fi
if grep -q '^Gid:.*42881' /proc/[0-9]*/status 2>/dev/null; then exit 1; fi
if netstat -ln | grep -Eq ':(28081|28082|28083|9090) '; then exit 1; fi
for x in iptables ip6tables; do
    "$x" -S OUTPUT >/dev/null
    if "$x" -S SPOTIFY_ONLY >/dev/null 2>&1; then exit 1; fi
done
"""
OWN = MODEL + f"""
test ! -L {BASE}
test ! -L {RUN}
cd {BASE}
grep -qx {MARK} .amr-owner
"""
STATUS = """
for f in /tmp/alicespotify-plum/monitor.pid /tmp/alicespotify-plum/hy.pid /tmp/alicespotify-plum/relay.pid var/horohi.soloist/soloist.pid var/horohi.soloist/bridge.pid; do
    if test -s "$f" && kill -0 "$(cat "$f")" 2>/dev/null; then echo "$f active"; else echo "$f inactive"; fi
done
"""

def shell(serial, script, payload=b''):
    # Keep secrets out of argv and out of diagnostic messages.
    result = subprocess.run(['adb','-s',serial,'shell','-T','set -eu; umask 077;\n'+script+'\necho AMR_OK'],
                            input=payload,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
    if result.returncode or not result.stdout.rstrip().endswith(b'AMR_OK'):
        raise SystemExit('Station check failed. Check root, model, free space and existing services. No automatic overwrite.')
    return result.stdout.rstrip()[:-6].decode(errors='replace').strip()

def config(lan, profile, keys):
    subnet=ipaddress.IPv4Network(lan)
    if not any(subnet.subnet_of(ipaddress.IPv4Network(x)) for x in
               ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        raise ValueError('Expected a private IPv4 LAN')
    if not isinstance(profile,dict) or not profile.get('server') or not profile.get('auth'):
        raise ValueError('Missing Hysteria client settings')
    if set(profile)-{'server','auth','tls','socks5','obfs','bandwidth','transport','quic','fastOpen','lazy'}:
        raise ValueError('Unsupported Hysteria setting')
    tls=profile.get('tls',{})
    if not isinstance(tls,dict) or tls.get('insecure') or 'ca' in tls:
        raise ValueError('Use verified TLS and system CA roots')
    profile=dict(profile,socks5={'listen':'127.0.0.1:28081'})
    if not all(re.fullmatch(pattern,value) for pattern,value in zip(
        (r'[A-Za-z0-9_-]+',r'[A-Za-z0-9]{32}',r'[A-Za-z0-9]{32}'),keys,strict=True)):
        raise ValueError('Unexpected key format')
    return {'lan.cidr':str(subnet),'hy.json':json.dumps(profile),
            'etc/horohi.soloist/config.env':f'API_KEY="{keys[0]}"\nDEVICE_NAME="Alice Lite 2"',
            'etc/horohi.soloist/spotify_api.conf':f'SPOTIFY_CLIENT_ID="{keys[1]}"\nSPOTIFY_CLIENT_SECRET="{keys[2]}"\nSPOTIFY_API_PROXY="socks5h://127.0.0.1:28081"\nVOICE_MODE="spotify"'}

def install(serial,lan,path):
    bundle=CACHE/'private.tar.gz'
    digest=hashlib.sha256(bundle.read_bytes()).hexdigest()
    if digest!=(CACHE/'private.sha256').read_text().strip():
        raise SystemExit('Rebuild the local package')
    with tarfile.open(bundle) as archive:
        required=sum(m.size for m in archive)//1024+6144
    check=CHECK+f"""
test "$(df -k /data | tail -1 | awk '{{print $(NF-2)}}')" -gt {required}
test "$(df -k /tmp | tail -1 | awk '{{print $(NF-2)}}')" -gt 61440
"""
    shell(serial,check)
    if path.resolve().is_relative_to(ROOT) or not sys.stdin.isatty():
        raise SystemExit('Use an interactive terminal and a VPN profile outside the repository')
    profile=json.loads(path.read_text(encoding='utf-8-sig'))
    files=config(lan,profile,[getpass.getpass(label+': ') for label in ('Soloist key','Spotify client ID','Spotify client secret')])
    shell(serial,check+f"""
mkdir {BASE}
cd {BASE}
echo {MARK} > .amr-owner
mkdir {RUN}
cat > {RUN}/private.gz
echo '{digest}  {RUN}/private.gz' | sha256sum -c -
gzip -dc {RUN}/private.gz | tar -xof -
test -x S98alicespotify
test -x share/horohi.soloist/bin/soloist
rm {RUN}/private.gz
mkdir -p etc/horohi.soloist var/horohi.soloist/requests
echo SOLOIST_NETWORK_MODE=off > etc/horohi.soloist/spotify-network.conf
echo spotify > var/horohi.soloist/requests/mode_state
""",bundle.read_bytes())
    for dest,value in files.items():
        data=(value+'\n').encode()
        shell(serial,OWN+f"cat > {dest}\necho '{hashlib.sha256(data).hexdigest()}  {dest}' | sha256sum -c -",data)
    shell(serial,OWN+'touch .configured')
    print('Installed. Use start to launch.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',nargs='?',default='plan',choices=['plan','build','check','install','start','status','stop','remove','login-tv'])
    p.add_argument('--serial')
    p.add_argument('--profile',type=Path)
    p.add_argument('--lan')
    p.add_argument('--fetch',action='store_true')
    p.add_argument('--apply',action='store_true')
    a=p.parse_args()
    if a.action=='build':
        subprocess.run([sys.executable,ROOT/'scripts/build.py']+(['--fetch'] if a.fetch else []),check=True)
        return
    if a.action=='plan' or (a.action not in ('status','check') and not a.apply):
        print('Preview only. No ADB connection. Target',BASE,'Model: plum. Run --help for options.')
        return
    if not a.serial or not re.fullmatch('[A-Za-z0-9_.:-]+',a.serial):
        p.error('Provide --serial from adb devices')
    if a.action=='install':
        if not a.lan or not a.profile:
            p.error('Provide --lan and --profile')
        install(a.serial,a.lan,a.profile)
        return
    commands={
        'check':CHECK+'echo "Clean Plum target"',
        'status':OWN+STATUS,
        'start':OWN+'test -f .configured; ./S98alicespotify start; sleep 6;'+STATUS,
        'stop':OWN+'./S98alicespotify stop',
        'login-tv':OWN+f'export YTM_ALICE_DATA={RUN}/youtube/state; {RUN}/youtube/bin/ytm-alice --json login tv',
        'remove':OWN+f"""
test ! -e /etc/init.d/S98alicespotify
if test -f .configured; then ./S98alicespotify stop; sleep 3; fi
if pidof soloist-bridge >/dev/null || pidof ytm-alice >/dev/null; then exit 1; fi
cd /
rm -rf {BASE} {RUN}
echo 'Removed. Reboot to clear runtime firewall rules.'
"""}
    out=shell(a.serial,commands[a.action])
    if a.action=='login-tv':
        match=re.search(r'"user_code"\s*:\s*"([A-Z0-9-]+)"',out)
        print('https://www.google.com/device '+match[1] if match else 'No code. Check YouTube availability.')
    else:
        print(out or 'OK')

if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,subprocess.SubprocessError) as err:
        raise SystemExit('Operation failed: '+type(err).__name__+'. Check prerequisites and local inputs.') from None
