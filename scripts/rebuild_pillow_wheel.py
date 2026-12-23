"""Rebuild Pillow's patched imagingmath module in an official 13.0.0 wheel."""

import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import sysconfig
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

BASE = "13.0.0"
VERSION = "13.0.0.post1+flowsteward.1"
BASE_WHEELS = {
    "aarch64": "8bf295fe459343bc6093c8e5e0df60bfa189e0fcb775a22e2c2488fdeccc6c0d",
    "x86_64": "42d63be3af4f9b951b199b0a9d23365d37ab14687e6d77b74940432c8515c4ca",
}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def compile_module(source, output):
    subprocess.run([
        "gcc", "-O2", "-fPIC", "-shared", "-Wl,--build-id=none",
        "-I", sysconfig.get_path("include"), str(source), "-lm", "-o", str(output),
    ], check=True)
    symbols = subprocess.check_output(["readelf", "--version-info", output], text=True)
    glibc = sorted({tuple(map(int, v.split("."))) for v in re.findall(r"GLIBC_(\d+(?:\.\d+)+)", symbols)})
    if glibc and glibc[-1] > (2, 27):
        raise SystemExit(f"Rebuilt module requires a newer glibc than the official wheel: {glibc[-1]}")
    return glibc

def rebuild(root):
    arch = platform.machine()
    assert arch in BASE_WHEELS and sys.version_info[:2] == (3, 12)
    suffix = sysconfig.get_config_var("EXT_SUFFIX")
    module = f"PIL/_imagingmath{suffix}"
    source = root / f"pillow-{BASE}/src/_imagingmath.c"
    output = root / f"output-{arch}"
    output.mkdir(exist_ok=True)
    rebuilt = output / Path(module).name
    glibc = compile_module(source, rebuilt)
    wheel = next(root.glob(f"pillow-{BASE}-cp312-cp312-manylinux_2_27_{arch}.*.whl"))
    base_data = wheel.read_bytes()
    assert digest(base_data) == BASE_WHEELS[arch]
    old = f"pillow-{BASE}.dist-info/"
    new = f"pillow-{VERSION}.dist-info/"
    with ZipFile(io.BytesIO(base_data)) as original:
        files = {
            name.replace(old, new, 1) if name.startswith(old) else name: original.read(name)
            for name in original.namelist()
            if not name.endswith("/") and name != old + "RECORD"
        }
    assert module in files
    files[module] = rebuilt.read_bytes()
    metadata = files[new + "METADATA"]
    needle = f"Version: {BASE}\n".encode()
    assert metadata.count(needle) == 1
    files[new + "METADATA"] = metadata.replace(needle, f"Version: {VERSION}\n".encode(), 1)
    listing = io.StringIO(newline="")
    writer = csv.writer(listing, lineterminator="\n")
    for name, body in sorted(files.items()):
        checksum = base64.urlsafe_b64encode(hashlib.sha256(body).digest()).rstrip(b"=").decode()
        writer.writerow([name, "sha256=" + checksum, str(len(body))])
    writer.writerow([new + "RECORD", "", ""])
    files[new + "RECORD"] = listing.getvalue().encode()
    target = output / wheel.name.replace(f"-{BASE}-", f"-{VERSION}-", 1)
    with ZipFile(target, "w", compression=ZIP_DEFLATED, compresslevel=9) as result:
        for name, data in sorted(files.items()):
            info = ZipInfo(name, (2026, 12, 22, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            result.writestr(info, data, compresslevel=9)
    print(json.dumps({"filename": target.name, "sha256": digest(target.read_bytes()), "glibc": glibc,
                      "module_sha256": digest(files[module]), "source_sha256": digest(source.read_bytes())}))

if __name__ == "__main__":
    rebuild(Path(sys.argv[1]))
