from common import *
import extras as e, games, labels, re, hashlib, errno, tempfile, platform, fcntl
from pathlib import Path
data=e.data
root=data/'cove-kde'
program=state/'app'
shellbase=Path('/usr/share/plasma/shells/org.kde.plasma.desktop')
override=data/'plasma/shells/org.kde.plasma.desktop'
graphite=data/'icons/CoveGraphite'
mark=data/'icons/hicolor/scalable/apps/cove-arch.svg'
battle_mark=mark.with_name('battlenet-proton.svg')
whiteicons=data/'icons/CoveWhiteSur'
roundicons=data/'icons/CoveRound'
theme=data/'plasma/desktoptheme/CoveGlass'
lighttheme=theme.with_name('CoveGlassLight')
lights=data/'aurorae/themes/CoveLights'
apps=data/'applications'
launcher=apps/'org.kde.dolphin.desktop'
drop=config/'systemd/user/plasma-dolphin.service.d/80-cove.conf'
switch=apps/'org.cove.keyboard.desktop'
battle=apps/'org.cove.battlenet.desktop'
picker=apps/'org.cove.installer.desktop'
allApps=apps/'org.cove.allapps.desktop'
quitEntry=apps/'force-quit-tray.desktop'
quitStart=config/'autostart/force-quit-tray.desktop'
manage=apps/'org.cove.settings.desktop'
autostart=config/'autostart/org.cove.welcome.desktop'
packages={'Brave':'com.brave.Browser','Steam':'com.valvesoftware.Steam','Discord':'com.discordapp.Discord','Battle.net':'net.lutris.Lutris','Heroic':'com.heroicgameslauncher.hgl','Krita':'org.kde.krita','Blender':'org.blender.Blender','VLC':'org.videolan.VLC','Spotify':'com.spotify.Client','LibreOffice':'org.libreoffice.LibreOffice','Pika Backup':'org.gnome.World.PikaBackup'}
report=print
missing='__missing__'
def check(ok,msg):
    if not ok: raise RuntimeError(msg)
def read(file,section,key):
    return run('kreadconfig6','--file',file,'--group',section,'--key',key,'--default',missing)
def put(file,section,key,v):
    run('kwriteconfig6','--file',file,'--group',section,'--key',key,*(['--delete'] if v==missing else [v]))
def refresh():
    run('gdbus','call','--session','-d','org.kde.KWin','-o','/KWin','-m','org.kde.KWin.reconfigure')
    run('busctl','--user','emit','/Layouts','org.kde.keyboard','reloadConfig')
def db():
    return json.loads((backup/'settings.json').read_text())
def settings(o):
    k='org.kde.kdecoration2'
    a=e.keys[:4]+[('dolphinrc','ColumnsMode','DynamicColumnWidth','false'),('dolphinrc','General','ShowSelectionToggle','false'),
        ('dolphinrc','General','ShowStatusBar','Disabled'),('kwinrc',k,'ButtonsOnLeft','XIA'),('kwinrc',k,'ButtonsOnRight',''),
        ('kwinrc',k,'library','org.kde.kwin.aurorae'),('kwinrc',k,'theme','__aurorae__svg__CoveLights'),
        ('kwinrc','TabBox','LayoutName','big_icons'),('kwinrc','Plugins','blurEnabled','true'),
        ('kwinrc','Plugins','magiclampEnabled','true'),('kwinrc','Plugins','squashEnabled','false'),
        ('plasmarc','Theme','name','CoveGlass'),('spectaclerc','General','autoSaveImage','true'),
        ('spectaclerc','ImageSave','imageSaveLocation',Path(run('xdg-user-dir','DESKTOP') or home/'Desktop').as_uri())]
    if o['updates']: a.append(('PlasmaDiscoverUpdates','Global','UseUnattendedUpdates','true'))
    if o['frames']:
        order=read('kwinrulesrc','General','Order')
        a.extend(frame_rules(battle_launcher='Battle.net' in o.get('apps',[]) or direct_battle_launcher()))
        others=[x for x in order.split(',') if x and x!=missing and x not in FRAME_GROUPS]
        a.append(('kwinrulesrc','General','Order',','.join([*FRAME_GROUPS,*others])))
    return a
