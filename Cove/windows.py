"""Local package picker. Only Wine packages are installed with administrator privileges."""
import os,sys,subprocess,shutil,re,uuid,json
from pathlib import Path
from PyQt6.QtCore import Qt,QUrl,QProcess
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QApplication,QWidget,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,QFileDialog,QMessageBox,QInputDialog
home=Path.home()
data=Path(os.environ.get('XDG_DATA_HOME') or home/'.local/share')
root=data/'cove-apps'
prefix=root/'wine'
apps=data/'applications'
wine='/usr/bin/wine'
os.umask(0o077)
def validate(p):
    if not p.is_file():raise ValueError('Choose a local file.')
    with p.open('rb') as f:header=f.read(12)
    ext=p.suffix.lower()
    if ext=='.exe' and header.startswith(b'MZ'):return ext
    if ext=='.msi' and header.startswith(bytes.fromhex('d0cf11e0a1b11ae1')):return ext
    if ext=='.appimage' and header.startswith(b'\x7fELF') and header[8:11] in (b'AI\x01',b'AI\x02'):return ext
    raise ValueError('Choose a Windows .exe or .msi, or a Linux .AppImage. Extract ZIP files first.')
def command(p):
    return [wine,'msiexec','/i',str(p)] if p.suffix.lower()=='.msi' else [wine,str(p)]
def add_app(p,name):
    ext=validate(p)
    if ext=='.msi':raise ValueError('Select the installed app, not its setup package.')
    name=' '.join(name.split()).replace('\\','').strip()
    if not name:raise ValueError('Enter an application name.')
    uid=uuid.uuid4().hex
    target=root/uid
    apps.mkdir(parents=True,exist_ok=True)
    target.mkdir(parents=True)
    if ext=='.appimage':
        saved=target/'program.AppImage'
        shutil.copyfile(p,saved)
        saved.chmod(0o700)
        p=saved
    (target/'path.json').write_text(json.dumps(str(p)))
    script=root/'launch.py'
    tmp=target/'new.py'
    shutil.copyfile(Path(__file__).resolve(),tmp)
    tmp.replace(script)
    if any(c in str(script) for c in '"$%\\\n`'):raise ValueError('Install Cove in a standard local folder first.')
    desktop=apps/f'org.cove.app.{uid}.desktop'
    desktop.write_text(f'[Desktop Entry]\nType=Application\nName={name}\nIcon=application-x-executable\nExec=/usr/bin/python3 -B "{script}" --open {uid}\nCategories=Utility;\nStartupNotify=false\n')
    return uid
def reopen(uid):
    if not re.fullmatch('[a-f0-9]{32}',uid):raise ValueError('Invalid shortcut.')
    p=Path(json.loads((root/uid/'path.json').read_text()))
    kind=validate(p)
    if kind=='.appimage':
        os.chdir(p.parent)
        os.execv(str(p),[str(p)])
    if kind!='.exe':raise ValueError('Select an installed program.')
    os.chdir(p.parent)
    os.environ['WINEPREFIX']=str(prefix)
    os.execv(wine,command(p))
