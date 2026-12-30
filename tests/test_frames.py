from pathlib import Path
import os, re, sys, tempfile, unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Cove'))
import common, controls, gtk_trial


class FrameRules(unittest.TestCase):
    def test_normal_apps_and_battle_only_for_proton(self):
        def match(cls,title=''):
            return bool(re.match(common.APP_CLASS,cls,re.I) or
                        (re.match(common.BATTLE_CLASS,cls,re.I) and re.search(common.BATTLE_TITLE,title,re.I)))
        for cls in ('steam','brave-browser','com.discordapp.Discord','org.kde.dolphin','example-app'):
            self.assertTrue(match(cls))
        self.assertTrue(match('steam_proton','Blizzard Battle.net'))
        for cls in ('steam_proton','steam_app_123','gamescope','Wow.exe','plasmashell'):
            self.assertFalse(match(cls,'World of Warcraft'))

    def test_battle_identity_requires_launcher_and_matching_window(self):
        self.assertFalse(any(k.startswith('desktopfile') for _,_,k,_ in common.frame_rules()))
        rules=[(g,k,v) for _,g,k,v in common.frame_rules(True) if k.startswith('desktopfile')]
        self.assertEqual(rules,[('cove-battle-frames','desktopfile','org.cove.battlenet'),
                                ('cove-battle-frames','desktopfilerule','2')])

    def test_manager_toggles_both_without_losing_other_rules(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,XDG_CONFIG_HOME=tmp), patch.object(gtk_trial,'original',Path(tmp)):
            path=Path(tmp)/'kwinrulesrc'
            text='[General]\nOrder=cove-battle-frames,cove-app-frames,other\n\n[other]\nDescription=Keep me\n'
            for group in common.FRAME_GROUPS:
                text+='\n['+group+']\n'
                text+=''.join(k+'='+v+'\n' for _,g,k,v in common.frame_rules() if g==group)
            path.write_text(text)
            for _ in range(2):
                self.assertTrue(controls.set_frames(False))
                self.assertIn('Order=other\n',path.read_text())
                self.assertNotIn('[cove-',path.read_text())
                self.assertTrue(controls.set_frames(True))
                self.assertIn('Order=cove-battle-frames,cove-app-frames,other\n',path.read_text())
                self.assertIn('Description=Keep me',path.read_text())
                self.assertEqual(path.read_text().count('decorationpolicy=server'),2)