def keyboard(game,info):
    opt=info['options']['mode']
    if opt=='keep':return
    old=info['keyboard']
    opts=[] if old[1] in (missing,'') else old[1].split(',')
    opts+=['ctrl:swap_lwin_lctl','ctrl:swap_rwin_rctl'] if opt=='mac' else ['ctrl:swap_lalt_lctl']
    for (f,g,k,_),v in zip(e.keys[-2:],old if game else ['true',','.join(dict.fromkeys(opts))]):
        put(f,g,k,v)
    for (component,action,key),prior in zip(e.bindings,info['shortcuts']):
        if not prior:continue
        codes=prior if game else list(dict.fromkeys([key]+prior))
        if not game and key not in prior and not e.run('busctl','--user','call','org.kde.kglobalaccel','/kglobalaccel','org.kde.KGlobalAccel','getGlobalShortcutsByKey','i',str(key)).endswith(' 0'):
            if key not in e.get(component,action):
                report('Kept an existing shortcut instead of overriding it for '+action)
                continue
        e.accel('setForeignShortcut',component,action,str(len(codes)),*map(str,codes))
        if set(e.get(component,action))!=set(codes): report('Check shortcut in System Settings: '+action)
    refresh()
    (state/'keyboard').write_text('game' if game else 'mac')
def devices():
    items={}
    for path in re.findall(r'/org/kde/KWin/InputDevice/event\d+',run('busctl','--user','tree','org.kde.KWin')):
        try:
            s=run('busctl','--user','introspect','org.kde.KWin',path,'org.kde.KWin.InputDevice')
            def prop(key):return re.search(r'(?m)^\.'+key+r'\s+property\s+\S+\s+(.+?)\s+emits-change',s)[1].strip()
            if prop('supportsNaturalScroll')=='true' and prop('pointer')=='true':
                items[path]=[prop('vendor'),prop('product'),prop('name'),prop('naturalScroll')]
        except Exception:continue
    return items
def update_snapshot(info):
    # Repair can encounter new input identities on the same event number.
    # Record their original state before applying changes, including on retries.
    o=info['options']
    if o['natural']:
        saved=info['devices']
        for path,device in devices().items():
            if any(d[:3]==device[:3] for d in saved.values()):continue
            key=path
            while key in saved:key+='-new'
            saved[key]=device
    for target in (graphite,mark):
        if str(target) not in info['made'] and not target.exists() and not target.is_symlink():
            info['made'].append(str(target))
    if o['frames'] and not (backup/'standard-window-buttons').exists():
        prefs=info['prefs']
        rules=list(frame_rules('Battle.net' in o['apps'] or direct_battle_launcher()))
        rules.append(('kwinrulesrc','General','Order',','.join(FRAME_GROUPS)))
        for f,g,k,v in rules:
            for i,row in enumerate(prefs):
                if tuple(row[:3])==(f,g,k):
                    prefs[i]=[f,g,k,row[3],v]
                    break
            else:
                prefs.append([f,g,k,read(f,g,k),v])
    with tempfile.NamedTemporaryFile('w',dir=backup,delete=False) as out:
        json.dump(info,out)
    Path(out.name).replace(backup/'settings.json')

def scrolling(info,undo=False):
    for path,device in devices().items():
        for old in info['devices'].values():
            if old[:3]==device[:3]:
                run('busctl','--user','set-property','org.kde.KWin',path,'org.kde.KWin.InputDevice','naturalScroll','b',old[3] if undo else 'true')
                break
def exists(app):
    dirs=[apps,data/'flatpak/exports/share/applications',Path('/var/lib/flatpak/exports/share/applications'),Path('/usr/share/applications'),Path('/usr/local/share/applications')]
    return any((d/(app+'.desktop')).exists() for d in dirs)
def brave(o):
    if 'Brave' in o['apps']:
        return next((name for name in ('com.brave.Browser','brave-browser') if exists(name)),None)
def browser_settings():
    return [('kdeglobals','General','BrowserApplication')]+[
        ('mimeapps.list','Default Applications',k) for k in
        ('x-scheme-handler/http','x-scheme-handler/https','text/html','application/xhtml+xml')]
