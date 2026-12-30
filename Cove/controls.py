import ast, json, os, subprocess, sys, shutil
from pathlib import Path
from PyQt6.QtCore import Qt, QProcess, QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QApplication,QWidget,QLabel,QHBoxLayout,QVBoxLayout,
                             QPushButton,QSlider,QCheckBox,QMessageBox)

base=Path(__file__).resolve().parent
apps=Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')/'applications'

def docks(height=None, hide=None):
    changes=''
    if height is not None:
        if not 60<=height<=76: raise ValueError('Unsupported size')
        changes+=f'p.height={int(height)};'
    if hide is not None:
        changes+="""
        var enableHide="""+json.dumps(bool(hide))+""";
        p.widgets().forEach(function(w){
            if(w.type!=="org.kde.plasma.icontasks")return;
            w.currentConfigGroup=["General"];
            var prior=String(w.readConfig("CovePreviousAttention",""));
            if(enableHide){
                if(!prior)w.writeConfig("CovePreviousAttention",String(w.readConfig("unhideOnAttention",true)));
                w.writeConfig("unhideOnAttention",false);
            }else if(prior){
                w.writeConfig("unhideOnAttention",prior!=="false" && prior!=="0");
                w.writeConfig("CovePreviousAttention","");
            }
            w.reloadConfig();
        });
        p.hiding=enableHide?"autohide":"none";
        """
    code="""(function(){
    var ds=panels().filter(function(p){return p.location==="bottom" && p.floating &&
        p.lengthMode==="fit" && p.widgets().some(function(w){return w.type==="org.kde.plasma.icontasks"})});
    if(!ds.some(function(p){return p.locked})) ds.forEach(function(p){"""+changes+"""});
    print(JSON.stringify(ds.map(function(p){return [p.height,p.hiding,p.locked]})));
    })()"""
    result=subprocess.check_output(['gdbus','call','--session','-d','org.kde.plasmashell','-o',
        '/PlasmaShell','-m','org.kde.PlasmaShell.evaluateScript',code],text=True,timeout=5)
    return json.loads(ast.literal_eval(result)[0])

def layout(target=''):
    if target:
        config=Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'plasma-org.kde.plasma.desktop-appletsrc'
        backup=Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'cove-manager'
        backup.mkdir(mode=0o700,parents=True,exist_ok=True)
        if not (backup/'original-panels').exists():shutil.copyfile(config,backup/'original-panels')
        shutil.copyfile(config,backup/('before-'+target))
    code='var target='+json.dumps(target)+';'+(base/'switch.js').read_text()
    out=subprocess.check_output(['gdbus','call','--session','-d','org.kde.plasmashell','-o',
        '/PlasmaShell','-m','org.kde.PlasmaShell.evaluateScript',code],text=True,timeout=12)
    mode=ast.literal_eval(out)[0].strip()
    if mode not in ('mac','windows'):raise ValueError(mode)
    return mode

decoration=['--file','kwinrc','--group','org.kde.kdecoration2','--key']
def colored():
    return subprocess.check_output(['kreadconfig6',*decoration,'theme'],text=True).strip() in (
        '__aurorae__svg__CoveLights','__aurorae__svg__WhiteSurTrial')

def set_frames(enabled):
    changed=set_frame_rule(enabled,False)
    if (base/'common.py').is_file():
        changed=set_frame_rule(enabled,True) or changed
    return changed

def set_frame_rule(enabled,battle):
    import gtk_trial as gtk, re
    name='cove-app-frames' if (base/'common.py').is_file() else 'cove-app-frames-20261228'
    path=Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'kwinrulesrc'
    saved=gtk.original/'cove-frame-rule.ini'
    if battle:
        name='cove-battle-frames'
        saved=gtk.original/'cove-battle-rule.ini'
    text=path.read_text() if path.is_file() else ''
    order=re.search(r'(?m)^Order=(.*)$',text)
    block=re.search(r'(?ms)^\['+re.escape(name)+r'\]\n.*?(?=^\[|\Z)',text)
    if not order:
        if not enabled or not saved.is_file():return
        if '[General]' in text:text=text.replace('[General]','[General]\nOrder=',1)
        else:text='[General]\nOrder=\n\n'+text
        order=re.search(r'(?m)^Order=(.*)$',text)
    others=[x for x in order[1].split(',') if x and x!=name]
    if enabled:
        if not saved.is_file() or block:return
        rule=saved.read_text()
        if not rule.startswith('['+name+']\n'):return
        text=text.rstrip()+'\n\n'+rule
        others.insert(0,name)
    else:
        if not block or not re.search(r'(?m)^Description=Cove (trial - native app|desktop|Battle[.]net) title bars$',block[0]):return
        saved.write_text(block[0])
        text=text[:block.start()]+text[block.end():]
    text=text.replace(order[0],'Order='+','.join(others),1)
    import tempfile
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as out:out.write(text)
    os.replace(out.name,path)

    return True

