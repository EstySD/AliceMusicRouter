"""Audit every Git blob reachable from the release branch. Build a source-only ZIP."""
import hashlib
import re
import subprocess
import zipfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
allowed=set("""README.md README.en.md LICENSE SECURITY.md CONTRIBUTING.md CHANGELOG.md
.gitignore .gitattributes .github/workflows/test.yml install.ps1 amr.py
docs/RELEASE.md docs/DEPENDENCIES.md docs/INSTALL.md""".split())
allowed.update('scripts/'+name for name in """
S98alicespotify alsa-check.c build-bridge.ps1 build.py fallback.h fastpcm.c health.sh
package-ytm.py patch-spotify-search.py plum.h router.h router.sh service.sh
spotify-alsa.conf spotify-filter.go spotify-filter_test.go spotify-guard.go spotify-guard.sh
test-handoff.sh test-health.sh test_install.py panel.py panel.html pcm-owner.go track-info.h release.py
test-pcm-owner.sh test-switch-voice.py
switch.sh patch-switch.py test-switch.sh
""".split())
blocked=re.compile(r'(?i)(?:[a-z]:[\\/](?:users|user|documents)[\\/]|[/]home/[^/\s]+/|'
                   r'-----BEGIN [A-Z ]*PRIVATE KEY|github_pat_[a-z0-9_]{20,}|gh[pousr]_[a-z0-9]{20,}|'
                   r'AIza[\w-]{30,}|Bearer [a-z0-9._-]{16,}|https?://[^/\s]+:[^/\s]+@|'
                   r'(?:API_KEY|CLIENT_SECRET|PASSWORD)\s*=\s*["\x27]?[a-z0-9_-]{12,}|'
                   r'\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b|\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b)')

def git(*args):
    return subprocess.check_output(['git',*args],cwd=root)

def audit(name,content,history=False):
    legacy=history and name in {"scripts/video.go","scripts/video_test.go"}
    if (name not in allowed and not legacy) or len(content)>90000 or b'\x00' in content:
        raise SystemExit('Unexpected file: '+name)
    if blocked.search(content.decode('utf8')):
        raise SystemExit('Inspect sensitive pattern: '+name)

def main():
    if git('status','--porcelain').strip():
        raise SystemExit('Commit reviewed changes first')
    for rev in git('rev-list','HEAD').decode().splitlines():
        identity=git('show','-s','--format=%an|%ae|%cn|%ce',rev).decode().strip()
        expected='Alice Music Router contributors|contributors'+'@'+'invalid.example'
        if identity!=expected+'|'+expected:
            raise SystemExit('Review commit metadata')
        for name in git('ls-tree','-r','--name-only',rev).decode().splitlines():
            audit(name,git('show',rev+':'+name),history=True)
    out=root/'.local'/'release'
    out.mkdir(parents=True,exist_ok=True)
    path=out/'AliceMusicRouter-source.zip'
    git('archive','--format=zip','--prefix=AliceMusicRouter/','-o',str(path),'HEAD')
    with zipfile.ZipFile(path) as archive:
        names=set()
        for f in archive.infolist():
            if not f.is_dir():
                name=f.filename.removeprefix('AliceMusicRouter/')
                audit(name,archive.read(f))
                names.add(name)
        if names!=allowed:
            raise SystemExit('Release file set differs from allowlist')
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    (out/'SHA256SUMS').write_text(digest+'  '+path.name+'\n',encoding='ascii')
    print(len(names),'reviewed source files;',digest)

if __name__=='__main__':
    main()