def downloads(o):
    warnings=[]
    if {'Battle.net','Steam'} & set(o['apps']):
        report('Preparing controller support and checking Vulkan…')
        warnings.extend(games.dependencies())
    if o['glance']:
        report('Checking Space previews…')
        try: e.glance()
        except Exception as x:warnings.append('Space previews could not be installed. '+str(x))
    for app in o['apps']:
        if app=='Battle.net' and games.use_proton(o):continue
        appid=packages[app]
        if exists(appid) or (app=='Battle.net' and (direct_battle_launcher() or shutil.which('lutris'))) or (app=='Brave' and brave(o)) or (app=='Steam' and not games.use_proton(o) and exists('steam')) or (app=='Discord' and exists('discord')) or (app=='Spotify' and exists('spotify')):continue
        report('Installing '+app+' from Flathub…')
        try:
            subprocess.run(['flatpak','remote-add','--user','--if-not-exists','flathub','https://flathub.org/repo/flathub.flatpakrepo'],check=True,timeout=140)
            subprocess.run(['flatpak','install','--user','--noninteractive','-y','flathub',appid],check=True,timeout=2400)
        except Exception as x:warnings.append(app+' was skipped. Try installing it in Discover.')
    if 'Brave' in o['apps'] and not brave(o):
        warnings.append('Brave is unavailable. Your browser preference was kept. Use Repair after connecting to the internet.')
    return warnings
def make_panel():
    panel=(shellbase/'contents/views/Panel.qml').read_text()
    check('readonly property bool touchingWindowOrKeyboard: touchingWindow ||' in panel and 'id: containmentParent' in panel and panel.strip().endswith('}'),'This Plasma build needs a new dock effect. Uncheck magnification and try again.')
    panel=panel.replace('touchingWindowOrKeyboard: touchingWindow ||','touchingWindowOrKeyboard: (touchingWindow && !(bottomEdge && panel.floating)) ||')
    panel,n=re.subn(r'(readonly property int fixedTopFloatingPadding:.*): 8\)',r'\1: (bottomEdge ? 38 : 8))',panel)
    check(n==1,'Unsupported panel spacing. Disable magnification.')
    return panel.rstrip()[:-1]+(base/'hover.qml').read_text()
def ensure_plasma():
    # A previous rollback may have hit the per-user unit's start limit.
    status=run('systemctl','--user','show','-p','ActiveState','--value',unit)
    if status=='active':return
    if status=='failed':
        run('systemctl','--user','reset-failed',unit)
    for attempt in range(2):
        try:
            run('systemctl','--user','start',unit)
            return
        except subprocess.SubprocessError as exc:
            if run('systemctl','--user','show','-p','ActiveState','--value',unit)=='active':
                return
            if attempt==0 and run('systemctl','--user','show','-p','Result','--value',unit)=='start-limit-hit':
                run('systemctl','--user','reset-failed',unit)
                continue
            raise RuntimeError('KDE could not start the desktop. Save your work and restart the PC. Your saved layout is still available.') from exc

def prepare(o):
    check(os.geteuid()!=0 and os.getenv('KDE_SESSION_VERSION')=='6','Sign in to Plasma 6 as the new user. Run Cove without sudo.')
    check(platform.machine()=='x86_64' and run('rpm','-E','%fedora')=='45','This build targets Fedora 45 KDE on x86-64.')
    check_plasma_libraries()
    ensure_plasma()
    check(Path('/usr/share/config.kcfg/dolphin_columnsmodesettings.kcfg').exists(),'Update Fedora in Discover first. This Dolphin needs Columns support.')
    check(not any(c in str(data)+str(state) for c in ' "\\%$\n`'),'Use a regular Fedora home directory without spaces or shell punctuation.')
    if o['zoom']:make_panel()
    if o['badges']:check(run('rpm','-q','--qf','%{VERSION}','qt6-qtbase').startswith('6.12.'),'The color badge plugin needs Qt 6.12. Turn badges off to install without it.')
    if o['mode']!='keep' and not backup.exists():
        old=read('kxkbrc','Layout','Options')
        check(not any(k in old for k in ('ctrl:swap','altwin:')),'Existing modifier remap detected. Choose Keep current keys.')
    return True
