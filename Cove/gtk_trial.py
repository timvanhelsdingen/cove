from pathlib import Path
import json,re,shutil,subprocess
from gi.repository import Gio
folder=Path(__file__).resolve().parent
if (folder/'common.py').is_file():
    from common import backup as original
else:
    original=folder
backup=original/'gtk-original'
prefs=Gio.Settings.new('org.gnome.desktop.wm.preferences')
key='button-layout'
layout='close,minimize,maximize:'
def css(v):
    start='\n/* Cove trial buttons */\n'
    prefix='headerbar button.titlebutton' if v==3 else 'windowcontrols button'
    for k,color in [('close','#ff5f57'),('minimize','#ffbd2e'),('maximize','#28c840')]:
        sel=prefix+'.'+k
        start+=sel+''' {
            background-image: none;
            background-color: '''+color+''';
            border: none; border-radius: 100%;
            min-width: 16px; min-height: 16px;
            padding: 0; margin: 0 4px; box-shadow: none;
            color: rgba(0,0,0,0.65);
        }
        '''+sel+''' image { opacity: 0; background: none; box-shadow: none; padding: 0; margin: 0; }
        '''+sel+''':hover image { opacity: 1; }
        '''
    return start+'/* End Cove trial buttons */\n'
def paths(v):
    root=Path.home()/'.config'/('gtk-%d.0'%v)
    return root/'gtk.css',root/'settings.ini'
def apply():
    backup.mkdir(mode=0o700)
    val=prefs.get_user_value(key)
    (backup/'value.json').write_text(json.dumps(val.unpack() if val is not None else None))
    for v in [3,4]:
        for f in paths(v):
            if f.exists(): shutil.copy2(f,backup/(str(v)+f.name))
    enable()

def enable():
    for v in [3,4]:
        f,ini=paths(v)
        f.parent.mkdir(parents=True,exist_ok=True)
        if not ini.exists(): ini.write_text('[Settings]\ngtk-decoration-layout='+layout+'\n')
        if not f.exists() or css(v) not in f.read_text():
            with f.open('a') as out:out.write(css(v))
        ini.write_text(re.sub(r'(?m)^gtk-decoration-layout=.*$', 'gtk-decoration-layout='+layout,ini.read_text()))
    prefs.set_string(key,layout)
    Gio.Settings.sync()
def undo():
    val=json.loads((backup/'value.json').read_text())
    if prefs.get_string(key)==layout:
        if val is None: prefs.reset(key)
        else: prefs.set_string(key,val)
        Gio.Settings.sync()
    for v in [3,4]:
        f,ini=paths(v)
        if f.exists():f.write_text(f.read_text().replace(css(v),''))
        if f.exists() and not (backup/(str(v)+f.name)).exists() and not f.read_bytes(): f.unlink()
        if not ini.exists():continue
        if not (backup/(str(v)+ini.name)).exists():
            if ini.read_text()=='[Settings]\ngtk-decoration-layout='+layout+'\n': ini.unlink()
            continue
        orig=(backup/(str(v)+ini.name)).read_text()
        old=re.search(r'(?m)^gtk-decoration-layout=.*$',orig)
        if old: ini.write_text(ini.read_text().replace('gtk-decoration-layout='+layout,old[0]))
if __name__=='__main__':apply()
