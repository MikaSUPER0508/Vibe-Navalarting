import hashlib
from pathlib import Path
import sys
from zipfile import ZipFile

from source_geometry import HERE


ARCHIVE_HASH = '822dc5daf61e4d08558b4af178802e1a7649c990052d416d103842cf0861f1cb'


def extract(archive):
    with archive.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != ARCHIVE_HASH:
            raise ValueError('Reference archive SHA-256 does not match this build')
    with ZipFile(archive) as reference:
        obj, = [entry for entry in reference.infolist() if entry.filename.lower().endswith('.obj')]
        (HERE / 'source.obj').write_bytes(reference.read(obj))


if __name__ == '__main__':
    extract(Path(sys.argv[1]))
