import json
import os
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageDraw, ImageFont

from fair import HERE, INPUT, OUTPUT, hash_bytes

SAVE = Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
SOURCE = SAVE / "Schlieffen_V34.na"
PREVIEW = HERE / "Schlieffen_V35_Preview.png"


def preview():
    canvas = Image.new("RGB", (1680, 986), "#111b24")
    draw = ImageDraw.Draw(canvas)
    fonts = Path(os.environ["WINDIR"]) / "Fonts"
    title = ImageFont.truetype(str(fonts / "msyhbd.ttc"), 38)
    label = ImageFont.truetype(str(fonts / "msyh.ttc"), 24)
    draw.text((34, 17), "施里芬 V35  |  艏部上缘直线收束", font=title, fill="#f2f5f7")
    panels = (
        ("before_line.png", "修整前 · 标记分段", 34, 112),
        ("after_line.png", "修整后 · 上缘沿 17.34 米直线收向白标接点", 854, 112),
        ("after_join.png", "右舷 · 接头近景", 34, 559),
        ("after_port.png", "左舷 · 外板过渡", 854, 559),
    )
    for filename, caption, x, y in panels:
        draw.text((x, y - 34), caption, font=label, fill="#e3eaee")
        with Image.open(HERE / filename) as source:
            shot = source.convert("RGB")
            shot.thumbnail((792, 402), Image.Resampling.LANCZOS)
            canvas.paste(shot, (x, y))
    canvas.save(PREVIEW, optimize=True)


def main():
    reports = [json.loads((HERE / name).read_text("utf-8")) for name in (
        "Verification.json", "Structure.json", "after_render.json", "before_render.json")]
    verification, structure, after, before = reports
    original, data = INPUT.read_bytes(), OUTPUT.read_bytes()
    checksum = hash_bytes(data)
    assert checksum == verification["sha256"] == structure["sha256"] == after["sha256"]
    assert hash_bytes(original) == verification["input_sha256"] == before["sha256"]
    assert structure["passed"]
    preview()
    assert SOURCE.read_bytes() == original, "The current V34 changed after the snapshot."

    target = SAVE / OUTPUT.name
    if not target.exists():
        with tempfile.NamedTemporaryFile(dir=SAVE, prefix=".schlieffen-", suffix=".pending", delete=False) as stream:
            pending = Path(stream.name)
            stream.write(data)
        try:
            assert SOURCE.read_bytes() == original, "The current V34 changed after the snapshot."
            pending.rename(target)
        finally:
            pending.unlink(missing_ok=True)
    assert target.read_bytes() == data
    installation = HERE / "Installation.json"
    installation.write_text(json.dumps({
        "installed_file": str(target), "sha256": checksum, "parts": structure["parts"],
        "input_sha256": verification["input_sha256"], "game_runtime_test": False,
    }, indent=2), encoding="utf-8")

    members = [INPUT, OUTPUT, PREVIEW, installation] + [HERE / name for name in (
        "fair.py", "deliver.py", "Verification.json", "Structure.json", "after_render.json",
        "before_render.json", "views.json", "views-input.json",
        "before_line.png", "after_line.png", "after_join.png", "after_port.png",
    )]
    archive = HERE / "Schlieffen_V35_Recovery.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as bundle:
        for member in members:
            bundle.write(member, member.name)
    with ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        assert all(bundle.read(member.name) == member.read_bytes() for member in members)
    print(target)
    print(f"{structure['parts']} parts; SHA-256 {checksum}")


if __name__ == "__main__":
    main()