def snapshot(o):
    check(not backup.exists(),'Cove is already installed. Use Repair or Restore.')
    made=[root,theme,lighttheme,lights,roundicons,whiteicons,graphite,mark,e.xml,e.service,manage,picker,quitEntry,quitStart,allApps]
    if games.use_proton(o):made.append(battle_mark)
    if o['mode']!='keep':made.append(switch)
    if 'Battle.net' in o['apps']:made.append(battle)
    if o['zoom']:made.append(override)
    if o['badges'] or o['glance']:made.extend([launcher,drop])
    for p in made:check(not p.exists() and not p.is_symlink(),'Existing customization found at '+str(p)+'. Use a fresh account to avoid replacing it.')
    check('ready' in shell('if (panels().length && panels().every(function(p){return !p.locked && "lengthMode" in p}) && desktops().length) print("ready");'),'Unlock the desktop first.')
    state.mkdir(parents=True,exist_ok=True)
    tmp=Path(tempfile.mkdtemp(dir=state))
    for f in files:
        check((config/f).stat().st_size>0,'Wait for KDE to finish saving its settings.')
        shutil.copy2(config/f,tmp/f)
    e.props.mkdir(parents=True,exist_ok=True)
    try: view=os.getxattr(e.props,e.attr).hex()
    except OSError as err:
        if err.errno!=errno.ENODATA:raise
        view=None
    prefs=[(f,g,k,read(f,g,k),v) for f,g,k,v in settings(o)]
    if 'Brave' in o['apps']:
        prefs.extend((f,g,k,read(f,g,k),None) for f,g,k in browser_settings())
    info=dict(oldicons=read("kdeglobals","Icons","Theme"),options=o,made=list(map(str,made)),prefs=prefs,view=view,devices=devices() if o['natural'] else {},
              keyboard=[read(*k[:3]) for k in e.keys[-2:]],shortcuts=[e.get(c,a) for c,a,_ in e.bindings])
    (tmp/'settings.json').write_text(json.dumps(info))
    tmp.rename(backup)
    return info
def install_icons(target):
    import tarfile
    if target.exists():return
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        with tarfile.open(base/'themes'/(target.name+'.tar.gz')) as icons:
            icons.extractall(tmp,filter='data')
        (Path(tmp)/target.name).rename(target)

def direct_battle_launcher():
    # Keep a working per-user Proton shortcut when repairing the rest of Cove.
    launcher_path = home/'.local/bin/battlenet-proton'
    return (battle.is_file() and launcher_path.is_file() and os.access(launcher_path, os.X_OK)
            and ('Exec='+str(launcher_path)) in battle.read_text().splitlines())

