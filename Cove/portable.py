"""User-local import of already-built applications. Never run package hooks."""
import json,os,shutil,subprocess,tarfile,tempfile,uuid,re,stat
from pathlib import Path,PurePosixPath
from windows import apps,root
LIMIT=6*1024**3
def payload(src,out):
    with src.open('rb') as f:
        if f.read(8)!=b'!<arch>\n':raise ValueError('This is not a Debian package.')
        while hdr:=f.read(60):
            if len(hdr)!=60 or hdr[-2:]!=b'`\n':break
            n=int(hdr[48:58])
            if n<0 or f.tell()+n>src.stat().st_size:break
            if hdr[:16].strip().rstrip(b'/').startswith(b'data.tar'):
                if n>LIMIT:raise ValueError('This package exceeds the 6 GB import limit.')
                with out.open('xb') as dest:
                    while n:
                        chunk=f.read(min(n,1024**2))
                        if not chunk:raise ValueError('Incomplete Debian package.')
                        dest.write(chunk);n-=len(chunk)
                return
            f.seek(n+n%2,1)
    raise ValueError('No application files found in this Debian package.')
def unpack(src,where):
    dest=where/'files';dest.mkdir()
    deb=src.suffix.lower()=='.deb'
    if deb:
        payload(src,where/'data.tar');src=where/'data.tar'
    candidates=[];size=0;links=[]
    budget=min(LIMIT,shutil.disk_usage(where).free-512*1024**2)
    with tarfile.open(src,'r|*') as a:
        for i,m in enumerate(a):
            p=PurePosixPath(m.name)
            if p.is_absolute() or '..' in p.parts or len(p.parts)>64:raise ValueError('Unsafe archive path. Import stopped.')
            if i>=60000 or m.size<0:raise ValueError('Archive exceeds the import limits.')
            if not p.parts:continue
            if deb and p.parts[0] not in ('opt','usr','lib','lib64','bin'):continue
            if m.issym():
                links.append((p,m.linkname));continue
            if m.isdir():continue
            if not m.isfile():continue
            size+=m.size
            if size>budget:raise ValueError('Not enough free space or more than 6 GB unpacked.')
            file=dest/p
            file.parent.mkdir(parents=True,exist_ok=True)
            with a.extractfile(m) as body,file.open('xb') as out:
                head=body.read(24);out.write(head);shutil.copyfileobj(body,out,1024**2)
            elf=head.startswith(b'\x7fELF') and head[18:20] in (b'\x3e\x00',b'\x03\x00')
            script=head.startswith(b'#!')
            if (m.mode&0o111) or elf or script:file.chmod(0o700)
            name=p.name.lower()
            if not (elf or script) or '.so' in name or name.startswith(('uninstall','setup.','install.','postinst','preinst','chrome-sandbox','chrome_crashpad','update.')):continue
            score=(30 if 'bin' in p.parts else 0)+(20 if name==p.parent.name.lower() else 0)+(10 if elf else 0)-len(p.parts)
            candidates.append((-score,str(p)))
    for p,target in links:
        if not target or target.startswith('/'):continue
        link=dest/p
        try:
            if not (link.parent/target).resolve().is_relative_to(dest):continue
            if not link.parent.resolve().is_relative_to(dest):continue
            link.parent.mkdir(parents=True,exist_ok=True)
            link.symlink_to(target)
        except (OSError,RuntimeError):continue
    if deb:src.unlink()
    return [p for _,p in sorted(candidates)]
def publish(where,rel,label):
    label=' '.join(label.split()).replace('\\','').strip()
    if not label:raise ValueError('Choose an app name.')
    exe=where/'files'/rel
    if not exe.resolve().is_relative_to((where/'files').resolve()) or not exe.is_file():raise ValueError('Invalid app location.')
    key=uuid.uuid4().hex;target=root/key;apps.mkdir(parents=True,exist_ok=True)
    if any(c in str(target) for c in '"$%\\\n`'):raise ValueError('Use a standard home directory.')
    (where/'entry.json').write_text(json.dumps(rel))
    (where/'start.py').write_text("""import json,os
from pathlib import Path
here=Path(__file__).resolve().parent
app=here/'files'/json.loads((here/'entry.json').read_text())
os.chdir(app.parent)
os.execv(str(app),[str(app)])
""")
    desktop=apps/f'org.cove.app.{key}.desktop'
    where.rename(target)
    try:desktop.write_text(f'[Desktop Entry]\nType=Application\nName={label}\nIcon=application-x-executable\nExec=/usr/bin/python3 -I "{target}/start.py"\nCategories=Utility;\nStartupNotify=false\n')
    except Exception:target.rename(where);raise
    return key
def checks(fix=False):
    found=0;broken=0
    for folder in root.glob('*'):
        if not re.fullmatch('[0-9a-f]{32}',folder.name) or folder.is_symlink():continue
        item=folder/'program.AppImage'
        try:
            if (folder/'entry.json').is_file():item=folder/'files'/json.loads((folder/'entry.json').read_text())
            elif not item.exists() and (folder/'path.json').is_file():
                if not Path(json.loads((folder/'path.json').read_text())).is_file():broken+=1
                continue
            if not item.resolve().is_relative_to(folder) or not item.is_file() or item.is_symlink():broken+=1;continue
            meta=item.stat()
            if not meta.st_mode&stat.S_IXUSR:
                found+=1
                if fix and meta.st_nlink==1:item.chmod(0o700)
        except (ValueError,OSError,TypeError):broken+=1
    return found,broken
