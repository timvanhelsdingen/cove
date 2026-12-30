from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Cove'))
import forcequit as fq


class BattleClientTest(unittest.TestCase):
    def setUp(self):
        self.p = Mock(pid=12345)
        self.p.name.return_value = 'CrBrowserMain'
        self.p.cmdline.return_value = [r'C:\Program Files (x86)\Battle.net\Battle.net.exe']
        self.p.environ.return_value = {'STEAM_COMPAT_DATA_PATH': fq.COMPAT}

    def test_generic_steam_window(self):
        with patch.object(fq.psutil, 'Process', return_value=self.p), patch.object(fq, 'allowed', return_value=True):
            rows = fq.group([(12345, '', 'steam_proton', False, 'win', 'Login')])
            self.assertEqual([r['name'] for r in rows.values()], ['Battle.net'])

    def test_ignore_unrelated_processes(self):
        for exe in ['Wow.exe', 'steam.exe', 'Agent.exe', '/usr/bin/bwrap']:
            self.p.cmdline.return_value = [exe, 'Battle.net Launcher.exe']
            self.assertFalse(fq.is_battle_client(self.p))

    def test_ignore_other_prefix(self):
        self.p.environ.return_value = {'STEAM_COMPAT_DATA_PATH': fq.COMPAT + '-other'}
        self.assertFalse(fq.is_battle_client(self.p))
