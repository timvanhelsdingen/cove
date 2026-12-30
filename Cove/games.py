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

def launch(auto=False):
    if shutil.which('lutris'):cmd=['lutris']
    else:cmd=['flatpak','run','net.lutris.Lutris']
    try:
        uri=route(run(*cmd,'--list-games','--installed','--json'))
    except (OSError,ValueError,AttributeError,subprocess.SubprocessError):
        uri='lutris:battlenet'
    if auto and uri=='lutris:rungame/battlenet':return
    try:
        subprocess.run([*cmd,uri],check=True)
    except (OSError,subprocess.CalledProcessError):
        subprocess.run(['kdialog','--error','Lutris could not open Battle.net. Try Repair in Cove Settings or open Lutris and search for Battle.net.'])

if __name__=='__main__':launch('--setup' in sys.argv)
