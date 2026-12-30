import os, json, shutil, subprocess, sys, tempfile, hashlib, platform, errno, datetime
from pathlib import Path
import labels
from common import *

data = Path(os.getenv('XDG_DATA_HOME') or home/'.local/share')
props = data/'dolphin/view_properties/global'
attr = 'user.kde.fm.viewproperties#1'
xml = data/'kxmlgui5/dolphin/dolphinui.rc'
service = data/'kio/servicemenus/cove-colors.desktop'
helper = data/'cove-kde/labels.py'
keys = [('dolphinrc','General','GlobalViewProps','true'),
        ('dolphinrc','ColumnsMode','MinColumnWidth','265'),
        ('dolphinrc','ColumnsMode','IconSize','32'),
        ('dolphinrc','ColumnsMode','PreviewSize','32'),
        ('kxkbrc','Layout','ResetOldOptions','true'),
        ('kxkbrc','Layout','Options','')]
ctrl, shift, tab = 0x4000000, 0x2000000, 0x1000001
bindings = [('kwin','Walk Through Windows',ctrl+tab),
            ('kwin','Walk Through Windows (Reverse)',ctrl+shift+tab),
            ('kwin','Window Minimize',ctrl+ord('M')),
            ('org.kde.krunner.desktop','_launch',ctrl+32),
            ('org.kde.spectacle.desktop','FullScreenScreenShot',ctrl+shift+51),
            ('org.kde.spectacle.desktop','RectangularRegionScreenShot',ctrl+shift+52),
            ('org.kde.spectacle.desktop','_launch',ctrl+shift+53),
            ('org.kde.plasma-systemmonitor.desktop','_launch',ctrl+0x8000000+0x1000000),
            ('kwin','Overview',ctrl+shift+0x1000013)]
shortcuts = {'show_hidden_files':'Ctrl+Shift+.; Alt+.','go_up':'Ctrl+Up; Alt+Up','go_home':'Ctrl+Shift+H; Alt+Home',
             'go_back':'Ctrl+[; Backspace; Alt+Left','go_forward':'Ctrl+]; Alt+Right',
             'movetotrash':'Ctrl+Backspace; Del','editable_location':'Ctrl+Shift+G',
             'activate_next_tab':'Ctrl+Shift+]; Ctrl+PgDown',
             'activate_prev_tab':'Ctrl+Shift+[; Ctrl+PgUp'}
def accel(method,component,action,*args):
    return run('busctl','--user','call','org.kde.kglobalaccel','/kglobalaccel',
        'org.kde.KGlobalAccel',method,'asai' if args else 'as','4',component,action,'','',*args)
def get(component,action):
    return list(map(int,accel('shortcut',component,action).split()[2:]))
def set_bindings(values):
    for (component,action,_),codes in zip(bindings,values):
        accel('setForeignShortcut',component,action,str(len(codes)),*map(str,codes))
        if set(get(component,action)) != set(codes):
            raise RuntimeError('KDE did not accept '+action)
def write(values):
    for (file,group,key,_),v in zip(keys,values):
        run('kwriteconfig6','--file',file,'--group',group,'--key',key,
            *(['--delete'] if v=='__missing__' else [v]))
def glance():
    if shutil.which('kdeglance') and list(Path('/usr/lib64/qt6/plugins/kf6/overlayicon').glob('kdeglance_dolphinhook.so')):
        return
    if platform.machine()!='x86_64' or run('rpm','-E','%fedora')!='45':
        raise RuntimeError('Automatic KDEGlance installation requires Fedora 45 x86_64.')
    name='kdeglance-2.1.1-1.fc45.x86_64.rpm'
    url='https://github.com/AlexGraveler/KDEGlance/releases/download/v2.1.1/'+name
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/name
        subprocess.run(['curl','-fL','--proto','=https','--retry','2','-o',path,url],check=True)
        if hashlib.sha256(path.read_bytes()).hexdigest()!='40502468fb0187fab6e92b2e32e1f079c18946026d4e7a0f4b574ae87ae045c1':
            raise RuntimeError('KDEGlance checksum mismatch. Installation stopped.')
        subprocess.run(['pkexec','/usr/bin/dnf','install','-y',desktop_excludes,path],check=True)
        run('rpm','-q','kdeglance')