class Picker(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Windows Installer')
        self.resize(585,460)
        self.setStyleSheet("""
        QWidget{background:#151927;color:#edf0fb;font:15px 'Noto Sans'}
        QLabel#title{font-size:27px;font-weight:650}
        QLabel#sub{color:#bec6df;font-size:14px}
        QLabel#badge{font:bold 12px 'Noto Sans';color:#b4a1ff;letter-spacing:2px}
        QPushButton{border:none;border-radius:9px;padding:12px 14px;background:#30374f}
        QPushButton:hover{background:#444d69}
        QPushButton#primary{background:#7854cd;color:white;font-weight:600}
        QPushButton#primary:hover{background:#916ae6}
        QPushButton:disabled{color:#999fb5;background:#242a3b}
        QPushButton#drop{border:2px dashed #7166a3;background:#22263a;min-height:64px;font-weight:600}
        """)
        box=QVBoxLayout(self);box.setContentsMargins(26,24,26,24);box.setSpacing(13)
        def label(t,style):
            l=QLabel(t);l.setObjectName(style);l.setWordWrap(True);l.setTextFormat(Qt.TextFormat.PlainText);box.addWidget(l);return l
        def button(layout,t,fn,style=''):
            b=QPushButton(t);b.setObjectName(style);b.clicked.connect(fn);layout.addWidget(b);return b
        label('COVE     /     APPS','badge')
        label('Windows Installer','title')
        label('Pick a trusted Windows installer or Linux AppImage. Windows apps use Wine and can access your files. Some apps won’t work.','sub')
        self.choose=button(box,'Drop a file here or click to browse\n.exe    ·    .msi    ·    .AppImage',self.browse,'drop')
        self.msg=label('Only run apps from sources you trust. Installed Windows programs can be added to your application menu.','sub')
        row=QHBoxLayout();box.addLayout(row)
        self.pin=button(row,'Add installed .exe to menu',self.shortcut)
        row=QHBoxLayout();box.addLayout(row);row.addStretch()
        button(row,'Close',self.close)
        self.go=button(row,'Install',self.start,'primary');self.go.setEnabled(False)
        self.setAcceptDrops(True);self.path=None;self.busy=False
        self.proc=QProcess(self);self.proc.finished.connect(self.finished)
        self.proc.errorOccurred.connect(self.error)
        self.proc.setStandardOutputFile(QProcess.nullDevice());self.proc.setStandardErrorFile(QProcess.nullDevice())
    def dragEnterEvent(self,e):
        urls=e.mimeData().urls()
        if not self.busy and len(urls)==1 and urls[0].isLocalFile():e.acceptProposedAction()
    def dropEvent(self,e):
        if not self.busy:self.select(Path(e.mimeData().urls()[0].toLocalFile()));e.acceptProposedAction()
    def browse(self):
        f,_=QFileDialog.getOpenFileName(self,'Choose an installer',str(home/'Downloads'),'Applications (*.exe *.EXE *.msi *.MSI *.AppImage *.appimage);;All files (*)')
        if f:self.select(Path(f))
    def select(self,p):
        self.path=None;self.go.setEnabled(False)
        try:
            p=p.absolute();ext=validate(p)
        except (OSError,ValueError) as err:
            self.choose.setText('Choose another file');self.msg.setText(str(err));return
        self.path=p;self.choose.setText(p.name[:52]+'\nClick to change')
        self.msg.setText(str(p));self.go.setText('Add to menu' if ext=='.appimage' else 'Run installer');self.go.setEnabled(True)
    def shortcut(self):
        f,_=QFileDialog.getOpenFileName(self,'Choose the installed program',str(prefix/'drive_c' if prefix.exists() else home),'Windows program (*.exe *.EXE)')
        if f:self.save(Path(f))
    def save(self,p):
        name,ok=QInputDialog.getText(self,'Application menu','Name in the application menu',text=p.stem)
        if ok:
            try:add_app(p,name)
            except (OSError,ValueError) as e:self.msg.setText(str(e));return
            self.msg.setText('Added to the application menu. Search for '+name+' to open it.');self.go.setEnabled(False)
    def lock(self,b):
        self.busy=b
        for w in (self.pin,self.go,self.choose):w.setEnabled(not b)
    def start(self):
        if not self.path or self.busy:return
        try:kind=validate(self.path)
        except (ValueError,OSError) as e:self.msg.setText(str(e));return
        if kind=='.appimage':
            if not Path('/usr/lib64/libfuse.so.2').exists():
                if QMessageBox.question(self,'AppImage support','Install Fedora’s FUSE library for AppImages?')!=QMessageBox.StandardButton.Yes:return
                if subprocess.call(['/usr/bin/pkexec','/usr/bin/dnf','install','-y','fuse-libs'],cwd='/'):
                    self.msg.setText('AppImage support could not be installed. Check your connection and try again.');return
            self.save(self.path);return
        needs=not Path(wine).exists()
        text=('Fedora will first ask to install Wine. ' if needs else '')+'Run this file with access to your account? Only continue if you trust its source.\n\n'+str(self.path)
        if QMessageBox.question(self,'Confirm installer',text,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        self.lock(True);self.bootstrap=needs
        if needs:
            self.msg.setText('Installing Wine from Fedora…')
            self.proc.setWorkingDirectory('/')
            self.proc.start('/usr/bin/pkexec',['/usr/bin/dnf','install','-y','wine'])
        else:self.execute()
    def execute(self):
        self.bootstrap=False
        try:
            validate(self.path);prefix.mkdir(parents=True,exist_ok=True)
        except (ValueError,OSError) as e:self.lock(False);self.msg.setText(str(e));return
        env=self.proc.processEnvironment().systemEnvironment()
        env.insert('WINEPREFIX',str(prefix));self.proc.setProcessEnvironment(env)
        self.proc.setWorkingDirectory(str(self.path.parent))
        self.msg.setText('Follow the installer window. The first launch may take a minute.')
        self.proc.start(wine,command(self.path)[1:])
    def error(self,err):
        if err==QProcess.ProcessError.FailedToStart:
            self.lock(False);self.msg.setText('Could not start. '+self.proc.errorString())
    def finished(self,code,status):
        if self.bootstrap and code==0 and Path(wine).exists():self.execute();return
        self.lock(False)
        if self.bootstrap:self.msg.setText('Wine setup was cancelled or failed. Check your connection and try again.')
        elif code or status!=QProcess.ExitStatus.NormalExit:self.msg.setText('Installer closed with code '+str(code)+'. It may have been cancelled or may be incompatible with Wine.')
        else:self.msg.setText('Installer closed. Search the application menu. If the app is missing, use “Add installed .exe to menu”.')
    def closeEvent(self,e):
        if self.busy:e.ignore();self.msg.setText('Finish or cancel the installer window before closing.')
        else:e.accept()
if __name__=='__main__':
    app=QApplication(sys.argv)
    if os.geteuid()==0:sys.exit('Run as your desktop user.')
    if len(sys.argv)==3 and sys.argv[1]=='--open':
        try:reopen(sys.argv[2])
        except (OSError,ValueError) as error:QMessageBox.warning(None,'Cove',str(error));sys.exit(1)
    w=Picker()
    if len(sys.argv)==2:w.select(Path(sys.argv[1]))
    w.show();sys.exit(app.exec())
