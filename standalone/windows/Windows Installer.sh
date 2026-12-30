#!/bin/bash
set -eu
cd -- "$(dirname -- "$0")"
if [[ $EUID -eq 0 ]]; then echo "Run without sudo."; exit 1; fi
if ! /usr/bin/python3 -c 'from PyQt6 import QtWidgets' 2>/dev/null; then
    kdialog --yesno "Install Fedora's Python Qt package for Windows Installer?" || exit 0
    pkexec /usr/bin/dnf install -y python3-pyqt6-base || exit 1
fi
exec /usr/bin/python3 -B "$PWD/windows.py" "$@"
