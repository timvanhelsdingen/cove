#!/usr/bin/python3
import sys
sys.dont_write_bytecode=True
import engine as E
from common import *
from PyQt6.QtWidgets import (QApplication,QWidget,QLabel,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,QCheckBox,QComboBox,QPushButton,QMessageBox,QProgressBar,QScrollArea,QSizePolicy)
from PyQt6.QtCore import Qt,QThread,pyqtSignal,QTimer,QUrl
from PyQt6.QtGui import QPixmap,QDesktopServices,QIcon
import traceback,fcntl
app=QApplication(sys.argv)
app.setApplicationName('Cove')
app.setStyle('Fusion')
app.setWindowIcon(QIcon.fromTheme('preferences-desktop'))
app.setStyleSheet('''
QWidget { background:#faf9fd; color:#27233a; font: 15px "Noto Sans"; }
QLabel {background:transparent;}
QLabel#heading { font-size:29px;font-weight:700;letter-spacing:-0.8px; }
QLabel#kicker { font-size:12px; font-weight:700;letter-spacing:1.6px;color:#684699; }
QLabel#sub { font-size:14px;color:#594f69; }
QLabel#small { font-size:13px;color:#615773; }
QLabel#section { font-size:16px; font-weight:650; }
QPushButton, QComboBox { background:#eeebf7; border:1px solid #e1dced; border-radius:10px; padding:10px 15px; font-weight:600; }
QPushButton:hover {background:#e5def6;}
QPushButton#primary { background:#593895; color:white; border:1px solid #593895;}
QPushButton#primary:hover { background:#724bb5; }
QPushButton#restore {color:#963e4a;}
QCheckBox {spacing:10px;padding:4px 0;}
QCheckBox::indicator {height:19px;width:19px;}
QProgressBar {background:#e2ddef;border:0;border-radius:4px;height:8px;}
QProgressBar::chunk {background:#7151b4;border-radius:4px;}
QScrollArea {border:0;}
QToolTip {color:#27233a;background:white;}
''')
class Job(QThread):
    message=pyqtSignal(str)
    def __init__(self,fn):
        super().__init__()
        self.fn=fn
        self.error=''
        self.notes=[]
    def run(self):
        E.report=self.message.emit
        try:self.notes=self.fn() or []
        except Exception as x:
            self.error=str(x)
            traceback.print_exc()
            try:
                log=state/'setup-error.log'
                log.write_text(traceback.format_exc())
                self.error+='\n\nDetails saved in '+str(log)
            except OSError:
                pass
