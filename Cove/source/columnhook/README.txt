Cove patch for KDEGlance v2.1.1, GPL-3.0-or-later
https://github.com/AlexGraveler/KDEGlance/tree/v2.1.1
On 2026-12-28 Cove changed DolphinAccess::containerOf in dolphinaccess.cpp
to locate the active list via DolphinColumnsView's focus proxy. The original
flat view fallback is preserved. Upstream files from src/core and src/dolphin/hook
are collected here with a standalone build script for Fedora 45 x86_64.
With gcc-c++, qt6-qtbase-devel and kf6-kio-devel installed, run bash build.
Copy out/kf6/overlayicon/kdeglance_dolphinhook.so to the matching folder in
Cove/plugins. Only the per-user Dolphin integration is replaced.
