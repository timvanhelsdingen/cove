"""Dolphin service menu for local files and folders."""
import errno, os, subprocess, sys
from pathlib import Path
colors = dict(zip('red orange yellow green blue purple brown'.split(),'🔴🟠🟡🟢🔵🟣🟤'))
attr = 'user.xdg.tags'
def label(color):
    return colors[color]+' '+color.title()
def mark(path,color):
    try:
        raw = os.getxattr(path,attr,follow_symlinks=False)
    except OSError as e:
        if e.errno != errno.ENODATA:
            raise
        raw = b''
    tags = [s for s in raw.decode().split(',') if s and s not in map(label,colors)]
    if color!='clear':
        tags.append(label(color))
    value = ','.join(tags).encode()
    if value != raw:
        if value:
            os.setxattr(path,attr,value,follow_symlinks=False)
        else:
            os.removexattr(path,attr,follow_symlinks=False)
def menu(script):
    path = str(script)
    if any(c in path for c in '%"\\`$\n'):
        raise ValueError('Unsupported special character in user data path.')
    entries = [*colors,'clear']
    s = '[Desktop Entry]\nType=Service\nMimeType=application/octet-stream;inode/directory;\nX-KDE-Protocol=file\nX-KDE-Submenu=Color Label\nActions='+';'.join(entries)+';\n'
    for k in entries:
        s += '\n[Desktop Action '+k+']\nName='+('Clear Color' if k=='clear' else label(k))+'\nExec=/usr/bin/python3 "'+path+'" '+k+' %F\n'
    return s
if __name__=='__main__':
    failed=[]
    changed=[]
    for p in sys.argv[2:]:
        try:
            mark(p,sys.argv[1])
            changed.append(Path(p).absolute().as_uri())
        except (OSError,UnicodeError) as e:
            failed.append(Path(p).name+' — '+str(e))
    for i in range(0,len(changed),100):
        batch=changed[i:i+100]
        subprocess.run(['busctl','--user','emit','/KDirNotify','org.kde.KDirNotify','FilesChanged','as',str(len(batch)),*batch],check=False)
    if failed:
        subprocess.run(['kdialog','--error','Could not update these labels:\n'+'\n'.join(failed[:10])])
        sys.exit(1)
