#!/bin/bash
# Run from the extracted directory in an administrator's session.
set -euo pipefail
cd -- "$(dirname -- "$0")"
user=${1:-}
if [[ -z "$user" ]]; then user=$(kdialog --inputbox "Which existing Fedora account should see Cove on its next KDE login? Enter the short username.") || exit 0; fi
[[ "$user" =~ ^[a-z_][a-z0-9_-]*$ ]] && id "$user" >/dev/null && [[ $(id -u "$user") -ge 1000 ]] || { echo "Choose a regular Fedora account."; exit 1; }
if [[ $(id -un) == "$user" ]]; then cmd=(); else cmd=(pkexec --user "$user"); fi
tar -cf - --exclude='__pycache__' -- Cove.png Cove.svg controls.py switch.js 'Prepare First Login.sh' 'Read me.txt' 'Set Up Cove.sh' Welcome.html common.py engine.py extras.py games.py windows.py forcequit.py places.py installer.py portable.py gtk_trial.py hover.qml icons labels.py layout.js plugins setup.py source themes | "${cmd[@]}" /bin/bash -c '
set -eu
umask 077
cd "$HOME"
dest="$HOME/.local/share/cove-welcome"
file="$HOME/.config/autostart/org.cove.welcome.desktop"
if [[ -e "$dest" || -e "$file" || -d "$HOME/.local/state/cove-desktop/original" ]]; then echo "Cove is already present."; exit 1; fi
mkdir -p "$dest" "$HOME/.config/autostart"
tar -xf - -C "$dest" --no-same-owner
printf "[Desktop Entry]\nType=Application\nName=Cove first sign-in\nOnlyShowIn=KDE;\nExec=/bin/bash \"%s/Set Up Cove.sh\" welcome\n" "$dest" > "$file"
'
kdialog --msgbox "Cove will open at the next KDE sign-in for $user. Nothing is installed until setup is confirmed."
