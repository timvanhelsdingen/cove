# Cove for Fedora KDE

Cove adds a Mac-style desktop to a regular Fedora KDE installation. You can switch layouts, change the dock and window controls, and choose light or dark mode in Cove Manager.

## Set up a PC

1. Install [Fedora KDE](https://fedoraproject.org/kde/), update it in Discover and restart.
2. Download **Cove-Setup-Fedora-45.sh** from [Releases](https://github.com/timvanhelsdingen/cove/releases) or copy it from a trusted USB drive. You only need this one file.
3. Sign in to the account that will use Cove. In Dolphin, right-click the file, open **Properties → Permissions** and allow execution. Double-click the file and choose **Execute**.
4. Review the keyboard, desktop and app choices. Close Dolphin, apply the settings and sign out and back in.

The release is private. Anyone with a copy of the installer can run it without GitHub access. If using a source checkout, run `bash "Cove/Set Up Cove.sh"` instead.

Run setup as the desktop user. It may ask for administrator approval to install dependencies. To prepare setup for another account, see the [first-login guide](Cove/Read%20me.txt).

**Compatibility** — Targets Fedora 45 KDE on x86-64 with Plasma 6.8.4, Qt 6.12 and Dolphin 26.12. The bundled Dolphin plugins are version-sensitive. A complete fresh-install test is still pending. Try a fresh account first.

## What’s included

- A top bar, magnifying dock, optional left-side window controls and keyboard shortcuts.
- Dolphin column browsing, color labels, Space preview and an Applications folder.
- Optional gaming and everyday apps, including Steam, Discord, Battle.net via Lutris and Spotify.
- Cove Installer for Flatpak search and downloaded packages, plus a shortcut to KDE Discover.
- Force Quit for managing windows and applications.

## Restore

Open Cove Manager and choose Restore. This can overwrite later panel and Dolphin changes. Installed software, Flathub and file tags remain. The saved desktop settings are not a backup of personal files. See the [guide](Cove/Read%20me.txt) for recovery instructions.

## Build the installer and ZIP packages

From a Git checkout, run `python3 scripts/package.py`. It checks Python and Bash syntax and builds the full setup and two standalone tools under `dist/`. The single-file launcher verifies and unpacks the full ZIP in a temporary directory, runs the wizard and removes the temporary files on exit. Run `bash dist/Cove-Setup-Fedora-45.sh --verify` to check the payload without starting setup. The full package uses tracked files under `Cove/`. Stage new files before packaging. The standalone tools reuse the same Python modules.

The two prebuilt x86-64 Dolphin plugins ship alongside their [source](Cove/source). See the [badge build notes](Cove/Read%20me.txt) and [KDEGlance patch notes](Cove/source/columnhook/README.txt). The ZIP builder does not recompile native code.

## Credits

Cove scripts and the badge plugin are supplied under [GPL-3.0](LICENSE). WhiteSur resources by Vince Liuice and contributors include their source and license in [themes](Cove/themes). The adapted KDEGlance integration retains its [upstream license](Cove/source/columnhook/COPYING).
