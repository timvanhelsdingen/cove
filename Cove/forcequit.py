#!/usr/bin/python3
"""Small KDE tray menu for ending unresponsive user processes."""

import os
import re
import subprocess
import sys
from pathlib import Path

import gi
import psutil
gi.require_version("Gio", "2.0")
from gi.repository import Gio
from PyQt6.QtCore import QLockFile, QSortFilterProxyModel, Qt
from PyQt6.QtGui import QIcon, QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QSystemTrayIcon,
    QTableView,
    QVBoxLayout,
)


COMPAT = str(Path.home()/'.local/share/Steam/steamapps/compatdata/4242424242')
def has_battle_launcher():
    icons = Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')/'icons/hicolor'
    return any((icons/name).is_file() for name in ('256x256/apps/battlenet-proton.png',
                                                   'scalable/apps/battlenet-proton.svg'))

SELF = os.getpid()
PROTECTED = {SELF}
try:
    PROTECTED.update(parent.pid for parent in psutil.Process(SELF).parents())
except psutil.Error:
    pass


def user_processes():
    """Return processes owned by this user, excluding the tray itself."""
    for proc in psutil.process_iter(["pid", "name", "username", "cmdline", "create_time"]):
        try:
            if proc.pid not in PROTECTED and proc.uids().real == os.getuid() and proc.name() not in EXCLUDE:
                yield proc
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue


def same_process(proc, born):
    try:
        return proc.create_time() == born and proc.uids().real == os.getuid()
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return False


def is_battle_client(proc):
    """Match the direct Proton client even after Chromium renames its threads."""
    try:
        args = proc.cmdline()
        if not args:
            return False
        path = args[0].replace(chr(92), '/').casefold()
        return (path.endswith(('/battle.net/battle.net.exe', '/battle.net/battle.net launcher.exe'))
                and proc.environ().get('STEAM_COMPAT_DATA_PATH', '').rstrip('/') == COMPAT)
    except psutil.Error:
        return False


def battle_processes():
    """Only Battle.net client processes, never the Steam container or games."""
    result = []
    for proc in psutil.process_iter(['name', 'create_time']):
        try:
            born = proc.info['create_time']
            if allowed(proc, born) and is_battle_client(proc):
                result.append((proc.pid, born, proc.name()))
        except psutil.Error:
            continue
    return result


def process_tree(pid, born):
    """Snapshot a chosen process and descendants, retaining creation times."""
    try:
        parent = psutil.Process(pid)
        if not allowed(parent, born):
            return []
        children = parent.children(recursive=True)
        result = [(child.pid, child.create_time(), child.name()) for child in children if allowed(child,child.create_time())]
        if any(child.pid in PROTECTED for child in children):
            return []
        result.append((parent.pid, born, parent.name()))
        return result
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return []


def kill_snapshot(snapshot):
    killed = 0
    errors = []
    # Children come first; a Proton launcher container comes last.
    for pid, born, _name in snapshot:
        if pid in PROTECTED:
            continue
        try:
            proc = psutil.Process(pid)
            if allowed(proc, born):
                try:
                    fd=os.pidfd_open(pid)
                    try:
                        if not allowed(psutil.Process(pid),born):continue
                        signal.pidfd_send_signal(fd,signal.SIGKILL)
                    finally:os.close(fd)
                except ProcessLookupError:continue
                except OSError:errors.append(str(pid));continue
                killed += 1
        except psutil.NoSuchProcess:
            pass
        except psutil.AccessDenied:
            errors.append(str(pid))
    return killed, errors


def flatpak_id(pid):
    try:
        cgroup = Path(f"/proc/{pid}/cgroup").read_text()
    except (OSError, UnicodeError):
        return ""
    match = re.search(r"app-flatpak-(.+?)(?:-\d+\.scope|@[^/]+\.service)", cgroup)
    return match.group(1) if match else ""


import json,tempfile,uuid
from PyQt6.QtCore import QTimer
from gi.repository import GLib
BUS='org.kde.KWin'
IF='org.cove.ForceQuit'
def kwin(path,iface,method,sig='',*args):
    return Gio.bus_get_sync(Gio.BusType.SESSION,None).call_sync(BUS,path,iface,method,GLib.Variant('('+sig+')',args),None,Gio.DBusCallFlags.NONE,1200,None).unpack()
