"""Remove build-host ownership metadata without changing package file contents."""

import gzip
import hashlib
import sys
import tarfile
from pathlib import Path


def contents(path, *, check_headers=False):
    files = {}
    with tarfile.open(path, "r:gz") as archive:
        for item in archive:
            if item.name in files or not (item.isfile() or item.isdir()):
                raise ValueError(f"Unexpected archive member: {item.name}")
            if check_headers and any((item.uid, item.gid, item.uname, item.gname, item.pax_headers)):
                raise ValueError(f"Unexpected owner or extended metadata: {item.name}")
            digest = hashlib.sha256(archive.extractfile(item).read()).digest() if item.isfile() else None
            files[item.name] = (item.mode, digest)
    return files


def clean(path):
    original = contents(path)
    temp = path.with_suffix(".clean.tmp")
    with temp.open("xb") as target:
        with gzip.GzipFile(filename="", mode="wb", fileobj=target, mtime=0) as compressed:
            with tarfile.open(path) as source, tarfile.open(fileobj=compressed, mode="w") as dest:
                for item in source:
                    data = source.extractfile(item) if item.isfile() else None
                    item.uid = item.gid = 0
                    item.uname = item.gname = ""
                    item.mtime = int(item.mtime)
                    item.pax_headers.clear()
                    dest.addfile(item, data)
    if contents(temp, check_headers=True) != original:
        raise ValueError("Archive contents changed")
    temp.replace(path)
    print(f"Verified {len(original)} members in {path.name}")


if __name__ == "__main__":
    for filename in sys.argv[1:]:
        clean(Path(filename))
