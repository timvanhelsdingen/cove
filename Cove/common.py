#!/usr/bin/env python3
"""Cove for Fedora KDE Plasma 6. Run from Konsole as the desktop user."""
import json, os, shutil, subprocess, sys, time
from pathlib import Path

os.umask(0o077)
base = Path(__file__).resolve().parent
home = Path.home()
config = Path(os.getenv('XDG_CONFIG_HOME') or home/'.config')
state = Path(os.getenv('XDG_STATE_HOME') or home/'.local/state')/'cove-desktop'
backup = state/'original'
files = ['plasma-org.kde.plasma.desktop-appletsrc','plasmashellrc']
buttons = ['ButtonsOnLeft','ButtonsOnRight']
unit = 'plasma-plasmashell.service'

def run(*cmd):
    return subprocess.check_output(cmd, text=True, timeout=55).strip()

def shell(script):
    return run('gdbus','call','--session','--dest','org.kde.plasmashell',
               '--object-path','/PlasmaShell','--method','org.kde.PlasmaShell.evaluateScript',script)


# Keep optional installs from independently changing the libraries needed by Plasma.
desktop_excludes = '--exclude=kf6-kio*,kf6-kcoreaddons*,plasma-workspace*'

def check_plasma_libraries():
    """Resolve the installed shell's symbols without replacing the active shell."""
    try:
        result = subprocess.run(
            ['/usr/bin/plasmashell', '--version'],
            env=dict(os.environ, LD_BIND_NOW='1', QT_QPA_PLATFORM='offscreen'),
            capture_output=True, text=True, errors='replace', timeout=15, check=True)
        if 'plasmashell' not in result.stdout.lower():
            raise ValueError('Unexpected Plasma version response')
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        detail = getattr(exc, 'stderr', None) or str(exc)
        raise RuntimeError(
            'Cove paused because KDE did not pass its startup check. Stay signed in. '
            'Open Konsole and run sudo dnf upgrade --refresh. Restart only after '
            'the update succeeds, then reopen Cove Setup.\n\n' + str(detail)[-600:]
        ) from exc

if __name__ == '__main__' and sys.argv[1:] == ['--check-plasma']:
    try:
        check_plasma_libraries()
    except RuntimeError as error:
        sys.exit(str(error))

# KWin normal windows only. Proton shares one class across launchers and games.
APP_CLASS = r'^(?!(?:steam_proton|steam_app_.*|gamescope|plasmashell|org[.]kde[.]plasmashell|kwin_wayland|wine|.*[.]exe)$).+'
BATTLE_CLASS = r'^(steam_proton|battle[.]net[.]exe|battle[.]net)$'
BATTLE_TITLE = r'battle[.]net'
FRAME_GROUPS = ('cove-battle-frames', 'cove-app-frames')

def frame_rules(battle_launcher=False):
    for name, description, pattern in zip(FRAME_GROUPS, ('Battle.net','desktop'), (BATTLE_CLASS,APP_CLASS)):
        values = dict(Description='Cove '+description+' title bars', types='1',
                      wmclass='(?i)'+pattern, wmclassmatch='3',
                      decorationpolicy='server', decorationpolicyrule='2')
        if name == FRAME_GROUPS[0]:
            values.update(title='(?i)'+BATTLE_TITLE,titlematch='3')
            if battle_launcher:
                values.update(desktopfile='org.cove.battlenet',desktopfilerule='2')
        for key, value in values.items():
            yield ('kwinrulesrc',name,key,value)
