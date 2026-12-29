"""Repackage the pinned Plum release for BusyBox without zstd."""
from pathlib import Path
import hashlib
import tarfile

cache = Path(__file__).resolve().parents[1] / '.local'
archive = cache / 'ytm.yampkg'
if hashlib.sha256(archive.read_bytes()).hexdigest() != '5211de89900121f9594dd66145fa3c9c764e16cfaf852ab6792b742832d79805':
    raise SystemExit('Unexpected ytm-alice package')
with tarfile.open(archive) as src, tarfile.open(cache / 'client.tgz', 'w:gz', format=tarfile.GNU_FORMAT) as dst:
    for member in src:
        if member.isfile() and member.name.startswith(('files/bin/ytm-alice','files/share/')):
            data = src.extractfile(member)
            member.name = member.name.removeprefix('files/')
            dst.addfile(member, data)
