"""Build the reproducible download served by Pages."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

root = Path(__file__).resolve().parent
output = root.parent / "artifacts/ea-cloud/public/ea-host-connector.zip"
with ZipFile(output, "w") as archive:
    for name in ["Install.cmd", "Uninstall.cmd", "README.txt", "connector.py"]:
        contents = (root / name).read_bytes().replace(b"\r\n", b"\n")
        archive.writestr(ZipInfo(name), contents.replace(b"\n", b"\r\n"), ZIP_DEFLATED)
