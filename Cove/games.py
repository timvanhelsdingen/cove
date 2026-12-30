"""Gaming helpers for the signed-in desktop user."""
from common import *
import re

def dependencies():
    needs=[p for p in ('steam-devices','vulkan-tools') if subprocess.run(['rpm','-q',p],stdout=subprocess.DEVNULL).returncode]
    notes=[]
    if needs:
        try:
            subprocess.run(['pkexec','/usr/bin/dnf','install','-y',desktop_excludes,*needs],check=True)
        except (OSError,subprocess.CalledProcessError):
            notes.append('Could not install '+', '.join(needs)+'. Use Repair to retry.')
    try:
        result=subprocess.run(['vulkaninfo','--summary'],capture_output=True,text=True,timeout=25,env=dict(os.environ,LC_ALL='C'))
        if result.returncode or not re.search(r'deviceType\s*=\s*(?:PHYSICAL_DEVICE_TYPE_)?(?:DISCRETE|INTEGRATED|VIRTUAL)_GPU',result.stdout):
            notes.append('No hardware Vulkan device detected. Check the graphics driver before starting games.')
    except (OSError,subprocess.TimeoutExpired):
        notes.append('Vulkan check unavailable. Graphics support is unverified.')
    return notes

def route(output):
    rows=json.loads(output)
    if not isinstance(rows,list):raise ValueError()
    return 'lutris:rungame/battlenet' if any(r.get('slug')=='battlenet' for r in rows) else 'lutris:install/battlenet'

def ensure_flatpak_umu(cmd):
    # Direct install URIs skip the Lutris main window's runtime updater.
    runtime = home/'.var/app/net.lutris.Lutris/data/lutris/runtime'
    def ready():
        return any(os.access(runtime/'umu'/name, os.X_OK)
                   for name in ('umu-run', 'umu_run.py'))
    if ready():
        return True
    # Some builds ship umu directly inside the sandbox.
    probe = ['flatpak', 'run', '--command=sh', 'net.lutris.Lutris', '-c',
             'command -v umu-run >/dev/null || test -x /app/share/umu/umu-run || test -x /usr/share/umu/umu-run']
    if subprocess.run(probe, timeout=15).returncode == 0:
        return True
    subprocess.Popen(cmd, start_new_session=True)
    if shutil.which('notify-send'):
        subprocess.run(['notify-send', 'Cove', 'Preparing Proton in Lutris. Leave Lutris open until Battle.net setup starts.'],
                       check=False)
    for _ in range(120):
        time.sleep(1)
        if ready():
            return True
    return False

def launch(auto=False):
    if shutil.which('lutris'):cmd=['lutris']
    else:cmd=['flatpak','run','net.lutris.Lutris']
    try:
        uri=route(run(*cmd,'--list-games','--installed','--json'))
    except (OSError,ValueError,AttributeError,subprocess.SubprocessError):
        uri='lutris:battlenet'
    if auto and uri=='lutris:rungame/battlenet':return
    try:
        if cmd[0]=='flatpak' and uri!='lutris:rungame/battlenet' and not ensure_flatpak_umu(cmd):
            subprocess.run(['kdialog','--error','Lutris has not finished downloading the umu Proton launcher. Check the connection, leave Lutris open to finish updating, then open Battle.net again.'])
            return
        subprocess.run([*cmd,uri],check=True)
    except (OSError,subprocess.SubprocessError):
        subprocess.run(['kdialog','--error','Lutris could not open Battle.net. Try Repair in Cove Settings or open Lutris and search for Battle.net.'])

if __name__=='__main__':launch('--setup' in sys.argv)
