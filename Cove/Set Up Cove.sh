#!/bin/bash
set -eu
cd -- "$(dirname -- "$0")"
if [[ $EUID -eq 0 ]]; then echo "Run inside your Plasma session without sudo."; exit 1; fi
if ! rpm -q aurorae >/dev/null || ! /usr/bin/python3 -c 'from PyQt6 import QtWidgets;from gi.repository import Gio;import psutil' 2>/dev/null; then
    kdialog --yesno "Install Fedora's window decorations and Python interface components to open Cove Setup?" || exit 0
    pkexec /usr/bin/dnf install -y python3-pyqt6-base python3-gobject python3-psutil aurorae || { kdialog --error "Fedora could not install the setup interface. Check your network and try again."; exit 1; }
fi
if [[ ${1:-} == welcome ]]; then
    for i in {1..60};do systemctl --user is-active --quiet plasma-plasmashell.service && break; sleep 1; done
    sleep 5
fi
exec /usr/bin/python3 -B "$PWD/setup.py" "$@"
