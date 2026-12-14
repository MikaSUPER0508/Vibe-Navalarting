from pathlib import Path
import io
import json
import re
import struct
import sys

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "_tools"))
import jsbeautifier
import xdis
import xdis.magics
import xdis.unmarshal
from xdis.opcodes import opcode_39


def decode_unicode(s):
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), s)


def calc_assignments(co):
    stack = []
    line = 0
    result = []
    binary = {"BINARY_ADD": "+", "BINARY_SUBTRACT": "-", "BINARY_MULTIPLY": "*",
              "BINARY_TRUE_DIVIDE": "/", "BINARY_FLOOR_DIVIDE": "//", "BINARY_POWER": "**"}

    def pop():
        return stack.pop() if stack else "?"

    for ins in xdis.Bytecode(co, opcode_39):
        if ins.starts_line is not None:
            line = ins.starts_line
        op = ins.opname
        if op in ("LOAD_FAST", "LOAD_GLOBAL", "LOAD_NAME"):
            stack.append(str(ins.argval))
        elif op == "LOAD_CONST":
            stack.append(repr(ins.argval))
        elif op in ("LOAD_METHOD", "LOAD_ATTR"):
            stack.append(pop() + "." + str(ins.argval))
        elif op in binary:
            b, a = pop(), pop()
            stack.append(f"({a} {binary[op]} {b})")
        elif op.startswith("UNARY_"):
            stack.append({"UNARY_NEGATIVE": "-", "UNARY_POSITIVE": "+", "UNARY_NOT": "not "}.get(op, op) + pop())
        elif op == "COMPARE_OP":
            b, a = pop(), pop()
            stack.append(f"({a} {ins.argval} {b})")
        elif op in ("CALL_METHOD", "CALL_FUNCTION"):
            args = [pop() for _ in range(ins.arg)][::-1]
            func = pop()
            stack.append(func + "(" + ", ".join(args) + ")")
        elif op == "CALL_FUNCTION_KW":
            kws = pop()
            args = [pop() for _ in range(ins.arg)][::-1]
            func = pop()
            stack.append(func + "(" + ", ".join(args) + ", **" + kws + ")")
        elif op in ("STORE_FAST", "STORE_NAME", "STORE_GLOBAL"):
            expr = pop()
            if not expr.startswith("Label("):
                result.append(f"L{line} @{ins.offset}: {ins.argval} = {expr}")
        elif op in ("POP_JUMP_IF_FALSE", "POP_JUMP_IF_TRUE"):
            expr = pop()
            result.append(f"L{line} @{ins.offset}: {op} {expr} -> {ins.argval}")
        elif op in ("JUMP_FORWARD", "JUMP_ABSOLUTE", "FOR_ITER", "GET_ITER"):
            result.append(f"L{line} @{ins.offset}: {op} {ins.argval}")
            if op == "FOR_ITER":
                stack.append("<loop item>")
        elif op == "POP_TOP":
            pop()
        elif op == "RETURN_VALUE":
            pop()
        elif op == "BUILD_STRING":
            args = [pop() for _ in range(ins.arg)][::-1]
            stack.append(" + ".join(args))
        elif op == "FORMAT_VALUE":
            pass
        else:
            result.append(f"L{line} @{ins.offset}: [unhandled {op} {ins.argrepr}]")
    return "\n".join(result)


def main():
    box = BASE / "box"
    script = (box / "script_0.js").read_text(encoding="utf-8")
    scrubbed = re.sub(r"data:[^\s\"'`]+;base64,[A-Za-z0-9+/=]+", "data:EMBEDDED_ASSET_OMITTED", script)
    opts = jsbeautifier.default_options()
    opts.indent_size = 2
    formatted = jsbeautifier.beautify(scrubbed, opts)
    (box / "ui_original_formatted.js").write_text(formatted, encoding="utf-8")
    (box / "ui_readable_formatted.txt").write_text(decode_unicode(formatted), encoding="utf-8", errors="backslashreplace")
    calc = BASE / "calculator"
    info = json.loads((calc / "pe_info.json").read_text(encoding="utf-8"))
    main_entry = next(e for e in info["carchive"]["entries"] if e["kind"] == "s" and e["name"].startswith("Navalart"))
    b = (calc / "carchive" / main_entry["name"]).read_bytes()
    magic_int = struct.unpack("<H", xdis.magics.by_version["3.9"][:2])[0]
    co = xdis.unmarshal.load_code(io.BytesIO(b), magic_int)
    for child in co.co_consts:
        if hasattr(child, "co_code"):
            text = calc_assignments(child)
            (calc / (child.co_name + ".expressions.txt")).write_text(text, encoding="utf-8")
            print(child.co_name)
            print(text)


if __name__ == "__main__":
    main()
