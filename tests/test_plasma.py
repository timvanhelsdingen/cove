"""Simulate session and panel state without changing the running desktop."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, call, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Cove'))
import engine as E


class PlasmaTest(unittest.TestCase):
    def test_existing_shell(self):
        with patch.object(E, 'run', return_value='active') as run:
            E.ensure_plasma()
            self.assertEqual(run.call_count, 1)

    def test_start_limit_after_stop(self):
        failure = subprocess.CalledProcessError(1, 'systemctl')
        with patch.object(E, 'run', side_effect=[
                'inactive', failure, 'failed', 'start-limit-hit', '', '']) as run:
            E.ensure_plasma()
            self.assertEqual(run.call_args_list[-2:], [
                call('systemctl', '--user', 'reset-failed', E.unit),
                call('systemctl', '--user', 'start', E.unit)])

    def test_other_failures_do_not_loop(self):
        failure = subprocess.CalledProcessError(1, 'systemctl')
        with patch.object(E, 'run', side_effect=['inactive', failure, 'failed', 'exit-code']):
            with self.assertRaisesRegex(RuntimeError, 'restart the PC'):
                E.ensure_plasma()

    def test_live_panels(self):
        with patch.object(E, 'shell', side_effect=['Cove-applied', '', 'verified']), \
             patch.object(E, 'run', side_effect=AssertionError('unexpected command')), \
             patch.object(E, 'exists', return_value=False), patch.object(E, 'brave', return_value=None), \
             patch.object(E.time, 'sleep'):
            E.panels({'options': {'mode': 'keep'}})

    def test_failure_messages(self):
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
                E, state=Path(tmp), check_plasma_libraries=Mock(), prepare=Mock(), report=Mock(), downloads=Mock(),
                db=Mock(return_value={}), update_snapshot=Mock(), install_files=Mock(side_effect=RuntimeError('first error')),
                restore=Mock(side_effect=RuntimeError('second error'))):
            with self.assertRaises(RuntimeError) as err:
                E.apply({}, repair=True)
            self.assertIn('first error', str(err.exception))
            self.assertIn('second error', str(err.exception))

    def test_missing_symbol(self):
        failure = subprocess.CalledProcessError(
            127, 'plasmashell', stderr='libKF6KIOWidgets.so.6: undefined symbol: KFormat')
        with patch.object(subprocess, 'run', side_effect=failure) as probe:
            with self.assertRaisesRegex(RuntimeError, 'undefined symbol'):
                E.check_plasma_libraries()
            self.assertEqual(probe.call_args.args[0], ['/usr/bin/plasmashell', '--version'])
            self.assertEqual(probe.call_args.kwargs['env']['LD_BIND_NOW'], '1')

    def test_broken_libraries_leave_desktop_untouched(self):
        for repair in (False, True):
            with tempfile.TemporaryDirectory() as tmp, patch.multiple(
                    E, prepare=Mock(), report=Mock(), downloads=Mock(return_value=[]),
                    root=Path(tmp)/'root', override=Path(tmp)/'shell', theme=Path(tmp)/'theme',
                    lights=Path(tmp)/'lights', check_plasma_libraries=Mock(side_effect=RuntimeError('mismatch')),
                    snapshot=Mock(), install_files=Mock(), restore=Mock()), patch.object(E.e, 'xml', Path(tmp)/'xml'):
                with self.assertRaisesRegex(RuntimeError, 'mismatch'):
                    E.apply({}, repair=repair)
                E.snapshot.assert_not_called()
                E.install_files.assert_not_called()
                E.restore.assert_not_called()

    def test_restore_does_not_stop_broken_shell(self):
        with patch.object(E, 'check_plasma_libraries', side_effect=RuntimeError('mismatch')), patch.object(E, 'run') as run:
            with self.assertRaisesRegex(RuntimeError, 'mismatch'):
                E.restore()
            run.assert_not_called()

    def test_repair_after_interrupted_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            saved = state/'original/gtk-original/value.json'
            saved.parent.mkdir(parents=True)
            saved.write_text('null')
            paused = state/'pause-places'
            paused.touch()
            gtk = Mock()
            with patch.dict(sys.modules, gtk_trial=gtk), patch.multiple(
                    E, state=state, backup=state/'original', root=state/'missing',
                    prepare=Mock(), report=Mock(), downloads=Mock(return_value=[]),
                    db=Mock(return_value={}), update_snapshot=Mock(), check_plasma_libraries=Mock(),
                    install_files=Mock(side_effect=lambda info: self.assertFalse(paused.exists())),
                    autostart=state/'autostart', keyboard=Mock(), panels=Mock(), restore=Mock()):
                E.apply({'gtk': True, 'natural': False}, repair=True)
                gtk.enable.assert_called_once()
                self.assertEqual(saved.read_text(), 'null')
                E.restore.assert_not_called()
