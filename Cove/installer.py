"""Cove Installer for Fedora KDE."""
import os,sys,subprocess,re,shutil,tempfile,tarfile
from pathlib import Path
from PyQt6.QtCore import Qt,QThread,pyqtSignal,QUrl,QSize,QTimer
from PyQt6.QtGui import QDesktopServices,QIcon,QPixmap
from PyQt6.QtWidgets import (QApplication,QWidget,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,QFileDialog,QMessageBox,QInputDialog,QLineEdit,QScrollArea,QFrame,QProgressBar)
import windows as win,portable
os.umask(0o077)
default={'com.valvesoftware.Steam':('Steam','Games and friends'),'com.discordapp.Discord':('Discord','Chat, voice and video'),'com.overwolf.curseforge':('CurseForge','Game mods and WoW add-ons'),'com.brave.Browser':('Brave','Web browser'),'org.kde.krita':('Krita','Drawing and painting'),'org.videolan.VLC':('VLC','Music and video'),'net.lutris.Lutris':('Lutris','Game library'),'org.blender.Blender':('Blender','3D creation'),'com.heroicgameslauncher.hgl':('Heroic','Epic, GOG and Amazon games')}
def run(*cmd,timeout=75):
    r=subprocess.run(cmd,capture_output=True,text=True,errors='replace',timeout=timeout,stdin=subprocess.DEVNULL,cwd='/')
    if r.returncode:raise ValueError((r.stderr.strip() or r.stdout.strip() or 'Command failed.')[-550:])
    return r.stdout.strip()
def remotes():
    return {(scope,s.strip()) for scope in ('user','system') for s in run('flatpak','remotes','--'+scope,'--columns=name').splitlines() if s.strip()}
def installed():
    return set(run('flatpak','list','--app','--columns=application').splitlines())
def native(ident):
    if ident=='com.overwolf.curseforge':
        for file in ('curseforge.desktop','com.overwolf.curseforge.desktop'):
            user=win.apps/file
            if user.is_file():return user
    variants={'com.spotify.Client':'spotify','com.brave.Browser':'brave-browser','com.valvesoftware.Steam':'steam','com.discordapp.Discord':'discord','org.videolan.VLC':'vlc','org.blender.Blender':'blender','net.lutris.Lutris':'lutris'}
    if not re.fullmatch('[a-zA-Z0-9_][a-zA-Z0-9_.-]+',ident):return None
    for name in (ident,variants.get(ident)):
        if name:
            path=Path('/usr/share/applications')/(name+'.desktop')
            if path.is_file():return path
def search(text):
    present=installed();sources=remotes()
    if not text:
        return [(key,*value,'flathub',key in present) for key,value in default.items()]
    hits=[]
    for line in run('flatpak','search','--columns=application,name,description,remotes','--',text).splitlines():
        bits=line.split('\t')
        if len(bits)!=4:continue
        ident,name,desc,origin=bits
        if not re.fullmatch('[A-Za-z0-9_][A-Za-z0-9_.-]+',ident):continue
        repos=[x.strip() for x in origin.split(',') if any(r==x.strip() for _,r in sources)]
        if repos:hits.append((ident,name,desc,'flathub' if 'flathub' in repos else repos[0],ident in present))
    return hits[:60]
def enable():
    run('flatpak','remote-add','--user','--if-not-exists','flathub','https://flathub.org/repo/flathub.flatpakrepo',timeout=180)
def install(ident,repo):
    sources=remotes()
    if repo=='flathub' and not any(r==repo for _,r in sources):enable();sources=remotes()
    scope=next((x for x in ('user','system') if (x,repo) in sources),None)
    if not scope:raise ValueError('This software source is unavailable. Use Check & Fix.')
    run('flatpak','install','--'+scope,'--app','--noninteractive','-y','--',repo,ident,timeout=3600)
    if ident not in installed():raise ValueError('Installation could not be verified. Try Check & Fix.')