def install_files(info):
    for target in (whiteicons,graphite):
        if str(target) in info['made']:install_icons(target)
    icon=str(program/'Cove.svg')
    if str(mark) in info['made']:
        mark.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(base/'Cove.svg',mark)
        icon='cove-arch'
    o=info['options']
    for p in [theme,lights,roundicons,root,e.xml,e.service,manage,drop]:p.parent.mkdir(parents=True,exist_ok=True)
    for p in [theme,lighttheme,lights,roundicons]:
        shutil.copytree(base/'themes'/p.name,p,dirs_exist_ok=True)
    root.mkdir(exist_ok=True)
    shutil.copyfile(base/'labels.py',e.helper)
    shutil.copyfile(base/'Cove.png',root/'Cove.png')
    e.service.write_text(labels.menu(e.helper));e.service.chmod(0o700)
    if o['badges']:
        shutil.copytree(base/'icons',root/'badges',dirs_exist_ok=True)
    if (o['badges'] or o['glance']) and str(launcher) in info['made']:
        rel=Path('plugins/kf6/overlayicon')
        (root/rel).mkdir(parents=True,exist_ok=True)
        if o['badges']:shutil.copy2(base/rel/'cove.so',root/rel/'cove.so')
        hook='kdeglance_dolphinhook.so'
        if o['glance'] and shutil.which('kdeglance') and run('rpm','-q','--qf','%{VERSION}','qt6-qtbase').startswith('6.12.'):
            shutil.copy2(base/rel/hook,root/rel/hook)
        s=Path('/usr/share/applications/org.kde.dolphin.desktop').read_text()
        check('Exec=dolphin %u' in s,'Unexpected Dolphin launcher format')
        launcher.write_text(s.replace('Exec=dolphin %u',f'Exec=/usr/bin/env QT_PLUGIN_PATH={root}/plugins /usr/bin/dolphin --new-window %u'))
        drop.write_text(f'[Service]\nEnvironment="QT_PLUGIN_PATH={root}/plugins"\n')
    if o['zoom']:
        override.parent.mkdir(parents=True,exist_ok=True)
        temp=Path(tempfile.mkdtemp(dir=override.parent))
        shutil.copytree(shellbase,temp,dirs_exist_ok=True)
        (temp/'contents/views/Panel.qml').write_text(make_panel())
        if override.exists():shutil.move(override,state/('old-shell-'+str(time.time_ns())))
        temp.rename(override)
    if base!=program:
        shutil.copytree(base,program,dirs_exist_ok=True,ignore=lambda path,names: set(names)-set(['Cove.png','Cove.svg','controls.py','switch.js', 'Prepare First Login.sh', 'Read me.txt', 'Set Up Cove.sh', 'Welcome.html', 'common.py', 'engine.py', 'extras.py', 'games.py', 'windows.py', 'forcequit.py', 'places.py', 'portable.py', 'installer.py', 'gtk_trial.py', 'hover.qml', 'icons', 'labels.py', 'layout.js', 'plugins', 'setup.py', 'source', 'themes']) if Path(path)==base else {'__pycache__'})
    quitStart.parent.mkdir(parents=True,exist_ok=True)
    for entry,arg in [(quitEntry,''),(quitStart,' --tray')]:
        entry.write_text(f'[Desktop Entry]\nType=Application\nName=Force Quit\nComment=Close unresponsive applications\nIcon=process-stop\nExec=/usr/bin/python3 -B "{program}/forcequit.py"{arg}\nCategories=System;\nKeywords=Force Quit;Quit;Close;Frozen;\nOnlyShowIn=KDE;\nStartupNotify=false\n')
    picker.write_text(f'[Desktop Entry]\nType=Application\nName=Cove Installer\nComment=Find Flatpak apps or install a downloaded package\nIcon={icon}\nExec=/usr/bin/python3 -B "{program}/installer.py" %f\nCategories=Utility;\nKeywords=Windows;Install;Wine;Flatpak;Software;RPM;AppImage;\nMimeType=application/vnd.microsoft.portable-executable;application/x-msi;application/vnd.appimage;application/x-iso9660-appimage;application/x-rpm;application/vnd.flatpak;application/vnd.flatpak.ref;application/vnd.debian.binary-package;application/x-tar;application/x-compressed-tar;application/x-xz-compressed-tar;application/x-bzip-compressed-tar;application/x-zstd-compressed-tar;\n')
    for dest,title,arg,ico in [(manage,'Cove Manager','',icon),(switch,'Gaming Keyboard','keyboard','input-keyboard')]:
        if dest==switch and o['mode']=='keep':continue
        script='controls.py' if dest==manage else 'setup.py'
        dest.write_text(f'[Desktop Entry]\nType=Application\nName={title}\nKeywords=Cove Settings;Dock;Layout;\nIcon={ico}\nExec=/usr/bin/python3 -B "{program}/{script}" {arg}\nCategories=Settings;\n')
    if games.use_proton(o) and not direct_battle_launcher() and exists('com.valvesoftware.Steam'):
        if str(battle_mark) in info['made']:
            battle_mark.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(whiteicons/'apps/scalable/battlenet.svg',battle_mark)
        battle.write_text(f'[Desktop Entry]\nType=Application\nName=Battle.net\nComment=Battle.net with Proton Experimental\nIcon=battlenet-proton\nExec=/usr/bin/python3 -B "{program}/games.py" --proton\nCategories=Game;\n')
    elif 'Battle.net' in o['apps'] and not games.use_proton(o) and not direct_battle_launcher() and (exists('net.lutris.Lutris') or shutil.which('lutris')):
        battle.write_text(f'[Desktop Entry]\nType=Application\nName=Battle.net\nComment=Install or play through Lutris\nIcon=net.lutris.Lutris\nExec=/usr/bin/python3 -B "{program}/games.py"\nCategories=Game;\n')
    browser=brave(o)
    for f,g,k,old,v in info['prefs']:
        if (backup/'standard-window-buttons').exists() and (g=='org.kde.kdecoration2' or f=='kwinrulesrc'):continue
        if v is None:
            if not browser:continue
            v=browser+'.desktop'
        if f=='kwinrulesrc' and k=='Order':
            current=read(f,g,k)
            others=[x for x in current.split(',') if x and x!=missing and x not in FRAME_GROUPS]
            v=','.join([x for x in v.split(',') if x in FRAME_GROUPS]+others)
        put(f,g,k,v)
    if o['natural']:scrolling(info)
    if o['gtk'] and not (backup/'gtk-original').exists():
        import gtk_trial
        gtk_trial.apply()
    shortcuts=e.shortcuts
    toolbar=['go_back','go_forward','url_navigators','icons','details','columns','view_settings','toggle_search','hamburger_menu']
    e.xml.write_text('<gui name="dolphin" version="1"><ToolBar name="mainToolBar" noMerge="1" iconText="icononly" iconSize="22"><text>Main Toolbar</text>'+
        ''.join(f'<Action name="{a}"/>' for a in toolbar)+'</ToolBar><ActionProperties scheme="Default">'+
        ''.join(f'<Action name="{a}" shortcut="{s}" priority="0"/>' for a,s in shortcuts.items())+'</ActionProperties></gui>')
    stamp=e.datetime.datetime.now().strftime('%Y,%m,%d,%H,%M,%S.%f')[:-3]
    os.setxattr(e.props,e.attr,('[Dolphin]\nTimestamp='+stamp+'\nVersion=4\nViewMode=3\nVisibleRoles=Columns_text,Columns_tags,Details_text,Details_tags,Details_size,Details_modificationtime,CustomizedDetails\n').encode())
    run('systemctl','--user','daemon-reload')
    run('kbuildsycoca6','--noincremental')
    if not (home/'Applications/All Apps').exists() or (data/'cove-places/files.json').exists():
        dolphinCmd=f'/usr/bin/env QT_PLUGIN_PATH={root}/plugins /usr/bin/dolphin --new-window' if str(launcher) in info['made'] else '/usr/bin/dolphin'
        allApps.write_text(f'[Desktop Entry]\nType=Application\nName=Applications\nComment=Browse all app icons in Dolphin\nIcon=applications-all\nExec={dolphinCmd} "{home}/Applications/All Apps"\nCategories=Utility;\nKeywords=All apps;Launcher;Applications;\nOnlyShowIn=KDE;\n')
        run('/usr/bin/python3','-B',str(program/'places.py'))
        run('kbuildsycoca6','--noincremental')
    refresh()
