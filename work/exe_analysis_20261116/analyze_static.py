from pathlib import Path
import collections
import hashlib
import json
import math
import re
import struct
import zlib

BASE = Path(__file__).resolve().parent
SOURCES = [
    ("box", Path("E:/海军素材/NavalArt摆烂盒子 v0.3.exe")),
    ("calculator", Path("E:/海军素材/Navalart计算器v0.1.exe")),
]


def pe_info(b):
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    machine, nsec, stamp, _, _, optsize, _ = struct.unpack_from("<HHIIIHH", b, pe + 4)
    opt = pe + 24
    magic = struct.unpack_from("<H", b, opt)[0]
    dd = opt + (112 if magic == 0x20B else 96)
    sections = []
    for i in range(nsec):
        off = opt + optsize + i * 40
        vs, va, rs, rp = struct.unpack_from("<IIII", b, off + 8)
        data = b[rp:rp + rs]
        freq = collections.Counter(data)
        entropy = -sum((n / len(data)) * math.log2(n / len(data)) for n in freq.values()) if data else 0
        sections.append(dict(name=b[off:off + 8].rstrip(b"\0").decode("ascii"),
                             virtual_size=vs, rva=va, raw_size=rs, raw_offset=rp, entropy=entropy))

    def raw(rva):
        for s in sections:
            if s["rva"] <= rva < s["rva"] + max(s["virtual_size"], s["raw_size"]):
                return rva - s["rva"] + s["raw_offset"]
        return rva

    def cstr(off):
        return b[off:b.index(b"\0", off)].decode("ascii", "replace")

    imports = {}
    irva, isize = struct.unpack_from("<II", b, dd + 8)
    ptrfmt = "<Q" if magic == 0x20B else "<I"
    ptrsize = struct.calcsize(ptrfmt)
    mask = 1 << (ptrsize * 8 - 1)
    if irva:
        off = raw(irva)
        while True:
            original, timestamp, chain, name, thunk = struct.unpack_from("<IIIII", b, off)
            if not any((original, timestamp, chain, name, thunk)):
                break
            dll = cstr(raw(name))
            funcs = []
            th = raw(original or thunk)
            while (val := struct.unpack_from(ptrfmt, b, th)[0]):
                funcs.append("ordinal:" + str(val & 0xFFFF) if val & mask else cstr(raw(val) + 2))
                th += ptrsize
            imports[dll] = funcs
            off += 20
    directories = [struct.unpack_from("<II", b, dd + i * 8) for i in range(16)]
    return dict(machine=hex(machine), optional_magic=hex(magic), timestamp=stamp,
                entry_rva=struct.unpack_from("<I", b, opt + 16)[0], sections=sections,
                imports=imports, directories=directories,
                overlay_start=max(s["raw_offset"] + s["raw_size"] for s in sections))


def strings(b, out):
    records = []
    for m in re.finditer(rb"[\x20-\x7e\x80-\xff]{5,}", b):
        chunk = m.group()
        for enc in ("utf-8", "gb18030"):
            try:
                s = chunk.decode(enc)
            except UnicodeDecodeError:
                continue
            if len(s) >= 5:
                records.append((m.start(), enc, s))
            break
    for align in (0, 1):
        txt = b[align:len(b) - ((len(b) - align) % 2)].decode("utf-16le", "replace")
        for m in re.finditer(r"[\x20-\x7e\u3000-\u303f\u3400-\u9fff\uff00-\uffef]{5,}", txt):
            s = m.group()
            if any(c.isascii() and c.isalpha() for c in s) or len(s) >= 12:
                records.append((align + 2 * m.start(), "utf-16le", s))
    records.sort()
    (out / "strings.txt").write_text("\n".join(f"{off:08x}\t{enc}\t{s}" for off, enc, s in records), encoding="utf-8")
    return records


def carchive(b, out):
    magic = b"MEI\014\013\012\013\016"
    cookie_at = b.rfind(magic)
    if cookie_at < 0:
        return None
    _, package_len, toc_offset, toc_len, pyver, pylib = struct.unpack_from("!8sIIII64s", b, cookie_at)
    start = cookie_at + 88 - package_len
    pos = start + toc_offset
    end = pos + toc_len
    entries = []
    while pos < end:
        entrysize, offset, compressed_size, size, compressed, kind = struct.unpack_from("!iIIIBc", b, pos)
        assert entrysize >= 18
        name = b[pos + 18:pos + entrysize].rstrip(b"\0").decode("utf-8", "replace")
        item = dict(name=name, kind=kind.decode(), offset=offset, compressed_size=compressed_size,
                    size=size, compressed=compressed)
        payload = b[start + offset:start + offset + compressed_size]
        if compressed:
            payload = zlib.decompress(payload)
        assert len(payload) == size
        target = (out / "carchive" / name.replace("\\", "/")).resolve()
        assert target.is_relative_to((out / "carchive").resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        entries.append(item)
        pos += entrysize
    return dict(cookie_at=cookie_at, archive_start=start, python_version=pyver,
                python_dll=pylib.rstrip(b"\0").decode(), entries=entries)


def main():
    for label, path in SOURCES:
        out = BASE / label
        out.mkdir(parents=True, exist_ok=True)
        b = path.read_bytes()
        info = pe_info(b)
        info.update(path=str(path), size=len(b), sha256=hashlib.sha256(b).hexdigest())
        recs = strings(b, out)
        info["carchive"] = carchive(b, out)
        info["embedded_signatures"] = {
            k: [m.start() for m in re.finditer(re.escape(v), b)][:30]
            for k, v in {"zip": b"PK\x03\x04", "7zip": b"7z\xbc\xaf\x27\x1c", "png": b"\x89PNG\r\n\x1a\n",
                         "elf": b"\x7fELF", "pyz": b"PYZ\x00", "zstd": b"\x28\xb5\x2f\xfd"}.items()
        }
        (out / "pe_info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
        print(label, "sha256", info["sha256"])
        print("imports", json.dumps(info["imports"], ensure_ascii=False))
        print("embedded", info["embedded_signatures"])
        if info["carchive"]:
            print("carchive python", info["carchive"]["python_version"], "entries", len(info["carchive"]["entries"]))
        pattern = re.compile(r"naval|ship|\.na\b|\.napart|\.obj|\.xml|\.pdb|\.rs\b|\.py\b|rust|qt|tkinter|http|github|摆烂|计算|船体|零件|镜像|坐标|角度|旋转|导入|导出|保存|路径|缩放|xml|vertex", re.I)
        hits = [(off, enc, s) for off, enc, s in recs if pattern.search(s)]
        print("interesting strings", len(hits))
        for off, enc, s in hits[:30]:
            print(hex(off), enc, s[:250])


if __name__ == "__main__":
    main()
