import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Cove'))
import engine as E
import games


class UpdateTest(unittest.TestCase):
    def test_upgrade_twice_and_restore_mouse_on_reused_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            old=['1','2','usb','true']
            current=['0','0','bluetooth','false']
            info=dict(options=dict(natural=True,frames=True,apps=['Battle.net']),
                      prefs=[['kwinrulesrc','General','Order','custom','cove-app-frames,custom']],
                      devices={'event8':old},made=[])
            with patch.multiple(E,backup=root,graphite=root/'graphite',mark=root/'mark',
                                devices=Mock(return_value={'event8':current}),read=Mock(return_value=E.missing),
                                run=Mock()):
                E.update_snapshot(info)
                E.scrolling(info)
                self.assertEqual(E.run.call_args.args[-1],'true')
                E.devices.return_value={'event11':current[:3]+['true']}
                first=E.db()
                E.update_snapshot(info)
                self.assertEqual(E.db(),first)
                self.assertEqual(len(info['devices']),2)
                self.assertEqual(info['devices']['event8'],old)
                self.assertEqual(info['prefs'][0][3],'custom')
                self.assertIn('cove-battle-frames',info['prefs'][0][4])
                self.assertIn(str(E.graphite),info['made'])
                self.assertTrue(any(row[2]=='desktopfile' for row in info['prefs']))
                E.scrolling(E.db(),undo=True)
                self.assertEqual(E.run.call_args.args[-1],'false')

    def test_keep_existing_files_and_opt_outs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'mark').touch()
            (root/'graphite').mkdir()
            info=dict(options=dict(natural=False,frames=False),prefs=[],devices={},made=[])
            with patch.multiple(E,backup=root,graphite=root/'graphite',mark=root/'mark',devices=Mock()):
                E.update_snapshot(info)
                E.devices.assert_not_called()
                self.assertEqual(info['made'],[])
                self.assertEqual(info['prefs'],[])

    def test_proton_opt_in_and_install(self):
        self.assertFalse(games.use_proton(dict(apps=['Battle.net','Steam'])))
        self.assertFalse(games.use_proton(dict(proton=True,apps=['Battle.net'])))
        self.assertTrue(games.use_proton(dict(proton=True,apps=['Steam','Battle.net'])))
        with tempfile.TemporaryDirectory() as tmp, patch.object(games,'home',Path(tmp)), patch.object(games.subprocess,'run') as run:
            data=Path(tmp)/'.var/app/com.valvesoftware.Steam'
            root=data/'.local/share/Steam/steamapps'
            tool=root/'common/Proton - Experimental/proton'
            tool.parent.mkdir(parents=True)
            tool.touch()
            src=Path(tmp)/"Blizzard's installer.exe"
            src.write_bytes(b'fixture')
            run.return_value=Mock(returncode=0,stdout=str(src)+'\n')
            games.launch_proton()
            self.assertEqual((data/'data/Cove-Battle.net-Setup.exe').read_bytes(),b'fixture')
            self.assertEqual(run.call_args.args[0][:4],['flatpak','run','--command=sh','com.valvesoftware.Steam'])
            self.assertNotIn(str(src),run.call_args.args[0][-1])
            conf=next(root.rglob('Battle.net.config'))
            self.assertEqual(json.loads(conf.read_text())['Client']['HardwareAcceleration'],'false')
            conf.write_text('existing client')
            games.prepare_client(root/'compatdata/4242424242')
            self.assertEqual(conf.read_text(),'existing client')
