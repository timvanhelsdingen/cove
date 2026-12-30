#!/bin/bash
set -eu
cd -- "$(dirname -- "$0")"
if [[ $EUID -eq 0 ]]; then echo "Run inside your Plasma session without sudo."; exit 1; fi
check_desktop() {
    if ! detail=$(/usr/bin/python3 -I -B "$PWD/common.py" --check-plasma 2>&1); then
        printf '%s\n' "$detail" >&2
        kdialog --title "Cove Setup" --error "$detail" || exit 1
        exit 0
    fi
}
check_desktop
if ! rpm -q aurorae >/dev/null || ! /usr/bin/python3 -c 'from PyQt6 import QtWidgets;from gi.repository import Gio;import psutil' 2>/dev/null; then
    kdialog --yesno "Install Fedora's window decorations and Python interface components to open Cove Setup?" || exit 0
    pkexec /usr/bin/dnf install -y --exclude='kf6-kio*,kf6-kcoreaddons*,plasma-workspace*' python3-pyqt6-base python3-gobject python3-psutil aurorae || { kdialog --error "Fedora could not install the setup interface. Update Fedora fully in Discover and restart before retrying."; exit 1; }
    check_desktop
fi
if [[ ${1:-} == welcome ]]; then
    for i in {1..60};do systemctl --user is-active --quiet plasma-plasmashell.service && break; sleep 1; done
    sleep 5
fi
exec /usr/bin/python3 -B "$PWD/setup.py" "$@"