def panels(info,keep_wallpaper=False):
    pins=[]
    browser=brave(info['options']) or 'org.mozilla.firefox firefox'
    for group0 in ['org.kde.dolphin',browser,'com.valvesoftware.Steam steam','com.discordapp.Discord discord','org.cove.battlenet','com.heroicgameslauncher.hgl','org.kde.krita krita','org.blender.Blender blender','org.kde.gwenview','org.kde.discover','systemsettings']:
        for app in group0.split():
            if exists(app):pins.append('applications:'+app+'.desktop');break
    if info['options']['mode']!='keep': pins.insert(4,'applications:org.cove.keyboard.desktop')
    script='var WALLPAPER='+json.dumps(None if keep_wallpaper else (root/'Cove.png').as_uri())+';var PINS='+json.dumps(pins)+';\n'+(base/'layout.js').read_text()
    check('Cove-applied' in shell(script),'KDE did not accept the layout.')
    # Plasma has already created the panels. Load the shell override at next login.
    for _ in range(12):
        time.sleep(1)
        try:
            if 'verified' in shell('var pp=panels();if(desktops().some(function(d){return d.screen>=0}) && desktops().every(function(d){return d.screen<0 || (pp.some(function(p){return p.screen===d.screen && p.location==="bottom" && p.lengthMode==="fit"}) && pp.some(function(p){return p.screen===d.screen && p.location==="top"}))})) print("verified");'):return
        except subprocess.SubprocessError:pass
    raise RuntimeError('Plasma did not confirm both panels on each screen.')
