from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Cove'))
import games

CMD = ['flatpak', 'run', 'net.lutris.Lutris']


class BattleNetTest(unittest.TestCase):
    def test_wait_for_first_run(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(games, 'home', Path(tmp)), \
                patch.object(games.subprocess, 'run', return_value=Mock(returncode=1)), \
                patch.object(games.subprocess, 'Popen') as start, \
                patch.object(games.shutil, 'which', return_value=None):
            path = Path(tmp)/'.var/app/net.lutris.Lutris/data/lutris/runtime/umu/umu-run'

            def finish_download(_):
                path.parent.mkdir(parents=True)
                path.touch(mode=0o700)

            with patch.object(games.time, 'sleep', side_effect=finish_download):
                self.assertTrue(games.ensure_flatpak_umu(CMD))
                self.assertTrue(games.ensure_flatpak_umu(CMD))
                start.assert_called_once_with(CMD, start_new_session=True)

    def test_no_setup_when_umu_missing(self):
        with patch.object(games.shutil, 'which', return_value=None), \
                patch.object(games, 'run', return_value='[]'), \
                patch.object(games, 'ensure_flatpak_umu', return_value=False), \
                patch.object(games.subprocess, 'run') as invoke:
            games.launch()
            self.assertEqual(invoke.call_count, 1)
            self.assertEqual(invoke.call_args.args[0][0], 'kdialog')

    def test_installed_game_launches_directly(self):
        with patch.object(games.shutil, 'which', return_value=None), \
                patch.object(games, 'run', return_value='[{"slug":"battlenet"}]'), \
                patch.object(games, 'ensure_flatpak_umu') as init, \
                patch.object(games.subprocess, 'run') as invoke:
            games.launch(auto=True)
            games.launch()
            init.assert_not_called()
            invoke.assert_called_once_with([*CMD, 'lutris:rungame/battlenet'], check=True)

    def test_preserve_direct_shortcut_only_when_present(self):
        import engine
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            shortcut = home/'org.cove.battlenet.desktop'
            launcher = home/'.local/bin/battlenet-proton'
            with patch.multiple(engine, home=home, battle=shortcut):
                shortcut.write_text(f'[Desktop Entry]\nExec={launcher}\n')
                self.assertFalse(engine.direct_battle_launcher())
                launcher.parent.mkdir(parents=True)
                launcher.touch(mode=0o700)
                self.assertTrue(engine.direct_battle_launcher())
                shortcut.write_text('Exec=lutris\n')
                self.assertFalse(engine.direct_battle_launcher())