def script(name,source):
    with tempfile.NamedTemporaryFile(mode='w',suffix='.js',dir=os.environ['XDG_RUNTIME_DIR']) as f:
        f.write(source);f.flush()
        index,=kwin('/Scripting','org.kde.kwin.Scripting','loadScript','ss',f.name,name)
        if index<0:raise ValueError('KWin refused the window list')
        kwin('/Scripting/Script'+str(index),'org.kde.kwin.Script','run')
def unload(name):
    try:kwin('/Scripting','org.kde.kwin.Scripting','unloadScript','s',name)
    except GLib.Error:pass
class Windows:
    def __init__(self,accept):
        self.accept=accept
        self.bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
        self.name='covequit'+uuid.uuid4().hex
        iface=Gio.DBusNodeInfo.new_for_xml('<node><interface name="org.cove.ForceQuit"><method name="List"><arg type="s" direction="in"/></method></interface></node>')
        self.path='/'+self.name
        self.reg=self.bus.register_object(self.path,iface.interfaces[0],self.receive,None,None)
    def receive(self,bus,sender,path,iface,method,params,inv):
        inv.return_value(None)
        if sender==self.owner:self.accept(json.loads(params.unpack()[0]))
    def start(self):
        self.owner,=self.bus.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus','GetNameOwner',GLib.Variant('(s)',(BUS,)),None,Gio.DBusCallFlags.NONE,1200,None).unpack()
        script(self.name, """
function send(){
 const rows=[];
 for(const w of workspace.windowList()){
   if (!w.normalWindow || w.skipTaskbar || !w.pid || w.pid<=1) continue;
   rows.push([w.pid,String(w.desktopFileName||''),String(w.resourceClass||''),!!w.unresponsive,String(w.internalId),String(w.caption||"").slice(0,512)]);
 }
 callDBus('%s','%s','org.cove.ForceQuit','List',JSON.stringify(rows));
}
function watch(w){ if(w.captionChanged) w.captionChanged.connect(send); if(w.unresponsiveChanged) w.unresponsiveChanged.connect(send); }
for(const w of workspace.windowList()) watch(w);
workspace.windowAdded.connect(function(w){watch(w);send()});
workspace.windowRemoved.connect(send);
send();
""" % (self.bus.get_unique_name(),self.path))
    def stop(self):
        unload(self.name);self.bus.unregister_object(self.reg)

from PyQt6.QtCore import QEventLoop
from html import escape
def snapshot_windows():
    loop=QEventLoop()
    data=[]
    def receive(rows):
        data.append(rows);loop.quit()
    probe=None
    try:
        probe=Windows(receive);probe.start()
        timer=QTimer();timer.setSingleShot(True);timer.timeout.connect(loop.quit);timer.start(1600)
        if not data:loop.exec()
        return data[-1] if data else None
    except (GLib.Error,OSError,ValueError,KeyError):return None
    finally:
        if probe:probe.stop()

from PyQt6.QtCore import QSize, QStandardPaths
from PyQt6.QtWidgets import QHBoxLayout,QTreeWidget,QTreeWidgetItem,QAbstractItemView
from PyQt6.QtNetwork import QLocalServer,QLocalSocket
from PyQt6.QtGui import QKeySequence,QShortcut,QColor
import signal
EXCLUDE={'plasmashell','kwin_wayland','kwin_x11','systemd','kded6','ksmserver','Xwayland','kscreenlocker_greet','startplasma-wayland','dbus-broker','kglobalacceld','plasma_session'}
def allowed(p,born):
    try:return p.pid>1 and p.pid not in PROTECTED and same_process(p,born) and p.name() not in EXCLUDE
    except psutil.Error:return False