class Wizard(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Cove  •  Fedora KDE')
        self.resize(790,min(740,app.primaryScreen().availableGeometry().height()-48))
        self.setMinimumSize(610,480)
        self.job=None
        self.options=dict(mode='mac',frames=True,glance=True,gtk=True,badges=True,zoom=True,natural=False,proton=False,updates=False,apps=['Brave','Steam','Discord','Battle.net','VLC'])
        self.outer=QVBoxLayout(self); self.outer.setContentsMargins(0,0,0,0);self.outer.setSpacing(0)
        self.banner=QLabel();self.banner.setFixedHeight(146);self.outer.addWidget(self.banner)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);self.outer.addWidget(self.scroll,1)
        bottom=QWidget();self.nav=QHBoxLayout(bottom);self.nav.setContentsMargins(32,12,32,22);self.outer.addWidget(bottom)
        self.page('manage' if backup.exists() else 'start')
    def resizeEvent(self,ev):
        img=QPixmap(str(base/'Cove.png')).scaledToWidth(self.width(),Qt.TransformationMode.SmoothTransformation)
        self.banner.setPixmap(img.copy(0,max(0,int(img.height()*.53)-73),img.width(),146))
    def label(self,text,style='sub'):
        w=QLabel(text);w.setWordWrap(True);w.setObjectName(style);w.setTextFormat(Qt.TextFormat.PlainText);self.body.addWidget(w);return w
    def button(self,name,fn,style='',nav=True):
        w=QPushButton(name);w.setObjectName(style);w.clicked.connect(lambda:fn())
        (self.nav if nav else self.body).addWidget(w)
        return w
    def check(self,key,text):
        cb=QCheckBox(text); cb.setChecked(self.options[key]);cb.toggled.connect(lambda b:self.options.update({key:b}));self.body.addWidget(cb)
    def title(self,tag,title,sub):
        self.label(tag,'kicker');self.label(title,'heading');self.label(sub);self.body.addSpacing(8)
    def page(self,which):
        while self.nav.count():
            el=self.nav.takeAt(0)
            if el.widget():el.widget().deleteLater()
        host=QWidget();self.body=QVBoxLayout(host);self.body.setContentsMargins(34,22,34,10);self.body.setSpacing(8)
        self.scroll.setWidget(host)
        go=lambda dest:lambda:self.page(dest)
        if which=='start':
            self.title('COVE     /     01    DESKTOP','Make this desktop yours','Start with a floating dock, folder columns, left-side window controls and a top bar on every connected screen.')
            self.label('Keyboard','section')
            cb=QComboBox()
            cb.addItems(['NuPhy in Mac mode  ·  Command for shortcuts','Windows mode  ·  Left Alt for shortcuts','Keep current keys and global shortcuts'])
            modes=['mac','windows','keep']
            cb.setCurrentIndex(modes.index(self.options['mode']))
            cb.currentIndexChanged.connect(lambda i:self.options.update(mode=modes[i]))
            self.body.addWidget(cb)
            self.label('The first two options add a Gaming Keyboard switch to the dock. Use it before launching a game to restore normal Ctrl and Alt behavior.','small')
            self.check('natural','Reverse scrolling on connected mice and touchpads')
            self.check('zoom','Magnify dock icons on hover')
            self.check('frames','Add KDE title bars to regular desktop apps and Battle.net')
            self.check('gtk','Match the buttons in compatible GTK apps')
            self.button('Later',self.close);self.nav.addStretch();self.button('Choose apps  →',go('apps'),'primary')
        elif which=='apps':
            self.title('COVE     /     02    APPS','Choose your library','Missing selections install from Flathub for this account. Games and sign-ins stay yours to manage.')
            grid=QGridLayout();self.body.addLayout(grid)
            for i,name in enumerate(E.packages):
                cb=QCheckBox('Brave  ·  default browser' if name=='Brave' else 'Battle.net' if name=='Battle.net' else name)
                cb.setChecked(name in self.options['apps'])
                cb.toggled.connect(lambda b,n=name:self.options['apps'].append(n) if b else self.options['apps'].remove(n))
                grid.addWidget(cb,i//2,i%2)
            self.check('proton','Use Steam Proton Experimental for Battle.net when both are selected')
            self.label('With Proton, download the official Blizzard installer first. Otherwise Cove uses Lutris.','small')
            self.label('Heroic opens Epic and GOG libraries. Krita is for drawing. Pika Backup stays off until you choose a destination.','small')
            self.body.addSpacing(4);self.label('Files and maintenance','section')
            self.check('glance','Preview files with Space  ·  KDEGlance')
            self.check('badges','Show color labels directly on files and folders')
            self.check('updates','Allow Discover to install updates automatically')
            self.button('←  Desktop',go('start'));self.nav.addStretch();self.button('Review setup  →',go('review'),'primary')
        elif which=='review':
            self.title('COVE     /     03    REVIEW','Ready to set up Cove?','Finish Fedora’s welcome screen and save your work. Close Dolphin windows. Sign out and back in after setup to load the dock effects.')
            o=self.options
            self.label('Desktop and keyboard','section')
            self.label('Your panels, wallpaper, file browser and window layout will change. '+{'mac':'Command and Ctrl swap on all keyboards.','windows':'Left Alt and left Ctrl swap on all keyboards.','keep':'Your key positions stay as they are.'}[o['mode']])
            self.label('Downloads','section')
            self.label(('Flathub for this user  •  '+', '.join('Brave (default browser)' if a=='Brave' else a for a in o['apps']) if o['apps'] else 'No Flathub downloads.')+('  KDEGlance 2.1.1 uses a checksum-verified third-party RPM from GitHub. Approve the administrator prompt to install it system-wide.' if o['glance'] else ''))
            if {'Battle.net','Steam'} & set(o['apps']):
                if E.games.use_proton(o):
                    self.label('Cove installs Steam from Flathub. Open Battle.net from the dock to set up Proton Experimental and select Blizzard’s installer. New clients use software rendering.','small')
                else:self.label('Fedora may ask to install controller rules and Vulkan tools. Steam manages Proton.'+(' The Lutris Battle.net installer opens after setup. Close the first Blizzard login window, then reopen Battle.net from the dock.' if 'Battle.net' in o['apps'] else ''),'small')
            self.label('Your way back','section')
            self.label('Cove Manager can restore the saved desktop. Apps, Flathub, file tags and personal data stay in place. No backup schedule is enabled.')
            self.button('←  Apps',go('apps'));self.nav.addStretch();self.button('Set up Cove',lambda:self.work('install'),'primary')
        elif which=='manage':
            self.title('COVE     /     SETTINGS','Your desktop','Open the guide, switch keyboards, repair this layout or return to the desktop you saved.')
            self.button('Open the quick guide',self.guide,nav=False)
            if E.db()['options']['mode']!='keep':self.button('Switch gaming keyboard',self.flip,nav=False)
            self.button('Cove Installer',lambda:subprocess.Popen(['/usr/bin/python3','-B',str(E.program/'installer.py')]),nav=False)
            self.button('Default applications',lambda:subprocess.Popen(['kcmshell6','kcm_componentchooser']),nav=False)
            self.button('External drives and automatic mounting',lambda:subprocess.Popen(['kcmshell6','kcm_device_automounter']),nav=False)
            self.label('Repair reapplies the saved choices and retries missing apps. Both repair and restore replace later panel and Dolphin customizations.','small')
            self.button('Restore desktop',lambda:self.work('restore'),'restore');self.nav.addStretch();self.button('Repair',lambda:self.work('repair'));self.button('Done',self.close,'primary')
        elif which=='busy':
            self.title('COVE     /     WORKING','Setting things up','Leave this window open. Large apps can take a while. If prompted, review the package installation.')
            self.status=self.label('Checking your desktop…','section')
            bar=QProgressBar();bar.setRange(0,0);bar.setTextVisible(False);self.body.addWidget(bar)
        elif which=='finish':
            failed=bool(self.job.error)
            title='Setup needs attention' if failed else ('Desktop restored' if self.action=='restore' else 'Your desktop is ready')
            self.title('COVE     /     FINISH',title,self.job.error if failed else 'Sign out and back in when convenient. Open Cove Manager from the application menu to make changes.' if self.action!='restore' else 'Sign out and back in to finish. Your games, files and apps are still here.')
            if not failed and self.action=='install' and 'Battle.net' in self.options['apps'] and E.battle.exists() and not E.games.use_proton(self.options):
                self.label('Battle.net opens through Lutris. Finish installation, close the first Blizzard login window and launch Battle.net again to sign in.','small')
                subprocess.Popen(['/usr/bin/python3','-B',str(E.program/'games.py'),'--setup'],start_new_session=True)
            if not failed and self.action!='restore' and (E.exists('com.valvesoftware.Steam') or E.exists('steam')):
                self.button('Open Steam',lambda:subprocess.Popen(['flatpak','run','com.valvesoftware.Steam'] if E.exists('com.valvesoftware.Steam') else ['steam']),nav=False)
            for note in self.job.notes:self.label(note,'small')
            if failed:self.button('Back',go('manage' if backup.exists() else 'start'))
            elif self.action!='restore':self.button('Open the guide',self.guide)
            self.nav.addStretch();self.button('Close',self.close,'primary')
        self.body.addStretch()
    def guide(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(base/'Welcome.html')))
    def work(self,action):
        if action!='install':
            prompt='Restore the saved layout and restart Plasma?' if action=='restore' else 'Reapply the saved Cove layout? Sign out and back in afterward.'
            if QMessageBox.question(self,'Cove',prompt+' Later customizations can be lost. Apps and personal files stay installed.')!=QMessageBox.StandardButton.Yes:return
        self.action=action
        self.page('busy')
        self.job=Job(E.restore if action=='restore' else lambda:E.apply(E.db()['options'] if action=='repair' else self.options,action=='repair'))
        self.job.message.connect(self.status.setText)
        self.job.finished.connect(lambda:self.page('finish'))
        self.job.start()
    def flip(self):
        game=(state/'keyboard').read_text()!='game'
        try:
            E.keyboard(game,E.db())
            QMessageBox.information(self,'Cove','Gaming keys are on. Ctrl and Alt work normally.' if game else 'Desktop shortcuts are back on.')
        except Exception as exc: QMessageBox.warning(self,'Cove',str(exc))
    def closeEvent(self,ev):
        if self.job and self.job.isRunning():ev.ignore()
        else:ev.accept()
if __name__=='__main__':
    state.mkdir(parents=True,exist_ok=True)
    lock=(state/'setup.lock').open('w')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        QMessageBox.information(None,'Cove','Cove Manager is already open.');sys.exit()
    wiz=Wizard()
    if 'keyboard' in sys.argv and backup.exists():wiz.flip()
    else:
        wiz.show()
        sys.exit(app.exec())
