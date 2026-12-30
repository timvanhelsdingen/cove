#!/bin/bash
set -eu
cd -- "$(dirname -- "$0")"
if [[ $EUID -eq 0 ]]; then echo "Run without sudo."; exit 1;fi
if ! /usr/bin/python3 -c 'from PyQt6 import QtWidgets' 2>/dev/null;then
    kdialog --yesno "Install the Qt interface from Fedora?" || exit 0
    pkexec /usr/bin/dnf install -y python3-pyqt6-base || exit 1
fi
/usr/bin/python3 -B - <<'PY'
from pathlib import Path
import os,shutil,subprocess
os.umask(0o077)
data=Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')
dest=data/'cove-installer'
entry=data/'applications/org.cove.installer.desktop'
if any(c in str(dest) for c in '"$%\\\n`'):raise SystemExit('Use a regular Fedora home directory.')
if entry.exists() and str(dest/'installer.py') not in entry.read_text():
    subprocess.run(['kdialog','--msgbox','Cove Installer already has a menu entry. Open it from the application menu.'])
    raise SystemExit(1)
if dest.exists() and not (dest/'.cove-installer').is_file():raise SystemExit('Existing unrecognized folder.')
dest.mkdir(parents=True,exist_ok=True)
(dest/'.cove-installer').touch()
entry.parent.mkdir(parents=True,exist_ok=True)
for f in ('installer.py','portable.py','windows.py','Cove.svg'):
    shutil.copyfile(f,dest/f)
entry.write_text(Path('installer.desktop.in').read_text().replace('{program}',str(dest)))
PY
kbuildsycoca6 >/dev/null 2>&1 || true
if [[ ${1:-} != --no-launch ]];then exec /usr/bin/python3 -B "${XDG_DATA_HOME:-$HOME/.local/share}/cove-installer/installer.py";fi
