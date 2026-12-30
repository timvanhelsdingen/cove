"""Build the Cove setup and standalone tools without running desktop code."""
import base64
import hashlib
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def package(name, folder, files):
    output = DIST / (name + ".zip")
    temporary = output.with_suffix(".tmp")
    with ZipFile(temporary, "w", ZIP_DEFLATED) as archive:
        for path, target in files:
            if path.is_symlink() or not path.is_file():
                raise ValueError(path)
            if path.suffix == ".py":
                compile(path.read_bytes(), str(path), "exec")
            if path.suffix == ".sh" or path.name == "build":
                subprocess.run(["bash", "-n", path], check=True)
            archive.write(path, folder + "/" + target)
    with ZipFile(temporary) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(bad)
    temporary.replace(output)
    print(output.name, len(files), "files")


def main():
    DIST.mkdir(exist_ok=True)
    names = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "Cove/"], cwd=ROOT
    ).decode().split("\0")
    files = [(ROOT / name, name.removeprefix("Cove/")) for name in names if name]
    if "Set Up Cove.sh" not in {target for _, target in files}:
        raise ValueError("Missing Cove setup launcher")
    package("Cove-Fedora-KDE", "Cove", files)
    payload = (DIST / "Cove-Fedora-KDE.zip").read_bytes()
    template = (ROOT / "scripts/launcher.sh.in").read_bytes()
    launcher = DIST / "Cove-Setup-Fedora-45.sh"
    header = template.replace(b"@DIGEST@", hashlib.sha256(payload).hexdigest().encode())
    launcher.write_bytes(header + base64.encodebytes(payload))
    launcher.chmod(0o755)
    digest = hashlib.sha256(launcher.read_bytes()).hexdigest()
    launcher.with_suffix(".sh.sha256").write_text(f"{digest}  {launcher.name}\n")
    print(launcher.name, digest)
    installer = ["standalone/Install Cove Installer.sh", "standalone/installer.desktop.in",
                 "standalone/installer-guide.txt", "Cove/installer.py", "Cove/windows.py",
                 "Cove/portable.py", "Cove/Cove.svg"]
    windows = ["Cove/windows.py", "standalone/windows/Windows Installer.sh",
               "standalone/windows/Read me.txt"]
    for folder, sources in [("Cove Installer", installer), ("Cove Windows Installer", windows)]:
        package(folder.replace(" ", "-"), folder, [(ROOT / s, Path(s).name) for s in sources])


if __name__ == "__main__":
    main()
