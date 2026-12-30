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

