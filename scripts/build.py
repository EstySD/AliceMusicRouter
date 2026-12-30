"""Build a private ARM64 bundle from pinned upstream files. No device access."""
import hashlib
import gzip
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from urllib.request import urlopen

root = Path(__file__).resolve().parents[1]
src = root / 'scripts'
cache = root / '.local'
stage = cache / 'stage'
package = 'horohi-soloist-1.6.3-plum.yampkg'
rev = 'd9e4e46554aa07dab7aeb3e995e7a9252479bd54'
deps = {
    package: ('84a6d2b05bc35df7eca8007441ee0c47498d9b229f3f4d0abf7a88292cf4f89d',
              'https://github.com/Horohi/soloist-station-lite/releases/download/v1.6.3/'+package),
    'ytm.yampkg': ('5211de89900121f9594dd66145fa3c9c764e16cfaf852ab6792b742832d79805',
                   'https://github.com/SPAWNRYS-ban/ytm-alice/releases/download/v0.7.8/ytm-alice-0.7.8-plum.yampkg'),
    'pcm_ioplug.h': ('28d1abf20ca1b2b6c4de580fba8710ade939ee795a4a9ca72d9d21cd6dc9c3b8',
                     'https://raw.githubusercontent.com/alsa-project/alsa-lib/v1.2.12/include/pcm_ioplug.h'),
    'hy-arm64': ('01dc94b66fbe0b59e8ccfcc9884bf86436f705aa85d5ad91b41e4392edc2ac18',
                 'https://github.com/apernet/hysteria/releases/download/app%2Fv2.14.1/hysteria-linux-arm64'),
}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run(*args, **kw):
    subprocess.run(args, cwd=root, check=True, **kw)

def prepare(fetch):
    cache.mkdir(exist_ok=True)
    for name,(expected,url) in deps.items():
        path=cache/name
        if fetch and not path.exists():
            with urlopen(url,timeout=90) as response:
                data=response.read()
            if hashlib.sha256(data).hexdigest()!=expected:
                raise SystemExit('Download mismatch: '+name)
            path.write_bytes(data)
        if not path.is_file() or digest(path)!=expected:
            raise SystemExit('Missing or incorrect dependency: '+name)
    if fetch and not (cache/'solo').exists():
        run('git','clone','--no-checkout','https://github.com/Horohi/soloist-station-lite.git',cache/'solo')
        run('git','-C',cache/'solo','checkout','--detach',rev)
    run('git','-C',cache/'solo','diff','--exit-code','--quiet',rev,'--','src')

def build():
    if sys.flags.optimize:
        raise SystemExit('Run Python without -O')
    if stage.is_symlink() or stage.is_junction():
        raise SystemExit('Invalid staging path')
    if stage.exists():
        if not (stage/'.amr-stage').is_file():
            raise SystemExit('Unmanaged staging path')
        shutil.rmtree(stage)
    stage.mkdir()
    (stage/'.amr-stage').touch()
    with tarfile.open(cache/package) as archive:
        for member in archive:
            if member.isfile() and member.name.startswith('files/share/horohi.soloist/'):
                member.name=member.name[6:]
                archive.extract(member,stage,filter='data')
    p=stage/'share/horohi.soloist'
    lib=p/'lib64'
    scripts=p/'scripts'
    (scripts/'soloist-service.sh').rename(scripts/'soloist-original.sh')
    run(sys.executable,src/'patch-switch.py',scripts/'request_state.sh')
    shutil.copyfile(cache/'request_state.sh',scripts/'request_state.sh')
    run(sys.executable,src/'patch-spotify-search.py')
    run(sys.executable,src/'package-ytm.py')
    run('pwsh','-NoProfile','-File',src/'build-bridge.ps1')
    plugin=lib/'alsa-lib/libasound_module_pcm_singlepcm.so'
    run(Path(os.environ['LLVM_BIN'])/('clang.exe' if os.name=='nt' else 'clang'),
        '--target=aarch64-linux-gnu','-I'+str(cache),'-fuse-ld=lld','-nostdlib',
        '-ffreestanding','-fno-stack-protector','-fPIC','-shared','-O2',src/'fastpcm.c',
        lib/'libasound.so.2.0.0',lib/'libc.so.6','-o',plugin)
    copies={
        'switch.sh':scripts/'switch.sh',
        'S98alicespotify':stage/'S98alicespotify','service.sh':stage/'bin/soloist-service',
        'spotify-guard.sh':scripts/'soloist-service.sh','health.sh':stage/'health.sh',
        'spotify-alsa.conf':stage/'vpn-only/spotify-alsa.conf','router.sh':stage/'router/router.sh',
    }
    for name,dest in copies.items():
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_text((src/name).read_text(encoding='utf8'),encoding='utf8',newline='\n')
    (stage/'hy.gz').write_bytes(gzip.compress((cache/'hy-arm64').read_bytes(),mtime=0))
    for name,dest in [('soloist-bridge',p/'bin/soloist-bridge'),
                      ('search_and_play.sh',scripts/'search_and_play.sh'),('client.tgz',stage/'router/client.tgz')]:
        shutil.copyfile(cache/name,dest)
    for name,dest in [('spotify-filter',p/'bin/spotify-filter'),('pcm-owner',stage/'vpn-only/pcm-owner'),
                      ('spotify-guard',stage/'vpn-only/relay')]:
        run('go','build','-buildvcs=false','-trimpath','-ldflags=-s -w','-o',dest,src/(name+'.go'),
            env=dict(os.environ,GOOS='linux',GOARCH='arm64',CGO_ENABLED='0'))
    bundle=cache/'private.tar.gz'
    with tarfile.open(cache/'private.tmp','w:gz',format=tarfile.GNU_FORMAT) as out:
        for path in sorted(stage.rglob('*')):
            if not path.is_file() or path.name=='.amr-stage':
                continue
            info=out.gettarinfo(str(path),path.relative_to(stage).as_posix())
            info.uid=info.gid=info.mtime=0
            info.uname=info.gname=''
            info.mode=0o700
            with path.open('rb') as stream:
                out.addfile(info,stream)
    (cache/'private.tmp').replace(bundle)
    (cache/'private.sha256').write_text(digest(bundle),encoding='ascii')
    print('Private build verified:',digest(bundle))

if __name__=='__main__':
    prepare('--fetch' in sys.argv)
    build()