def group(rows):
    groups={}
    for pid,desktop,cls,hung,win,caption in rows:
        try:
            p=psutil.Process(pid);born=p.create_time()
            if not allowed(p,born):continue
            if pid==SELF or p.name()=='force-quit-tray':continue
            ident=desktop.removesuffix('.desktop')
            entry=None
            for key in (ident,cls,cls.lower(),flatpak_id(pid)):
                if key and '/' not in key:
                    try:entry=Gio.DesktopAppInfo.new(key+'.desktop')
                    except (GLib.Error,ValueError,TypeError):continue
                    if entry:break
            name=entry.get_name() if entry else cls or ident or p.name()
            if name in ('Force Quit','Cove Force Quit'):continue
            if name=='Brave Web Browser':name='Brave'
            if 'battlenet' in re.sub('[^a-z0-9]','',name.lower()):name='Battle.net'
            ico=entry.get_string('Icon') if entry else ''
            key=(entry.get_id() if entry else str(pid),p.name())
            if is_battle_client(p):
                key=('org.cove.battlenet.desktop','Battle.net')
                name='Battle.net'
                ico='battlenet-proton'
            rec=groups.setdefault(key,dict(name=name,icon=ico or ident or cls.lower(),targets={},details={},windows=[],hung=False))
            rec['targets'][pid]=(pid,born,p.name())
            rec['details'][win]=(' '.join(caption.split()) or name,hung)
            rec['windows'].append((pid,win));rec['hung']|=hung
        except (psutil.Error,GLib.Error,ValueError,TypeError):continue
    return dict(sorted(groups.items(),key=lambda x:(not x[1]['hung'],x[1]['name'].casefold())))

def confirm(parent,title,body):
    m=QMessageBox(parent);m.setTextFormat(Qt.TextFormat.PlainText);m.setWindowTitle('Force Quit')
    m.setText(title);m.setInformativeText(body);m.setIcon(QMessageBox.Icon.Warning)
    cancel=m.addButton(QMessageBox.StandardButton.Cancel)
    end=m.addButton('Force Quit',QMessageBox.ButtonRole.DestructiveRole)
    m.setDefaultButton(cancel);m.setEscapeButton(cancel);m.exec()
    return m.clickedButton()==end

