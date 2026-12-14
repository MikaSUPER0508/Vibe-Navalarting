from pathlib import Path
import json
import struct
import sys

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "_tools"))
from capstone import Cs, CS_ARCH_X86, CS_MODE_64, CS_OP_MEM, CS_OP_IMM
from capstone.x86 import X86_REG_RIP


def main():
    folder = BASE / "box"
    info = json.loads((folder / "pe_info.json").read_text(encoding="utf-8"))
    b = Path(info["path"]).read_bytes()
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    image_base = struct.unpack_from("<Q", b, pe + 24 + 24)[0]

    def raw(rva):
        for s in info["sections"]:
            if s["rva"] <= rva < s["rva"] + max(s["virtual_size"], s["raw_size"]):
                return rva - s["rva"] + s["raw_offset"]
        return rva

    def va(offset):
        for s in info["sections"]:
            if s["raw_offset"] <= offset < s["raw_offset"] + s["raw_size"]:
                return image_base + s["rva"] + offset - s["raw_offset"]
        return image_base + offset

    functions = []
    pdata = next(s for s in info["sections"] if s["name"] == ".pdata")
    for off in range(pdata["raw_offset"], pdata["raw_offset"] + pdata["virtual_size"], 12):
        start, end, unwind = struct.unpack_from("<III", b, off)
        functions.append((image_base + start, image_base + end, unwind))
    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True
    textsec = next(s for s in info["sections"] if s["name"] == ".text")
    insns = []
    for start, end, _ in functions:
        off = raw(start - image_base)
        insns.extend(md.disasm(b[off:off + end - start], start))
    print("image_base", hex(image_base), "functions", len(functions), "instructions", len(insns))
    import re
    targets = {(token, index): match.start()
               for token in ["APPDATA", "\\Tencent\\Users", "/api/bezier", "/api/saveTextFile",
               "/api/saveBase64", "/api/mkdir", "/api/iff", "TO_BE_INITIALIZED_ON_THE_FLY", "DEV_MODE", "cmd", "localhost:3080", "/bailan", "Content-Typetext/plain", "savePath", "mkdirPath", "must provide body"]
               for index, match in enumerate(re.finditer(re.escape(token.encode()), b))}
    references = []
    selected = set()
    for ins in insns:
        for op in ins.operands:
            target = ins.address + ins.size + op.mem.disp if op.type == CS_OP_MEM and op.mem.base == X86_REG_RIP else op.imm if op.type == CS_OP_IMM else None
            if target is None:
                continue
            for (token, index), off in targets.items():
                if off >= 0 and va(off) <= target < va(off) + len(token):
                    fun = next((f for f in functions if f[0] <= ins.address < f[1]), None)
                    if fun:
                        selected.add(fun)
                    references.append(dict(token=token, file_offset=off, target=hex(target),
                                           instruction=hex(ins.address), disasm=ins.mnemonic + " " + ins.op_str,
                                           function=[hex(fun[0]), hex(fun[1])] if fun else None))
    (folder / "native_xrefs.json").write_text(json.dumps(references, indent=2), encoding="utf-8")
    print("references", len(references), "saved to native_xrefs.json")
    for entry in references:
        if entry["token"] in ["savePath", "mkdirPath", "must provide body", "/api/iff"]:
            print(entry)
    for fun in functions:
        if fun[0] in [0x140009360, 0x1400098d0, 0x14000a890, 0x14000d820, 0x14000db70, 0x140013850, 0x140018aa0]:
            selected.add(fun)
    rdata = next(s for s in info["sections"] if s["name"] == ".rdata")

    def comment(ins):
        vals = []
        for op in ins.operands:
            if op.type == CS_OP_MEM and op.mem.base == X86_REG_RIP:
                dest = ins.address + ins.size + op.mem.disp
                rva = dest - image_base
                off = raw(rva)
                if rdata["raw_offset"] <= off < rdata["raw_offset"] + rdata["raw_size"]:
                    blob = b[off:off + 120].split(b"\0")[0]
                    if len(blob) > 2:
                        try:
                            s = blob.decode("utf-8")
                            if all(c.isprintable() or c in "\r\n\t" for c in s):
                                vals.append(repr(s))
                        except UnicodeDecodeError:
                            pass
        return "; " + " | ".join(vals) if vals else ""

    for start, end, _ in selected:
        lines = [f"{ins.address:016x}: {ins.mnemonic:8} {ins.op_str:50} {comment(ins)}"
                 for ins in insns if start <= ins.address < end]
        (folder / f"native_{start:x}.asm").write_text("\n".join(lines), encoding="utf-8")
        print("function", hex(start), hex(end), "instructions", len(lines))


if __name__ == "__main__":
    main()
