"""One searchable folder of app launchers, refreshed from the XDG desktop menu."""
import json,os,uuid,hashlib,subprocess,re,shutil,tempfile,sys
from pathlib import Path
from xml.etree import ElementTree as ET
from html import escape
import gi
gi.require_version('Gio','2.0')
from gi.repository import Gio
home=Path.home()
data=Path(os.environ.get('XDG_DATA_HOME') or home/'.local/share')
places=data/'user-places.xbel'
folder=home/'Applications/All Apps'
state=data/'cove-places'
manifest=state/'files.json'
marker='cove-applications-1'
def digest(path):
    if path.is_symlink() or not path.is_file():return ''
    return hashlib.sha256(path.read_bytes()).hexdigest()
def atomic(path,content,mode):
    if path.is_symlink():raise ValueError('Unexpected symbolic link')
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:
        out.write(content);os.fchmod(out.fileno(),mode)
    os.replace(out.name,path)
def bookmark(remove=False):
    if not places.exists():return False
    old=places.read_bytes();txt=old.decode()
    tree=ET.fromstring(old)
    uri=folder.as_uri()
    if not remove:
        if any(b.get('href')==uri for b in tree.iter('bookmark')):return True
        if 'xmlns:bookmark=' not in txt:return False
        insert=txt.find('<bookmark ')
        if insert<0:insert=txt.rfind('</xbel>')
        if insert<0:return False
        node=f"""<bookmark href="{escape(uri,quote=True)}">
  <title>Applications</title>
  <info>
   <metadata owner="http://freedesktop.org"><bookmark:icon name="applications-all"/></metadata>
   <metadata owner="http://www.kde.org"><ID>{marker}</ID></metadata>
  </info>
 </bookmark>
 """
        txt=txt[:insert]+node+txt[insert:]
    else:
        txt=re.sub(r'<bookmark\s[^>]*>(?:(?!</bookmark>).)*?</bookmark>',lambda m:'' if '<ID>'+marker+'</ID>' in m[0] and uri in m[0] else m[0],txt,flags=re.S)
    ET.fromstring(txt)
    if old!=places.read_bytes():return False
    if txt.encode()!=old:atomic(places,txt.encode(),places.stat().st_mode&0o777)
    return True
def sync(remove=False):
    import fcntl
    if remove and not manifest.exists():return
    if not remove and (Path(__file__).parent.parent/'pause-places').exists():return
    state.mkdir(parents=True,exist_ok=True)
    guard=(state/'lock').open('a');fcntl.flock(guard,fcntl.LOCK_EX)
    files=json.loads(manifest.read_text()) if manifest.exists() else {}
    if folder.is_symlink() or (folder.exists() and not manifest.exists()):raise ValueError('All Apps folder already exists')
    if not remove:folder.mkdir(parents=True,exist_ok=True)
    wanted={}
    if not remove:
        for app in sorted(Gio.AppInfo.get_all(),key=lambda a:a.get_id() or ''):
            if app.get_id()=='org.cove.allapps.desktop' or not app.should_show() or not app.get_id() or not hasattr(app,'get_filename'):continue
            src=app.get_filename()
            if not src or any(c in src for c in '"$%\\\n`'):continue
            name=' '.join(app.get_name().replace('/','∕').replace('\\','').split()).strip('. ')[:70]
            if not name:continue
            icon=' '.join((app.get_string('Icon') or 'application-x-executable').splitlines())
            path=name+'.desktop';n=1
            while path in wanted:
                n+=1;path=f'{name} ({n}).desktop'
            wanted[path]=f'[Desktop Entry]\nType=Application\nName={name}\nIcon={icon}\nExec=/usr/bin/gio launch "{src}"\nStartupNotify=false\n'.encode()
        wanted['.directory']=b'[Desktop Entry]\nIcon=applications-all\n'
    fresh={}
    for name in set(files)|set(wanted):
        if Path(name).name!=name:continue
        path=folder/name
        if path.is_symlink() or (path.exists() and digest(path)!=files.get(name)):continue
        if name not in wanted:
            if path.exists():path.unlink()
        else:
            fresh[name]=hashlib.sha256(wanted[name]).hexdigest()
            if files.get(name)!=fresh[name] or not path.exists():atomic(path,wanted[name],0o600 if name=='.directory' else 0o700)
    atomic(manifest,json.dumps(fresh).encode(),0o600)
    if remove:
        try:folder.rmdir()
        except OSError:pass
    if not (state/'place-added').exists() or remove:
        if bookmark(remove) and not remove:(state/'place-added').touch()
        if remove:(state/'place-added').unlink(missing_ok=True)
    return len(fresh)-int('.directory' in fresh)
if __name__=='__main__':print(sync('--remove' in sys.argv))