class AppDialog(QDialog):
    def __init__(self,controller):
        super().__init__()
        self.controller=controller;self.source=None;self.records={};self.selected=None;self.asking=False
        self.setWindowTitle('Force Quit Applications');self.setWindowIcon(QIcon.fromTheme('process-stop'))
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint,True)
        self.resize(564,575);self.setMinimumSize(440,390)
        self.setStyleSheet("""
        QDialog{background:#24252a;color:#fafafd}
        QLabel{background:transparent;color:#f6f7fb;font:14px 'Noto Sans'}
        QLabel#heading{font:600 19px 'Noto Sans'}
        QLabel#hint{color:#bfc1cb;font-size:13px}
        QLineEdit{background:#34353b;color:white;padding:8px 11px;border:1px solid #494a53;border-radius:8px;font-size:14px}
        QLineEdit:focus{border:1px solid #699df7}
        QTreeWidget{outline:none;border:1px solid #484950;background:#191a1e;color:#f1f1f5;border-radius:10px;padding:4px;font:14px 'Noto Sans';selection-background-color:#2467c7;selection-color:white}
        QScrollBar:vertical{border:none;background:#191a1e;width:8px;margin:6px 0}
        QScrollBar::handle:vertical{background:#60626b;min-height:28px;border-radius:4px}
        QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
        QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent}
        QTreeWidget::item{height:41px;border:0;padding:0 6px}
        QTreeWidget::item:hover:!selected{background:#2c2e34}
        QTreeWidget::item:selected{background:#245fae;color:white}
        QPushButton{font:500 13px 'Noto Sans';border:1px solid #55565e;color:white;border-radius:8px;background:#414249;padding:7px 13px}
        QPushButton:hover{background:#53555e} QPushButton#force{background:#b73642;border:1px solid #d34753}
        QPushButton#force:hover{background:#d44450} QPushButton:disabled,QPushButton#force:disabled{background:#36373d;border-color:#404147;color:#92939d}
        """)
        outer=QVBoxLayout(self);outer.setContentsMargins(19,18,19,17);outer.setSpacing(11)
        top=QHBoxLayout();outer.addLayout(top)
        title=QLabel('Running applications');title.setObjectName('heading');top.addWidget(title);top.addStretch()
        self.count=QLabel();self.count.setObjectName('hint');top.addWidget(self.count)
        self.search=QLineEdit();self.search.setPlaceholderText('Search apps or window titles');self.search.setClearButtonEnabled(True)
        self.search.addAction(QIcon.fromTheme('edit-find'),QLineEdit.ActionPosition.LeadingPosition);outer.addWidget(self.search)
        self.list=QTreeWidget();self.list.setColumnCount(2);self.list.setRootIsDecorated(True);self.list.setIndentation(19);self.list.setHeaderHidden(True)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.list.setIconSize(QSize(26,26));self.list.setUniformRowHeights(True)
        self.list.header().setStretchLastSection(False)
        self.list.header().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        self.list.header().setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents)
        outer.addWidget(self.list,1)
        self.hint=QLabel('Choose an app. Force quitting can lose unsaved changes.');self.hint.setWordWrap(True);self.hint.setObjectName('hint');outer.addWidget(self.hint)
        bar=QHBoxLayout();outer.addLayout(bar)
        more=QPushButton('More');menu=QMenu(more)
        menu.addAction('Refresh applications',self.refresh)
        menu.addAction('Choose a process…',controller.open_processes)
        menu.addAction('System Monitor',lambda:subprocess.Popen(['plasma-systemmonitor']))
        if has_battle_launcher():menu.addAction('Force quit Battle.net…',controller.kill_battle)
        more.setMenu(menu);bar.addWidget(more);bar.addStretch()
        self.normal=QPushButton('Close Windows');self.force=QPushButton('Force Quit…');self.force.setObjectName('force')
        for b in (more,self.normal,self.force):b.setAutoDefault(False)
        bar.addWidget(self.normal);bar.addWidget(self.force)
        self.search.textChanged.connect(self.filter);self.list.itemSelectionChanged.connect(self.changed);self.list.itemCollapsed.connect(self.changed);self.list.itemExpanded.connect(self.changed)
        self.normal.clicked.connect(self.graceful);self.force.clicked.connect(self.stop_app)
        QShortcut(QKeySequence('Ctrl+F'),self,activated=self.search.setFocus)
        QShortcut(QKeySequence('Ctrl+R'),self,activated=self.refresh)
        self.changed()
    def refresh(self):
        if self.source:self.source.stop();self.source=None
        self.count.setText('Checking…')
        try:
            self.source=Windows(self.update_rows);self.source.start()
        except (GLib.Error,OSError,ValueError,KeyError):
            self.update_rows([]);self.hint.setText('KDE’s window list is unavailable. Use More → Choose a process.')
    def hideEvent(self,event):
        if self.source:self.source.stop();self.source=None
        super().hideEvent(event)
    def update_rows(self,rows):
        if self.asking:return
        old=self.selected
        expanded={tuple(self.list.topLevelItem(i).data(0,Qt.ItemDataRole.UserRole)) for i in range(self.list.topLevelItemCount()) if self.list.topLevelItem(i).isExpanded()}
        scroll=self.list.verticalScrollBar().value()
        self.records=group(rows)
        self.list.blockSignals(True);self.list.clear()
        restore=None
        for key,r in self.records.items():
            n=len(r['windows'])
            state='Not responding' if r['hung'] else (str(n)+' windows' if n!=1 else '1 window')
            item=QTreeWidgetItem([r['name'],state]);item.setData(0,Qt.ItemDataRole.UserRole,list(key))
            icon=r['icon'];ico=QIcon(icon) if icon.startswith('/') else QIcon.fromTheme(icon,QIcon.fromTheme('application-x-executable'))
            item.setIcon(0,ico)
            self.style_row(item,r['hung'])
            self.list.addTopLevelItem(item)
            item.setToolTip(0,'Process IDs  '+', '.join(map(str,r['targets'])))
            item.setData(0,Qt.ItemDataRole.UserRole+1,'')
            if old==self.identity(key,''):restore=item
            if n>1:
                for pid,wid in r['windows']:
                    caption,hung=r['details'][wid]
                    sub=QTreeWidgetItem([caption,'Not responding' if hung else f'PID {pid}'])
                    sub.setData(0,Qt.ItemDataRole.UserRole,list(key))
                    sub.setData(0,Qt.ItemDataRole.UserRole+1,wid)
                    sub.setToolTip(0,Qt.convertFromPlainText(caption) if hasattr(Qt,'convertFromPlainText') else escape(caption))
                    sub.setIcon(0,QIcon.fromTheme('window'))
                    self.style_row(sub,hung);item.addChild(sub)
                    if old==self.identity(key,wid):restore=sub
                item.setExpanded(key in expanded or r['hung'])
        if restore is not None:self.list.setCurrentItem(restore)
        self.list.blockSignals(False);self.filter();self.list.verticalScrollBar().setValue(scroll)
    def style_row(self,item,hung):
        item.setTextAlignment(1,Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
        item.setForeground(1,QColor('#ff9999' if hung else '#b3b6c1'))
    def identity(self,key,wid):
        rec=self.records[key]
        return (key,wid,tuple(sorted((p,rec['targets'][p][1],w) for p,w in rec['windows'] if not wid or w==wid)))
    def filter(self):
        q=self.search.text().strip().casefold();n=0
        for i in range(self.list.topLevelItemCount()):
            item=self.list.topLevelItem(i)
            match=q in item.text(0).casefold()
            hit=any(q in item.child(j).text(0).casefold() for j in range(item.childCount()))
            item.setHidden(not (match or hit))
            if q and (match or hit) and item.childCount():item.setExpanded(True)
            if not item.isHidden():n+=1
        self.count.setText(str(n)+(' app' if n==1 else ' apps'));self.changed()
    def changed(self,*args):
        items=self.list.selectedItems()
        node=items[0] if items else None
        self.selected=None
        if node is not None and not node.isHidden():
            parent=node.parent()
            if parent is None or (not parent.isHidden() and parent.isExpanded()):
                key=tuple(node.data(0,Qt.ItemDataRole.UserRole))
                if key in self.records:self.selected=self.identity(key,node.data(0,Qt.ItemDataRole.UserRole+1))
        self.normal.setEnabled(bool(self.selected));self.force.setEnabled(bool(self.selected))
        self.normal.setText('Close Window');self.force.setText('Force Quit…')
        if not self.selected:
            self.hint.setText('Expand an app to choose one window, or select the app for all its windows.')
            return
        key,wid,ids=self.selected
        rec=self.records[key]
        if len(ids)>1:
            self.normal.setText('Close All');self.force.setText('Force Quit All…')
            self.hint.setText(f'All {len(ids)} windows selected. Expand {rec["name"]} to choose just one.')
        elif self.shared(ids):
            self.force.setEnabled(False)
            self.hint.setText('This process has other windows. Close Window targets just this one. Force Quit would affect the others.')
        else:
            self.hint.setText('Only this window is selected. Force Quit ends its process and can lose unsaved work.')
    def shared(self,ids):
        pids={p for p,_,w in ids};chosen={w for _,_,w in ids}
        return any(p in pids and w not in chosen for r in self.records.values() for p,w in r['windows'])
    def graceful(self):
        if not self.selected:return
        key,wid,chosen=self.selected
        ids=[(p,k) for p,b,k in chosen if current((p,b,''))]
        tag='coveclose'+uuid.uuid4().hex
        try:
            if ids:script(tag,'const ids='+json.dumps(ids)+'; for (const w of workspace.windowList()) {if (w.closeable && ids.some(a=>a[0]===w.pid && a[1]===String(w.internalId))) w.closeWindow();}')
            self.hint.setText('Close requested. Check the app for a save prompt.')
        except (GLib.Error,ValueError,OSError):self.hint.setText('KDE could not request a normal close.')
        finally:unload(tag)
    def stop_app(self):
        if self.asking or not self.selected:return
        key,wid,chosen=self.selected
        if not chosen or self.shared(chosen):return
        rec=self.records[key]
        targets=[rec['targets'][p] for p in sorted({pid for pid,b,w in chosen})]
        if not all(current(t) for t in targets):self.refresh();return
        if wid:
            title='Force quit this '+rec['name']+' window?'
            scope=rec['details'][wid][0][:150]+'\nPID '+str(targets[0][0])
        else:
            title='Force quit '+rec['name']+'?'
            scope=f'All {len(chosen)} windows and their {len(targets)} processes.' if len(chosen)>1 else 'This will end the app process.'
        self.asking=True
        message=''
        try:
            if not confirm(self,title,scope+'\n\nUnsaved changes may be lost.'):return
            # Recheck KWin after confirmation. A disappearing window or a new
            # window on the same PID must never broaden the action.
            fresh=snapshot_windows()
            expected={(p,w) for p,b,w in chosen}
            pids={p for p,w in expected}
            if fresh is None or {(row[0],row[4]) for row in fresh if row[0] in pids}!=expected or not all(current(t) for t in targets):
                message='The window list changed or could not be verified. Nothing was force-quit.'
                return
            killed,errors=kill_snapshot(targets)
            message='Could not end every process.' if errors else ('Force quit requested.' if killed else 'The app already closed.')
        finally:
            self.asking=False
            if self.isVisible():self.refresh()
            if message:QTimer.singleShot(200,lambda:self.hint.setText(message) if self.isVisible() else None)

def current(t):
    try:return allowed(psutil.Process(t[0]),t[1])
    except psutil.Error:return False

class ProcessDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Force Quit a Process")
        self.resize(790, 520)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by name, PID, or executable")
        self.model = QStandardItemModel(0, 3, self)
        self.model.setHorizontalHeaderLabels(["Process", "PID", "Command"])
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.search.textChanged.connect(self.proxy.setFilterFixedString)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.buttons.rejected.connect(self.reject)
        self.force_button = QPushButton("Force Quit Selected…")
        self.force_button.setEnabled(False)
        self.force_button.clicked.connect(self.force_selected)
        self.buttons.addButton(self.force_button, QDialogButtonBox.ButtonRole.ActionRole)
        self.table.selectionModel().selectionChanged.connect(lambda *_: self.force_button.setEnabled(bool(self.table.selectionModel().selectedRows())))
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Choose a process. Its child processes will be ended too."))
        layout.addWidget(self.search)
        layout.addWidget(self.table)
        layout.addWidget(self.buttons)
        self.refresh()

    def refresh(self):
        self.model.removeRows(0, self.model.rowCount())
        for proc in user_processes():
            command = (proc.info.get("cmdline") or [""])[0]
            if not command:
                continue
            name = QStandardItem(proc.info.get("name") or "?")
            name.setData((proc.pid, proc.info["create_time"]), Qt.ItemDataRole.UserRole)
            self.model.appendRow([name, QStandardItem(str(proc.pid)), QStandardItem(command[:500])])

    def force_selected(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        source_row = self.proxy.mapToSource(rows[0]).row()
        item = self.model.item(source_row, 0)
        pid, born = item.data(Qt.ItemDataRole.UserRole)
        snapshot = process_tree(pid, born)
        if not snapshot:
            QMessageBox.information(self, "Process ended", "That process is no longer running.")
            self.refresh()
            return
        answer = QMessageBox.question(self, "Force quit process?", f"Kill {item.text()} (PID {pid}) and {len(snapshot) - 1} child process(es)?\n\nUnsaved work in them will be lost.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        killed, errors = kill_snapshot(snapshot)
        if errors:
            QMessageBox.warning(self, "Some processes remained", f"Killed {killed}. Access denied for PIDs: {', '.join(errors)}")
        self.refresh()


class ForceQuitTray:
    def __init__(self, app):
        self.app = app
        self.tools=Path(__file__).resolve().parent
        if not (self.tools/'controls.py').is_file():
            self.tools=Path.home()/'.local/share/cove-places'
        self.tray = QSystemTrayIcon(QIcon.fromTheme('cove-arch',QIcon(str(self.tools/'Cove.svg'))), app)
        self.tray.setToolTip("Cove Manager")
        self.menu = QMenu()
        self.menu.aboutToShow.connect(self.populate_menu)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.activated)
        self.tray.show()
        self.dialog = None
        self.process_dialog = None

    def activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.manager()

    def manager(self):
        from PyQt6.QtCore import QProcess
        QProcess.startDetached('/usr/bin/python3',['-B',str(self.tools/'controls.py')])

    def populate_menu(self):
        self.menu.clear()
        self.menu.addAction("Cove Manager…", self.manager)
        self.menu.addAction("Force Quit Applications…", self.open_apps)
        if has_battle_launcher():self.menu.addAction("Force quit Battle.net…",self.kill_battle)
        self.menu.addAction("Advanced processes…", self.open_processes)
        self.menu.addAction("Open System Monitor", lambda: subprocess.Popen(["plasma-systemmonitor"], start_new_session=True))
        self.menu.addSeparator()
        self.menu.addAction("Quit Cove tray", self.app.quit)

    def open_apps(self):
        if self.dialog is None or not self.dialog.isVisible():
            if self.dialog is not None:self.dialog.deleteLater()
            self.dialog = AppDialog(self)
            self.dialog.show();self.dialog.refresh()
        else:
            self.dialog.refresh()
            self.dialog.raise_()
            self.dialog.activateWindow()

    def open_processes(self):
        if self.process_dialog is None or not self.process_dialog.isVisible():
            self.process_dialog = ProcessDialog()
            self.process_dialog.show()
        else:
            self.process_dialog.raise_()
            self.process_dialog.activateWindow()

    def kill_battle(self):
        snapshot = battle_processes()
        if not snapshot:
            QMessageBox.information(None, "Battle.net ended", "Battle.net is no longer running.")
            return
        answer = QMessageBox.question(None, "Force quit Battle.net?", f"End {len(snapshot)} Battle.net client processes?\n\nGames and Steam are excluded. Unsaved client changes may be lost.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        # Refresh after the confirmation; each PID is checked against its creation time.
        if set(snapshot) != set(battle_processes()):
            QMessageBox.information(None, "Battle.net changed", "The client changed. Nothing was force-quit. Try again.")
            return
        killed, errors = kill_snapshot(snapshot)
        if errors:
            QMessageBox.warning(None, "Some processes remained", f"Killed {killed}. Access denied for PIDs: {', '.join(errors)}")


def main():
    if '--check' in sys.argv:
        print('Force Quit ready')
        return 0
    app=QApplication(sys.argv)
    app.setApplicationName('Cove Manager');app.setDesktopFileName('force-quit-tray')
    app.setQuitOnLastWindowClosed(False)
    runtime=Path(os.environ['XDG_RUNTIME_DIR'])
    channel=str(runtime/'cove-force-quit')
    lock=QLockFile(str(runtime/f'force-quit-tray-{os.getuid()}.lock'))
    if not lock.tryLock(100):
        if '--tray' not in sys.argv:
            client=QLocalSocket();client.connectToServer(channel)
            if client.waitForConnected(1000):
                client.write(b'show');client.waitForBytesWritten(500);client.disconnectFromServer()
        return 0
    tray=ForceQuitTray(app)
    listener=QLocalServer()
    listener.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    QLocalServer.removeServer(channel)
    if not listener.listen(channel):return 1
    def focus():
        client=listener.nextPendingConnection()
        if client:client.disconnectFromServer();client.deleteLater()
        tray.open_apps()
    listener.newConnection.connect(focus)
    if '--tray' not in sys.argv:QTimer.singleShot(100,tray.open_apps)
    def cleanup():
        if tray.dialog:tray.dialog.close()
        tray.tray.hide();listener.close();lock.unlock()
    app.aboutToQuit.connect(cleanup)
    signal.signal(signal.SIGTERM,lambda *_:app.quit())
    paused=Path(__file__).parent.parent/'pause-places'
    tick=QTimer();tick.timeout.connect(lambda:app.quit() if paused.exists() else None);tick.start(800)
    places=Path(__file__).with_name('places.py')
    if places.is_file():
        refresh=QTimer();refresh.setSingleShot(True)
        def rescan():
            if places.is_file() and not paused.exists():subprocess.Popen(['/usr/bin/python3','-B',str(places)],stdout=subprocess.DEVNULL)
        refresh.timeout.connect(rescan)
        monitor=Gio.AppInfoMonitor.get()
        monitor.connect('changed',lambda *_:refresh.start(1400))
        def monitor_again():
            Gio.AppInfo.get_all()
        refresh.timeout.connect(monitor_again);refresh.start(900)
    return app.exec()
if __name__=='__main__':sys.exit(main())
