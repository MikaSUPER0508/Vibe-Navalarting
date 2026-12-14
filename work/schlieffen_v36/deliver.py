import json
import os
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageDraw, ImageFont

from decks import HERE, INPUT, OUTPUT, hash_bytes

SAVES = Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
SOURCE = SAVES / "Schlieffen_V35.na"
PREVIEW = HERE / "Schlieffen_V36_Preview.png"


def preview():
    canvas = Image.new("RGB", (1680, 1012), "#111b24")
    draw = ImageDraw.Draw(canvas)
    fonts = Path(os.environ["WINDIR"]) / "Fonts"
    title = ImageFont.truetype(str(fonts / "msyhbd.ttc"), 37)
    label = ImageFont.truetype(str(fonts / "msyh.ttc"), 24)
    draw.text((34, 17), "施里芬 V36  |  副炮平台平甲板与上建地板", font=title, fill="#f2f5f7")
    rows = (
        ("after_forward.png", "艏部副炮平台 · 10 毫米 · RGB 75 / 75 / 75", 34, 112),
        ("after_aft.png", "艉部副炮平台 · 10 毫米 · RGB 75 / 75 / 75", 854, 112),
        ("before_roof.png", "上建地板铺设前", 34, 557),
        ("after_roof.png", "上建地板铺设后 · 保留两侧圆台轮廓", 854, 557),
    )
    for filename, text, x, y in rows:
        draw.text((x, y - 34), text, font=label, fill="#e3eaee")
        with Image.open(HERE / filename) as src:
            image = src.convert("RGB")
            image.thumbnail((792, 408), Image.Resampling.LANCZOS)
            canvas.paste(image, (x, y))
    canvas.save(PREVIEW, optimize=True)


def main():
    report = lambda name: json.loads((HERE / name).read_text("utf-8"))
    check, structure, render, audit = map(report, (
        "Deck_Verification.json", "Structure.json", "after_render.json", "Upper_Check.json"))
    data, original = OUTPUT.read_bytes(), INPUT.read_bytes()
    digest = hash_bytes(data)
    assert structure["passed"] and digest == check["sha256"] == structure["sha256"] == render["sha256"] == audit["sha256"]
    assert hash_bytes(original) == check["input_sha256"]
    preview()

    target = SAVES / OUTPUT.name
    assert SOURCE.read_bytes() == original, "The marked V35 save changed after the snapshot."
    if not target.exists():
        with tempfile.NamedTemporaryFile(dir=SAVES, prefix=".schlieffen-", suffix=".pending", delete=False) as stream:
            pending = Path(stream.name)
            stream.write(data)
        try:
            assert SOURCE.read_bytes() == original, "The marked V35 save changed after the snapshot."
            pending.rename(target)
        finally:
            pending.unlink(missing_ok=True)
    assert target.read_bytes() == data
    installed = HERE / "Installation.json"
    installed.write_text(json.dumps({
        "installed_file": str(target), "sha256": digest, "parts": structure["parts"],
        "input_sha256": check["input_sha256"], "game_runtime_test": False,
    }, indent=2), encoding="utf-8")

    members = [INPUT, OUTPUT, PREVIEW, installed] + [HERE / name for name in (
        "decks.py", "upper_audit.py", "deliver.py", "Deck_Verification.json",
        "Structure.json", "Upper_Check.json", "Upper_Supports.csv", "上层建筑检查.md",
        "upper_stock.npz", "views.json", "after_render.json", "after_forward.png",
        "after_aft.png", "before_roof.png", "after_roof.png")]
    archive = HERE / "Schlieffen_V36_Recovery.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as out:
        for file in members:
            out.write(file, file.name)
    with ZipFile(archive) as out:
        assert out.testzip() is None and all(out.read(file.name) == file.read_bytes() for file in members)
    print(target)
    print(f"{structure['parts']} parts; SHA-256 {digest}")


if __name__ == "__main__":
    main()
