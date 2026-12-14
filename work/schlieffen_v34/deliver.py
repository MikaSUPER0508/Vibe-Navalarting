import json
import os
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageDraw, ImageFont

from build import HERE, INPUT, OUTPUT, hash_bytes

SAVE = Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
SOURCE = SAVE / "Schlieffen_V33_Red_Seams_Barbettes_Aft10.na"
PREVIEW = HERE / "Schlieffen_V34_Preview.png"


def verified_preview():
    canvas = Image.new("RGB", (1680, 1058), "#111b24")
    draw = ImageDraw.Draw(canvas)
    fonts = Path(os.environ["WINDIR"]) / "Fonts"
    title = ImageFont.truetype(str(fonts / "msyhbd.ttc"), 36)
    label = ImageFont.truetype(str(fonts / "msyh.ttc"), 24)
    draw.text((34, 16), "施里芬 V34  |  艏部收束与艉部实心段", fill="#f2f5f7", font=title)
    images = (
        ("input_overview.png", "艏部 · 修改前", 34, 116),
        ("after_overview.png", "艏部 · 外板落在装甲带肩线以内，空隙由船壳补齐", 852, 116),
        ("after_fore_join.png", "艏部近景 · 红标顶缘对齐，蓝标渐收", 34, 528),
        ("after_stern.png", "艉部 · 黄标薄壳合为两块实心段", 852, 528),
    )
    for name, caption, x, y in images:
        draw.text((x, y - 37), caption, fill="#e3eaee", font=label)
        with Image.open(HERE / name) as source:
            image = source.convert("RGB")
            image.thumbnail((792, 486), Image.Resampling.LANCZOS)
            canvas.paste(image, (x, y))
    canvas.save(PREVIEW, optimize=True)


def main():
    data = OUTPUT.read_bytes()
    sha = hash_bytes(data)
    audit, verification, render, render_original = (
        json.loads((HERE / f).read_text("utf-8")) for f in (
            "Structure.json", "Verification.json", "after_render.json", "input_render.json")
    )
    assert audit["passed"] and sha == audit["sha256"] == verification["sha256"] == render["sha256"]
    original = INPUT.read_bytes()
    assert hash_bytes(original) == verification["input_sha256"] == render_original["sha256"]
    verified_preview()
    target = SAVE / OUTPUT.name
    assert SOURCE.read_bytes() == original, "Game save changed after the latest snapshot"
    if not target.exists():
        with tempfile.NamedTemporaryFile(dir=SAVE, prefix=".schlieffen-", suffix=".pending", delete=False) as stream:
            pending = Path(stream.name)
            stream.write(data)
        try:
            assert SOURCE.read_bytes() == original, "Game save changed after the latest snapshot"
            pending.rename(target)
        finally:
            pending.unlink(missing_ok=True)
    assert target.read_bytes() == data
    (HERE / "Installation.json").write_text(json.dumps({
        "installed_file": str(target), "sha256": sha, "parts": audit["parts"],
        "input_sha256": verification["input_sha256"], "game_runtime_test": False,
    }, indent=2), encoding="utf-8")
    files = [INPUT, OUTPUT, PREVIEW] + [HERE / name for name in (
        "build.py", "deliver.py", "Structure.json", "Verification.json", "Installation.json",
        "views.json", "views-latest.json", "after_render.json", "input_render.json",
        "input_overview.png", "after_overview.png", "after_fore_join.png", "after_stern.png",
    )]
    archive = HERE / "Schlieffen_V34_Recovery.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as pack:
        for path in files:
            pack.write(path, path.name)
    with ZipFile(archive) as pack:
        assert pack.testzip() is None and all(pack.read(path.name) == path.read_bytes() for path in files)
    print(target)
    print(f"{audit['parts']} parts; SHA-256 {sha}")


if __name__ == "__main__":
    main()
