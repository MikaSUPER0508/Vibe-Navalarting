from pathlib import Path
import io
import json
import re
import struct
import xdis.magics
import xdis.unmarshal
import xdis.disasm

BASE = Path(__file__).resolve().parent


def summarize(co):
    return dict(name=co.co_name, filename=co.co_filename, line=co.co_firstlineno,
                argcount=co.co_argcount, names=co.co_names, varnames=co.co_varnames,
                consts=[summarize(x) if hasattr(x, "co_code") else repr(x) for x in co.co_consts])


def main():
    calc = BASE / "calculator"
    info = json.loads((calc / "pe_info.json").read_text(encoding="utf-8"))
    magic = xdis.magics.by_version["3.9"]
    magic_int = struct.unpack("<H", magic[:2])[0]
    for entry in info["carchive"]["entries"]:
        if entry["kind"] != "s" or entry["name"].startswith(("pyi_", "pyiboot")):
            continue
        src = calc / "carchive" / entry["name"]
        b = src.read_bytes()
        co = xdis.unmarshal.load_code(io.BytesIO(b), magic_int)
        with (calc / "main.dis.txt").open("w", encoding="utf-8") as out:
            xdis.disasm.disco((3, 9), co, 0, out=out, magic_int=magic_int)
        summary = summarize(co)
        (calc / "code_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        (calc / "main.pyc").write_bytes(magic + bytes(12) + b)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    box = BASE / "box"
    html = (box / "embedded_ui.html").read_text(encoding="utf-8")
    scripts = re.findall(r"<script\b([^>]*)>(.*?)</script\s*>", html, re.S | re.I)
    for i, (attrs, body) in enumerate(scripts):
        (box / f"script_{i}.js").write_text(body, encoding="utf-8")
        print("script", i, "attributes", attrs, "length", len(body))
    # Decode only JavaScript Unicode escape sequences for easier reading, without evaluating it.
    for i, (_, body) in enumerate(scripts):
        readable = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), body)
        (box / f"script_{i}_readable.js").write_text(readable, encoding="utf-8", errors="backslashreplace")


if __name__ == "__main__":
    main()
