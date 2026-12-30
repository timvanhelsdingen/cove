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
                E, state=Path(tmp), prepare=Mock(), report=Mock(), downloads=Mock(),
                db=Mock(return_value={}), install_files=Mock(side_effect=RuntimeError('first error')),
                restore=Mock(side_effect=RuntimeError('second error'))):
            with self.assertRaises(RuntimeError) as err:
                E.apply({}, repair=True)
            self.assertIn('first error', str(err.exception))
            self.assertIn('second error', str(err.exception))