def release_frames():
    # KWin retains a forced server policy on existing windows after rule
    # removal. setNoBorder(false) requests the client's preferred decoration.
    import tempfile
    from common import APP_CLASS,BATTLE_CLASS,BATTLE_TITLE
    script = """
const apps = new RegExp(%s, "i");
const battle = new RegExp(%s, "i");
const title = new RegExp(%s, "i");
for (const w of workspace.windowList()) {
    if (w.normalWindow && !w.specialWindow && !w.fullScreen && !w.noBorder &&
        (apps.test(w.resourceClass) || (battle.test(w.resourceClass) && title.test(w.caption))))
        w.noBorder = false;
}
""" % tuple(json.dumps(pattern) for pattern in (APP_CLASS,BATTLE_CLASS,BATTLE_TITLE))
    def call(path,iface,method,*args):
        return subprocess.check_output(['busctl','--user','call','org.kde.KWin',path,
            'org.kde.kwin.'+iface,method,*args],text=True,timeout=4)
    with tempfile.NamedTemporaryFile('w',suffix='.js') as f:
        f.write(script);f.flush()
        tag='cove-buttons-'+str(os.getpid())
        number=int(call('/Scripting','Scripting','loadScript','ss',f.name,tag).split()[1])
        if number<0:return
        try:
            call('/Scripting/Script'+str(number),'Script','run')
            # Keep the source file available until KWin finishes loading it.
            import time
            time.sleep(.25)
        finally:call('/Scripting','Scripting','unloadScript','s',tag)

def set_buttons(enabled):
    import gtk_trial as gtk
    theme='CoveLights' if (base/'common.py').is_file() else 'WhiteSurTrial'
    if enabled and not (apps.parent/'aurorae/themes'/theme).is_dir():
        raise FileNotFoundError('Cove window theme is missing.')
    values={'library':'org.kde.kwin.aurorae','theme':'__aurorae__svg__'+theme,
            'ButtonsOnLeft':'XIA','ButtonsOnRight':''}
    for key,value in values.items():
        subprocess.run(['kwriteconfig6',*decoration,key,value if enabled else '--delete'],check=True)
    changed=set_frames(enabled)
    subprocess.run(['gdbus','call','--session','-d','org.kde.KWin','-o','/KWin',
                    '-m','org.kde.KWin.reconfigure'],check=True,stdout=subprocess.DEVNULL)
    if (gtk.backup/'value.json').is_file():
        if enabled:gtk.enable()
        else:gtk.undo()
    if colored()!=enabled:raise ValueError('KDE did not accept the window theme.')
    if gtk.original.is_dir():
        marker=gtk.original/'standard-window-buttons'
        if enabled:marker.unlink(missing_ok=True)
        else:marker.touch()
    if changed and not enabled:release_frames()

