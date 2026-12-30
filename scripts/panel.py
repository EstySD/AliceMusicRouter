import json, os, re, shlex, subprocess, sys, threading, webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = '127.0.0.1:18764'
URL = 'http://' + HOST
ADB = 'adb'
DEVICE = os.getenv('ALICE_SERIAL','')
if not re.fullmatch(r'[A-Za-z0-9_.:-]+',DEVICE):
    sys.exit('Set ALICE_SERIAL to the device shown by adb devices')
LOCK = threading.Lock()
INIT = """cd /data/alicespotify-plum || exit 1
export YAM_ROOT=$PWD YAM_VAR=$PWD/var YAM_ETC=$PWD/etc YAM_RUN=/tmp/alicespotify-plum
export SPOTIFY_API_PROXY=socks5h://127.0.0.1:28081 NO_PROXY=localhost,127.0.0.1
b=$PWD/share/horohi.soloist
y=$YAM_RUN/youtube
export YTM_ALICE_DATA=$y/state
"""
STATUS = """
cat "$YAM_RUN/health" || echo offline
amixer get Master | grep 'Front Left:' | head -1
if test -f "$y/active"; then
    echo YTM
    "$y/bin/ytm-alice" --json status
else
    echo Spotify
    "$b/lib64/ld-linux-aarch64.so.1" --library-path "$b/lib64" "$b/bin/soloist" ctl -w 127.0.0.1:9090 now --json
fi
echo
tail -1 /tmp/soloist-search.log
"""

def shell(cmd):
    checked=INIT+'(\n'+cmd+'\n) && echo __PANEL_OK__'
    p = subprocess.run([ADB,'-s',DEVICE,'shell',checked],capture_output=True,
                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=45)
    output=p.stdout.decode('utf8','replace').replace('\r','').strip()
    if p.returncode or not output.endswith('__PANEL_OK__'):
        raise RuntimeError
    return output.removesuffix('__PANEL_OK__').strip()

def status():
    health,vol,source,rest=shell(STATUS).split('\n',3)
    raw,_,log=rest.rpartition('\n')
    if not raw and log.startswith('{'): raw,log=log,''
    data=json.loads(raw or '{}')
    if source=='YTM':
        data=data['state']
        queue=data.get('queue',[])
        idx=data.get('index',0)
        item=queue[idx] if 0<=idx<len(queue) else {}
        title,artist=item.get('title'),item.get('artists')
        duration=item.get('duration_ms')
    else:
        item=(data.get('item') or {}).get('decorations',{})
        title=item.get('identity',{}).get('name')
        artist=', '.join(re.findall(r'"entity_type":"artist","decorations":\{"identity":\{"name":"([^"]+)"',raw.split('"context"')[0]))
        duration=item.get('playback',{}).get('duration_ms')
    result='Нет данных'
    for key,label in [('Found a catalog','Совпадение в Spotify'),('No usable','Нет совпадения или ошибка запуска'),
                      ('searching YouTube','Поиск в YouTube Music'),('Music: playing','Выбрана песня YouTube Music'),
                      ('Querying Spotify','Поиск в Spotify')]:
        if key in log: result=label
    return dict(ready=health=='ready',volume=int(re.search(r'(\d+)%',vol)[1]),source=source,
                title=title,artist=artist,duration=duration,position=data.get('position_ms') or (data.get('position') or {}).get('position_ms',0),
                playing=data.get('status')=='playing',result=result)

def action(body):
    cmd=body['action']
    if cmd=='volume':
        v=body['value']
        if type(v)!=int or not 0<=v<=100: raise ValueError
        shell(f'amixer set Master {v}% >/dev/null')
    elif cmd=='search':
        q=body['value'].strip()
        if not re.fullmatch(r"[\w .,'!?&()+-]{1,120}",q): raise ValueError
        shell('test -f "$YAM_RUN/ready" && sh "$b/scripts/control.sh" search '+shlex.quote('включи '+q))
    else:
        yt={'prev':'previous','next':'next','play':'resume','pause':'pause'}[cmd]
        shell(f'if test -f "$y/active"; then sh router/router.sh panel {yt}; else sh "$b/scripts/control.sh" {cmd}; fi')

class Panel(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,code,data=b'',mime='application/json'):
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get('Host')!=HOST: return self.reply(403)
        if self.path=='/': return self.reply(200,Path(__file__).with_suffix('.html').read_bytes(),'text/html')
        if self.path!='/state': return self.reply(404)
        try: data=json.dumps(status()).encode()
        except Exception: return self.reply(503)
        self.reply(200,data)

    def do_POST(self):
        if (self.path!='/control' or self.headers.get('Host')!=HOST or
            self.headers.get('Origin')!=URL or self.headers.get('Content-Type')!='application/json'):
            return self.reply(403)
        try:
            length=int(self.headers['Content-Length'])
            if not 0<length<=2048: raise ValueError
            body=json.loads(self.rfile.read(length))
            with LOCK: action(body)
        except (ValueError,TypeError,KeyError,AttributeError): return self.reply(400)
        except Exception: return self.reply(502)
        self.reply(204)

if __name__=='__main__':
    try: server=ThreadingHTTPServer(('127.0.0.1',18764),Panel)
    except OSError:
        sys.exit('Local port already in use')
    if '--silent' not in sys.argv: webbrowser.open(URL)
    server.serve_forever()
