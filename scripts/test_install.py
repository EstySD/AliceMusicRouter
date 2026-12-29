import contextlib
import io
import json
import sys
import unittest
import tempfile
import tarfile
import hashlib
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import amr

class Installer(unittest.TestCase):
    def test_synthetic_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache=Path(tmp)
            bundle=cache/'private.tar.gz'
            with tarfile.open(bundle,'w:gz'):
                pass
            (cache/'private.sha256').write_text(hashlib.sha256(bundle.read_bytes()).hexdigest())
            profile=cache/'profile.json'
            profile.write_text(json.dumps({'server':'example.invalid','auth':'fake-vpn-key'}))
            with patch.object(amr,'CACHE',cache), patch.object(amr.sys.stdin,'isatty',return_value=True), \
                 patch.object(amr.getpass,'getpass',side_effect=['fake-soloist-key','a'*32,'b'*32]), \
                 patch.object(amr,'shell') as shell:
                amr.install('fixture','10.0.0.0/24',profile)
                commands='\n'.join(c.args[1] for c in shell.call_args_list)
                self.assertNotIn('fake-vpn-key',commands)
                self.assertNotIn('fake-soloist-key',commands)
                self.assertNotIn('mount -o',commands)
                self.assertIn('touch .configured',commands)
                self.assertEqual(shell.call_args_list[1].args[2],bundle.read_bytes())
            with patch.object(amr,'CACHE',cache), patch.object(amr,'shell',side_effect=SystemExit) as shell:
                with self.assertRaises(SystemExit):
                    amr.install('fixture','10.0.0.0/24',profile)
                shell.assert_called_once()

    def test_preview(self):
        for action in ('install','start','stop','remove','login-tv'):
            with patch.object(sys,'argv',['amr',action]), patch.object(amr,'shell') as shell:
                with contextlib.redirect_stdout(io.StringIO()):
                    amr.main()
                shell.assert_not_called()

    def test_closed_target(self):
        with patch.object(amr.subprocess,'run') as call:
            call.return_value.returncode=1
            with self.assertRaises(SystemExit):
                amr.shell('fixture',amr.CHECK)
        self.assertIn('test ! -L "$x"',amr.CHECK)
        self.assertIn('test ! -e "$x"',amr.CHECK)
        self.assertIn('.amr-owner',amr.OWN)

    def test_local_only(self):
        profile={'server':'example.invalid','auth':'fixture'}
        keys=['fixture','a'*32,'b'*32]
        with self.assertRaises(ValueError):
            amr.config('0.0.0.0/0',profile,keys)
        for override in ({'tls':{'insecure':True}},{'http':{}},{'tun':{}}):
            with self.assertRaises(ValueError):
                amr.config('10.0.0.0/24',profile|override,keys)
        with self.assertRaises(ValueError):
            amr.config('10.0.0.0/24',profile,['bad"','a'*32,'b'*32])
        files=amr.config('10.0.0.0/24',profile,keys)
        self.assertEqual(json.loads(files['hy.json'])['socks5'],{'listen':'127.0.0.1:28081'})

    def test_private_transfer(self):
        with patch.object(amr.subprocess,'run') as call:
            call.return_value.returncode=0
            call.return_value.stdout=b'AMR_OK\n'
            amr.shell('test','cat > example',b'fixture-secret')
            self.assertNotIn('fixture-secret',str(call.call_args.args))
            self.assertEqual(call.call_args.kwargs['input'],b'fixture-secret')

if __name__=='__main__':
    unittest.main()