def inspect():
    sources=remotes()
    return (any(r=='flathub' for _,r in sources),*portable.checks(),shutil.disk_usage(win.home).free//(1024**3))
def repair():
    if not any(r=='flathub' for _,r in remotes()):enable()
    portable.checks(True)
    run('flatpak','update','--appstream','--noninteractive',timeout=300)
    run('kbuildsycoca6','--noincremental')
    return inspect()
def icon(ident):
    for base in (win.data/'flatpak',Path('/var/lib/flatpak')):
        for repo in ('flathub','fedora'):
            f=base/'appstream'/repo/'x86_64/active/icons/64x64'/(ident+'.png')
            if f.is_file():return QIcon(str(f))
    return QIcon.fromTheme(ident,QIcon.fromTheme('application-x-executable'))
class Job(QThread):
    def __init__(self,fn):
        super().__init__();self.fn=fn;self.error=None;self.value=None
    def run(self):
        try:self.value=self.fn()
        except Exception as e:self.error=str(e) or type(e).__name__
def label(text,style=''):
    l=QLabel(text);l.setObjectName(style);l.setTextFormat(Qt.TextFormat.PlainText);return l
def button(text,fn,style=''):
    b=QPushButton(text);b.setObjectName(style);b.setCursor(Qt.CursorShape.PointingHandCursor);b.clicked.connect(fn);return b
class Installer(QWidget):
    def __init__(self):
        super().__init__();self.busy=False;self.setWindowTitle('Cove Installer');self.setAcceptDrops(True)
        self.resize(746,min(800,QApplication.primaryScreen().availableGeometry().height()-65))
        self.setMinimumSize(540,480);self.setWindowIcon(QIcon.fromTheme('cove-arch',QIcon(str(Path(__file__).resolve().with_name('Cove.svg')))))
        self.setStyleSheet("""
        QWidget{background:#12151f;color:#f6f7ff;font:14px 'Noto Sans'}
        QLabel{background:transparent} QLabel#title{font:bold 26px 'Noto Sans'}
        QLabel#section{font:bold 18px 'Noto Sans'} QLabel#name{font:600 15px 'Noto Sans'}
        QLabel#detail{color:#acb5cc;font-size:13px} QLabel#msg{color:#bdb2fa;font-size:13px}
        QPushButton{padding:9px 15px;border:none;border-radius:9px;background:#292f42;font-weight:600}
        QPushButton:hover{background:#3b435c} QPushButton#action{background:#393254;color:#e0d7ff}
        QPushButton#action:hover{background:#554880} QPushButton:disabled{color:#8792a8}
        QPushButton#drop{background:#212138;border:2px dashed #7166aa;padding:17px;border-radius:15px;font:600 16px 'Noto Sans'}
        QPushButton#drop:hover{background:#302956;border-color:#b3a5ff}
        QPushButton#link{color:#c6bbff;background:transparent;padding:6px}
        QPushButton#link:hover{background:#2b2940}
        QLineEdit{background:#1e2332;border:1px solid #3e445a;padding:12px;border-radius:10px;selection-background-color:#7454c2}
        QLineEdit:focus{border:1px solid #ac99ff} QScrollArea{border:0}
        QFrame#card{background:#1c2130;border-radius:12px}
        QProgressBar{border:0;background:#292f42} QProgressBar::chunk{background:#ab93fe}
        QScrollBar:vertical{background:#171b28;width:8px}QScrollBar::handle:vertical{background:#424a62;border-radius:4px;min-height:36px}
        """)
        box=QVBoxLayout(self);box.setContentsMargins(25,21,25,15);box.setSpacing(12)
        top=QHBoxLayout();box.addLayout(top)
        mark=QLabel();mark.setPixmap(self.windowIcon().pixmap(40,40));top.addWidget(mark);top.addSpacing(4)
        top.addWidget(label('Cove Installer','title'));top.addStretch()
        top.addWidget(button('Check && Fix',self.check))
        self.drop=button('Drop an installer here  ·  or browse files',self.browse,'drop')
        self.drop.setIcon(QIcon.fromTheme('folder-download'));self.drop.setIconSize(QSize(30,30));box.addWidget(self.drop)
        types=label('RPM   ·   DEB   ·   Tarballs   ·   Flatpak   ·   AppImage   ·   EXE   ·   MSI','detail')
        types.setAlignment(Qt.AlignmentFlag.AlignCenter);types.setWordWrap(True);box.addWidget(types)
        row=QHBoxLayout();box.addLayout(row);row.addWidget(label('Flatpak apps','section'));row.addStretch()
        row.addWidget(button('Installed',self.library,'link'));row.addWidget(button('Featured',lambda:self.query(''),'link'))
        discover=button('Open Discover',self.discover,'link')
        discover.setIcon(QIcon.fromTheme('plasmadiscover'))
        discover.setToolTip('Browse apps and updates in KDE Discover')
        row.addWidget(discover)
        self.field=QLineEdit();self.field.setPlaceholderText('Search for an app, then press Enter')
        self.field.returnPressed.connect(lambda:self.query(self.field.text().strip()));box.addWidget(self.field)
        self.status=label('','msg');self.status.setWordWrap(True);box.addWidget(self.status)
        self.progress=QProgressBar();self.progress.setFixedHeight(3);self.progress.setRange(0,0);self.progress.hide();box.addWidget(self.progress)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);box.addWidget(self.scroll,1)
        links=QHBoxLayout();box.addLayout(links)
        links.addStretch();links.addWidget(button('Windows shortcuts',self.shortcuts,'link'))
        self.query('')
    def discover(self):
        if not QProcess.startDetached('plasma-discover',[])[0]:
            self.error('Could not open KDE Discover. Check that plasma-discover is installed.')
    def shortcuts(self):
        if self.busy:return
        if getattr(self,'picker',None) and self.picker.busy:self.picker.raise_();return
        self.picker=win.Picker();self.picker.show();self.picker.shortcut()
    def task(self,msg,fn,done,fail=None):
        if self.busy:return
        self.status.setText(msg);self.busy=True;self.progress.show()
        self.field.setEnabled(False);self.scroll.setEnabled(False);self.drop.setEnabled(False)
        j=Job(fn);self.job=j
        def ended():
            self.busy=False;self.progress.hide();self.field.setEnabled(True);self.scroll.setEnabled(True);self.drop.setEnabled(True)
            if j.error is None:done(j.value)
            elif fail:fail(j.error)
            else:self.error(j.error)
        j.finished.connect(ended);j.start()
    def error(self,s):
        self.status.setText('Could not complete that step. Try Check & Fix or select another file.')
        alert=QMessageBox(self);alert.setWindowTitle('Cove Installer');alert.setTextFormat(Qt.TextFormat.PlainText);alert.setText(s[:600]);alert.exec()
    def ask(self,title,text):
        dlg=QMessageBox(self);dlg.setWindowTitle(title);dlg.setTextFormat(Qt.TextFormat.PlainText);dlg.setText(text)
        dlg.setStandardButtons(QMessageBox.StandardButton.Ok|QMessageBox.StandardButton.Cancel);dlg.setDefaultButton(QMessageBox.StandardButton.Cancel)
        return dlg.exec()==QMessageBox.StandardButton.Ok
    def query(self,text,notice=''):
        if self.busy:return
        self.field.setText(text)
        self.task('Finding apps…',lambda:search(text),lambda rows:self.showrows(rows,notice or ('Search results' if text else 'Popular apps from Flathub')))
    def library(self):
        if self.busy:return
        self.field.clear()
        def entries():
            return [(line.split('\t')[0],line.split('\t')[-1],line.split('\t')[0],'',True) for line in run('flatpak','list','--app','--columns=application,name').splitlines() if line]
        self.task('Checking installed Flatpaks…',entries,lambda rows:self.showrows(rows,'Installed Flatpaks'))
    def showrows(self,rows,notice):
        self.status.setText(notice if rows else 'No results. Try a shorter name or refresh the catalog with Check & Fix.')
        panel=QWidget();layout=QVBoxLayout(panel);layout.setContentsMargins(0,0,6,0);layout.setSpacing(7)
        for ident,name,summary,repo,ready in rows:
            if not ready and native(ident):
                ready='native';repo='Local app' if native(ident).parent==win.apps else 'Fedora package'
            card=QFrame();card.setObjectName('card');line=QHBoxLayout(card);line.setContentsMargins(15,10,13,10);line.setSpacing(13)
            mark=label('');mark.setPixmap(icon(ident).pixmap(42,42));line.addWidget(mark)
            col=QVBoxLayout();col.setSpacing(2);line.addLayout(col,1)
            title=label(name,'name');title.setToolTip(ident);title.setMinimumWidth(0);title.setWordWrap(True);col.addWidget(title)
            info=label((repo.capitalize()+'   ·   ' if repo else '')+summary,'detail');info.setWordWrap(True);info.setToolTip(ident);col.addWidget(info)
            act=button('Open' if ready else 'Install',lambda _,i=ident,n=name,r=repo,on=ready:self.flat(i,n,r,on),'action');act.setMinimumWidth(90);line.addWidget(act)
            layout.addWidget(card)
        layout.addStretch();self.scroll.setWidget(panel)
    def flat(self,ident,name,repo,ready):
        if ready:
            cmd=['gio','launch',str(native(ident))] if ready=='native' else ['flatpak','run',ident]
            if not QProcess.startDetached(cmd[0],cmd[1:])[0]:self.error('Could not start '+name)
            else:self.status.setText('Opening '+name+'…')
            return
        if not self.ask('Install '+name+'?',f'Install {name} and its required runtimes from {repo}?\n\n{ident}\n\nFedora may request approval. If Flathub is missing, it will be added for your account.'):return
        self.task('Installing '+name+'…',lambda:install(ident,repo),lambda _:self.query(self.field.text().strip(),name+' is installed.'))
    def check(self):
        def review(result):
            hub,perm,missing,space=result
            msg=f'Flathub {"available" if hub else "missing"}   ·   {space} GB free\n{perm} launch permissions to fix   ·   {missing} missing app files\n\nRefresh the Flatpak catalog and KDE menu, add Flathub if missing and repair launch permissions on Cove copies? Missing files need reinstallation.'
            self.status.setText(msg.split('\n\n')[0])
            if self.ask('Check & Fix',msg):
                self.task('Refreshing your catalog and checking launchers…',repair,lambda res:self.query('' if not self.field.text() else self.field.text(),f'Catalog refreshed. {res[1]} permissions outstanding. {res[2]} missing files.'))
        self.task('Checking app sources and shortcuts…',inspect,review)
    def dragEnterEvent(self,e):
        urls=e.mimeData().urls()
        if not self.busy and len(urls)==1 and urls[0].isLocalFile():e.acceptProposedAction()
    def dropEvent(self,e):
        urls=e.mimeData().urls()
        if not self.busy and len(urls)==1 and urls[0].isLocalFile():
            e.acceptProposedAction();self.select(Path(urls[0].toLocalFile()))
    def browse(self):
        p,_=QFileDialog.getOpenFileName(self,'Choose an installer',str(win.home/'Downloads'),'App packages (*.rpm *.deb *.tar *.tar.* *.tgz *.tbz2 *.txz *.flatpak *.flatpakref *.AppImage *.appimage *.exe *.EXE *.msi *.MSI);;All files (*)')
        if p:self.select(Path(p))
    def select(self,p):
        if getattr(self,'picker',None) and self.picker.busy:
            self.picker.raise_();self.status.setText('Finish the open installer first.');return
        p=p.absolute()
        try:
            if not p.is_file():raise ValueError('Choose a local package file.')
            ext=p.suffix.lower()
            if ext in ('.exe','.msi','.appimage'):
                win.validate(p);w=win.Picker();self.picker=w;w.select(p);w.show();w.raise_()
                w.start();return
            if ext in ('.rpm','.flatpak','.flatpakref'):
                if not QProcess.startDetached('plasma-discover',['--local-filename',str(p)])[0]:raise ValueError('Could not open Fedora Discover.')
                self.status.setText('Review '+p.name+' in Discover to finish installing.');return
            if ext=='.deb' or p.name.lower().endswith(('.tar','.tar.gz','.tgz','.tar.xz','.txz','.tar.bz2','.tbz2','.tar.zst')):
                self.archive(p);return
            raise ValueError('Unsupported file. Choose an installer or search Flatpak apps above.')
        except (ValueError,OSError) as e:self.error(str(e))
    def archive(self,p):
        if not self.ask('Check for a portable app?',p.name+'\n\nCove can copy ready-to-run apps into your account. System packages, Ubuntu dependencies and source code may not work. No setup scripts will run.'):return
        try:
            win.root.mkdir(parents=True,exist_ok=True)
            tmp=tempfile.TemporaryDirectory(dir=win.root);folder=Path(tmp.name)
        except OSError as e:self.error(str(e));return
        hint=re.split(r'[_+]|[-.]\d|\.deb|\.tar|\.tgz|\.txz',p.name)[0]
        def failed(reason):
            tmp.cleanup()
            if self.ask('Try a Flatpak instead?',reason[:250]+'\n\nSearch for “'+hint+'” in the Flatpak catalog?'):self.query(hint)
            else:self.status.setText('No app was added.')
        def finish(items):
            if not items:failed('No compatible portable program was found.');return
            try:
                rel,ok=QInputDialog.getItem(self,'Add to application menu','Choose the main program from this trusted download.',items,0,False)
                if not ok:return
                key=portable.publish(folder,rel,Path(rel).name)
                self.status.setText('Added '+Path(rel).name+' to the application menu. Libraries may still be required.')
            except (ValueError,OSError) as e:self.error(str(e))
            finally:tmp.cleanup()
        self.task('Checking the package contents…',lambda:portable.unpack(p,folder),finish,failed)
    def closeEvent(self,e):
        if self.busy:e.ignore();self.status.setText('Wait for the current operation to finish.')
        elif getattr(self,'picker',None) and self.picker.busy:e.ignore();self.picker.raise_()
        else:e.accept()
from PyQt6.QtCore import QProcess
if __name__=='__main__':
    if not os.geteuid():sys.exit('Run as your desktop user.')
    app=QApplication(sys.argv);app.setDesktopFileName('org.cove.installer')
    app.setApplicationDisplayName('Cove Installer')
    app.setWindowIcon(QIcon.fromTheme('cove-arch',QIcon(str(Path(__file__).resolve().with_name('Cove.svg')))))
    w=Installer();w.show()
    if len(sys.argv)>1:
        def supplied():
            if w.busy:QTimer.singleShot(100,supplied)
            else:w.select(Path(sys.argv[1]))
        QTimer.singleShot(100,supplied)
    sys.exit(app.exec())