class Settings(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Cove Manager')
        self.setWindowIcon(QIcon.fromTheme('cove-arch',QIcon(str(base/'Cove.svg'))))
        self.darkStyle="""
        QWidget{background:#16191f;color:#f3f5fc;font-size:14px}
        QLabel#heading{font-size:23px;font-weight:650}
        QLabel#note{color:#b4bfd2;font-size:13px}
        QPushButton{background:#2b303c;border:1px solid #393f4e;border-radius:9px;padding:8px 13px}
        QPushButton:hover{background:#40485b} QPushButton:pressed{background:#354776}
        QPushButton:checked{background:#324a85;border:1px solid #769aff}
        QPushButton:disabled{background:#272c35;color:#919bae;border-color:#303540}
        QSlider::groove:horizontal{height:6px;border-radius:3px;background:#3a4150}
        QSlider::sub-page:horizontal{background:#769aff;border-radius:3px}
        QSlider::handle:horizontal{width:18px;margin:-6px 0;background:white;border-radius:9px}
        QCheckBox{spacing:9px} QCheckBox::indicator:unchecked{border:1px solid #8791a6;border-radius:4px;background:#282c37}"""
        box=QVBoxLayout(self);box.setContentsMargins(23,16,23,16);box.setSpacing(10)
        def row():
            r=QHBoxLayout();r.setSpacing(9);box.addLayout(r);return r
        def button(r,title,fn):
            b=QPushButton(title);b.clicked.connect(fn);r.addWidget(b);return b
        r=row();mark=QLabel();mark.setPixmap(self.windowIcon().pixmap(38,38));r.addWidget(mark)
        title=QLabel('Cove Manager');title.setObjectName('heading');r.addWidget(title);r.addStretch()
        self.appearance={}
        r=row();r.addWidget(QLabel('<b>Appearance</b>'));r.addStretch()
        for key,title in [('BreezeLight','☀  Light'),('BreezeDark','☾  Dark')]:
            b=button(r,title,lambda checked=False,k=key:self.setMode(k))
            b.setCheckable(True);b.setMinimumWidth(94);self.appearance[key]=b
        self.readMode()
        box.addWidget(QLabel('<b>Desktop layout</b>'))
        r=row();self.styles={}
        for mode,name in [('mac','Mac-style dock'),('windows','Windows taskbar')]:
            b=button(r,name,lambda checked=False,m=mode:self.switch(m))
            b.setCheckable(True);self.styles[mode]=b
        self.details=QLabel();self.details.setObjectName('note');box.addWidget(self.details)
        self.traffic=QCheckBox('Mac-style window buttons on the left')
        self.traffic.setToolTip('Turn off for standard KDE buttons and app-owned title bars. Some apps need reopening.')
        self.traffic.setChecked(colored())
        self.traffic.clicked.connect(self.toggleButtons)
        box.addWidget(self.traffic)
        self.dockArea=QWidget();box.addWidget(self.dockArea)
        mainbox=box;box=QVBoxLayout(self.dockArea);box.setContentsMargins(0,4,0,4);box.setSpacing(9)
        r=row();r.addWidget(QLabel('<b>Dock size</b>'));r.addStretch()
        self.value=QLabel();r.addWidget(self.value)
        self.slider=QSlider(Qt.Orientation.Horizontal);self.slider.setAccessibleName('Dock size')
        self.slider.setRange(60,76);self.slider.setFixedHeight(24);box.addWidget(self.slider)
        r=row()
        self.presets=[]
        for name,val in [('Small',60),('Compact',64),('Original',76)]:
            self.presets.append(button(r,name,lambda checked=False,n=val:self.choose(n)))
        self.hidebox=QCheckBox('Automatically hide the dock');box.addWidget(self.hidebox)
        r=row();self.note=QLabel();self.note.setObjectName('note');r.addWidget(self.note);r.addStretch()
        box=mainbox
        r=row();r.addWidget(QLabel('<b>Icon theme</b>'));r.addStretch()
        button(r,'More icons…',lambda:self.launch('kcmshell6','kcm_icons'))
        self.themes={}
        r=row()
        for key,title,folder in [
                ('CoveGraphite','Graphite',apps.parent/'icons/CoveGraphite/apps/scalable'),
                ('CoveWhiteSur','macOS style',apps.parent/'icons/CoveWhiteSur/apps/scalable'),
                ('CoveRound','Cove Round',apps.parent/'icons/CoveRound/apps/scalable'),
                ('breeze-dark','Breeze',Path('/usr/share/icons/breeze/apps/48'))]:
            b=button(r,'',lambda checked=False,k=key:self.setTheme(k))
            b.setAccessibleName(title);b.setCheckable(True);b.setMinimumSize(114,76)
            b.setToolTip('WhiteSur by Vince Liuice' if key=='CoveWhiteSur' else title)
            col=QVBoxLayout(b);col.setContentsMargins(5,9,5,8);col.setSpacing(6)
            samples=QHBoxLayout();samples.setSpacing(4);col.addLayout(samples)
            for name in ['system-file-manager','utilities-terminal','systemsettings']:
                icon=QLabel();icon.setPixmap(QIcon(str(folder/(name+'.svg'))).pixmap(28,28))
                icon.setAlignment(Qt.AlignmentFlag.AlignCenter);samples.addWidget(icon)
            label=QLabel(title);label.setAlignment(Qt.AlignmentFlag.AlignCenter);col.addWidget(label)
            for child in b.findChildren(QLabel):
                child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                child.setStyleSheet('background:transparent')
            b.setEnabled(folder.is_dir());self.themes[key]=b
        self.readTheme()
        box.addSpacing(4);box.addWidget(QLabel('<b>Quick access</b>'));r=row()
        for title,entry in [('Applications','org.cove.allapps'),('Cove Installer','org.cove.installer'),('Force Quit…','force-quit-tray')]:
            button(r,title,lambda checked=False,e=entry:self.launch('gio','launch',str(apps/(e+'.desktop'))))
        r=row()
        button(r,'Notifications…',lambda:self.launch('kcmshell6','kcm_notifications'))
        button(r,'System Settings…',lambda:self.launch('systemsettings'))
        if (base/'setup.py').is_file():
            r=row()
            button(r,'More Cove settings…',lambda:self.launch(sys.executable,'-B',str(base/'setup.py')))

        self.pending=QTimer(self)
        self.pending.setSingleShot(True)
        self.pending.timeout.connect(self.save)
        self.heightChange=self.hideChange=None
        self.slider.setTracking(True)
        self.slider.valueChanged.connect(self.choose)
        self.slider.sliderReleased.connect(self.save)
        self.hidebox.clicked.connect(self.toggle)
        self.refresh()

    def readMode(self):
        scheme=subprocess.check_output(['kreadconfig6','--file','kdeglobals','--group','General',
            '--key','ColorScheme','--default','BreezeLight'],text=True).strip()
        for key,b in self.appearance.items():b.setChecked(key==scheme)
        style=self.darkStyle
        if scheme=='BreezeLight' or (scheme!='BreezeDark' and self.palette().window().color().lightness()>145):
            for dark,light in zip(
                '16191f f3f5fc b4bfd2 2b303c 393f4e 40485b 354776 324a85 769aff 272c35 919bae 303540 3a4150 282c37'.split(),
                'f3f5fa 152039 475471 ffffff cdd5e3 e8edfa d1ddfa dce8ff 3369d7 e7eaf0 69758a d1d7e3 c3ccdc ffffff'.split()):
                style=style.replace('#'+dark,'#'+light)
        if self.styleSheet()!=style:self.setStyleSheet(style)
        return scheme

    def setMode(self,mode):
        previous=self.readMode()
        light=mode=='BreezeLight'
        darkTheme='CoveGlass' if (base/'common.py').exists() else 'WhiteSur-dark'
        target='CoveGlassLight' if light else darkTheme
        try:
            if previous!=mode:
                if (base/'common.py').exists():
                    from common import backup
                    original=backup/'previous-scheme'
                    if backup.is_dir() and not original.exists():original.write_text(previous)
                subprocess.run(['plasma-apply-colorscheme',mode],timeout=12,check=True)
            panel=subprocess.check_output(['kreadconfig6','--file','plasmarc','--group','Theme','--key','name'],text=True).strip()
            if panel in ('CoveGlassLight',darkTheme) and panel!=target:
                subprocess.run(['plasma-apply-desktoptheme',target],timeout=12,check=True)
        except (OSError,subprocess.SubprocessError) as e:
            QMessageBox.warning(self,'Cove Manager','Some appearance settings could not be updated. '+str(e))
        self.readMode()

    def toggleButtons(self,checked):
        try:set_buttons(checked)
        except Exception as e:
            QMessageBox.warning(self,'Cove Manager','Could not update all window buttons. '+str(e))
        self.traffic.setChecked(colored())

    def readTheme(self):
        current=subprocess.check_output(['kreadconfig6','--file','kdeglobals','--group','Icons',
            '--key','Theme','--default','breeze'],text=True).strip()
        for key,b in self.themes.items():
            b.setChecked(current==key or (key=='breeze-dark' and current=='breeze'))
        return current

    def changeEvent(self,event):
        super().changeEvent(event)
        if event.type()==event.Type.ActivationChange and self.isActiveWindow() and hasattr(self,'themes'):
            self.readTheme()
            self.traffic.setChecked(colored())
            self.readMode()

    def setTheme(self,key):
        if self.readTheme()==key:return
        try:
            subprocess.run(['/usr/libexec/plasma-changeicons',key],check=True,timeout=12)
            if self.readTheme()!=key:raise ValueError()
        except (OSError,ValueError,subprocess.SubprocessError):
            self.readTheme()
            QMessageBox.warning(self,'Cove Manager','Could not switch icons. Try More icons to choose a theme in KDE.')

    def refresh(self):
        try: self.mode=layout()
        except Exception:self.mode=''
        for mode,b in self.styles.items():
            b.setChecked(mode==self.mode);b.setEnabled(bool(self.mode))
        self.details.setText({'mac':'Top menu bar and a floating dock on each screen.',
            'windows':'Launcher, pinned apps and clock along the bottom.',
            '':'Switching needs unlocked, standard Cove panels.'}[self.mode])
        self.dockArea.setVisible(self.mode!='windows')
        self.load()
        QTimer.singleShot(0,self.adjustSize)

    def switch(self,mode):
        self.save()
        if mode==self.mode:
            self.styles[mode].setChecked(True);return
        if QMessageBox.question(self,'Switch desktop layout?',
            'Replace the Cove panels on all screens? Pinned apps and grouping settings are copied. Custom tray settings may reset. Your keyboard and files stay the same.')!=QMessageBox.StandardButton.Yes:
            self.refresh();return
        for b in self.styles.values():b.setEnabled(False)
        try:
            if layout(mode)!=mode: raise ValueError()
        except Exception:
            QMessageBox.warning(self,'Cove Manager','Layout could not be switched. Check your panels in KDE.')
        QTimer.singleShot(850,self.refresh)

    def launch(self,cmd,*args):
        if not QProcess.startDetached(cmd,list(args))[0]:
            QMessageBox.warning(self,'Cove Manager','Could not open '+cmd)

    def choose(self,n):
        self.slider.blockSignals(True)
        self.slider.setValue(n)
        self.slider.blockSignals(False)
        self.value.setText(f'{n} px')
        self.heightChange=n
        if not self.slider.isSliderDown():
            self.save()
        elif not self.pending.isActive():
            self.pending.start(40)

    def toggle(self,checked):
        self.hidebox.setTristate(False)
        self.hideChange=checked
        self.save()

    def closeEvent(self,event):
        self.save()
        super().closeEvent(event)

    def load(self):
        try: ds=docks()
        except Exception: ds=[]
        enabled=bool(ds) and not any(d[2] for d in ds)
        for w in [self.slider,self.hidebox,*self.presets]:w.setEnabled(enabled)
        if not enabled:
            self.note.setText('Unlock the panels first.' if ds else 'No floating Cove dock found.');return
        heights={d[0] for d in ds};modes={d[1] for d in ds}
        self.slider.blockSignals(True);self.slider.setValue(ds[0][0]);self.slider.blockSignals(False)
        self.value.setText(f'{ds[0][0]} px' if len(heights)==1 else 'Mixed')
        state=Qt.CheckState
        self.hidebox.setCheckState(state.Checked if modes=={'autohide'} else state.Unchecked if modes=={'none'} else state.PartiallyChecked)
        self.heightChange=self.hideChange=None
        self.note.setText('Changes apply instantly on '+('both screens' if len(ds)==2 else str(len(ds))+' screens' if len(ds)>2 else 'this screen'))

    def save(self):
        self.pending.stop()
        h,a=self.heightChange,self.hideChange
        if h is None and a is None:return
        self.heightChange=self.hideChange=None
        try:
            ds=docks(h,a)
            if not ds or any(locked or (h is not None and height!=h) or
                (a is not None and mode!=('autohide' if a else 'none')) for height,mode,locked in ds):
                raise ValueError()
        except Exception:
            QMessageBox.warning(self,'Cove Manager','Could not update every dock. Check that the panels are unlocked.')
            self.load();return


if __name__=='__main__':
    app=QApplication(sys.argv);app.setDesktopFileName('org.cove.settings')
    win=Settings();win.show();sys.exit(app.exec())