def restore():
    check_plasma_libraries()
    info=db()
    for f in files:check((backup/f).stat().st_size>0,'Incomplete backup')
    out=state/('restored-'+str(time.time_ns()))
    out.mkdir()
    if str(quitEntry) in info['made'] and (program/'places.py').exists():
        (state/'pause-places').touch()
        run('/usr/bin/python3','-B',str(program/'places.py'),'--remove')
    if (backup/'gtk-original/4settings.ini').exists() or (backup/'gtk-original/value.json').exists():
        import gtk_trial
        gtk_trial.undo()
    originalScheme=backup/'previous-scheme'
    if originalScheme.exists() and read('kdeglobals','General','ColorScheme') in ('BreezeLight','BreezeDark'):
        scheme=originalScheme.read_text().strip()
        if scheme and scheme!=read('kdeglobals','General','ColorScheme') and not scheme.startswith('-'):
            subprocess.run(['plasma-apply-colorscheme',scheme],check=False)
    if 'oldicons' in info and read('kdeglobals','Icons','Theme') in ('CoveRound','CoveWhiteSur','CoveGraphite','breeze-dark'):
        put('kdeglobals','Icons','Theme',info['oldicons'])
    if info['options']['natural']:scrolling(info,True)
    keyboard(True,info)
    for f,g,k,old,v in reversed(info['prefs']):
        if f=='kwinrulesrc' and k=='Order':
            now=read(f,g,k)
            if now!=v and now!=missing:old=','.join(x for x in now.split(',') if x not in FRAME_GROUPS)
        put(f,g,k,old)
    refresh()
    if info['view'] is None:
        try: os.removexattr(e.props,e.attr)
        except OSError as x:
            if x.errno!=errno.ENODATA:raise
    else:os.setxattr(e.props,e.attr,bytes.fromhex(info['view']))
    try:
        run('systemctl','--user','stop',unit)
        for i,path in enumerate(info['made']):
            p=Path(path)
            if p.exists():shutil.move(p,out/(str(i)+'-'+p.name))
        for f in files:
            temp=config/(f+'.cove-'+str(time.time_ns()))
            shutil.copy2(backup/f,temp)
            temp.replace(config/f)
    finally:ensure_plasma()
    run('systemctl','--user','daemon-reload')
    run('kbuildsycoca6','--noincremental')
    backup.rename(out/'original')
def apply(o,repair=False):
    prepare(o)
    if not repair:
        for p in (root,override,e.xml,theme,lights):
            check(not p.exists(),'This account already has custom desktop files. Use a fresh account.')
    warnings=downloads(o)
    report('Checking KDE before applying your desktop…')
    check_plasma_libraries()
    report('Saving your desktop…')
    info=db() if repair else snapshot(o)
    if repair:update_snapshot(info)
    try:
        report('Setting up Files and window controls…')
        # v0.1.0 could finish restoring GTK and move Cove files away before
        # Plasma failed to start. Reuse its original backup during recovery.
        paused=state/'pause-places'
        recovering=repair and paused.exists() and not root.exists()
        paused.unlink(missing_ok=True)
        install_files(info)
        if recovering and o['gtk'] and (backup/'gtk-original/value.json').exists():
            import gtk_trial
            gtk_trial.enable()
        keyboard(False,info)
        report('Building the dock on each display…')
        panels(info,keep_wallpaper=repair and not recovering)
    except Exception as original:
        report('Setup interrupted. Restoring your desktop…')
        try:
            restore()
        except Exception as recovery:
            raise RuntimeError(f'Setup failed — {original}\n\nRecovery also needs attention — {recovery}') from recovery
        raise RuntimeError(f'Setup failed — {original}\n\nYour saved desktop was restored.') from original
    if o['natural'] and not info['devices']:warnings.append('No supported mouse was detected. Use System Settings → Mouse.')
    if autostart.exists() and 'Cove first sign-in' in autostart.read_text():autostart.unlink()
    return warnings
