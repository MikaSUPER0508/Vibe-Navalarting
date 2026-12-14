import json
import os
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageDraw, ImageFont

from barbettes import FINAL
from repair import HERE, OUTPUT, hash_bytes

PREVIEW = HERE / "Schlieffen_V33_Preview.png"
RECOVERY = HERE / "Schlieffen_V33_Recovery.zip"
SAVES = Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
BACKUP = HERE / "input_latest.na"


def preview():
    page = Image.new("RGB", (1680, 1008), "#111b24")
    draw = ImageDraw.Draw(page)
    font_dir = Path(os.environ["WINDIR"]) / "Fonts"
    title = ImageFont.truetype(str(font_dir / "msyhbd.ttc"), 40)
    label = ImageFont.truetype(str(font_dir / "msyh.ttc"), 24)
    draw.text((34, 20), "施里芬 V33  |  艏楼接缝与炮塔座圈", font=title, fill="#f2f5f7")
    shots = (
        ("before_join.png", "修整前 · 红标船体", 34, 100),
        ("delivery_join.png", "修整后 · 艏楼与下层甲板接合", 854, 100),
        ("delivery_front_rings.png", "前两座 · 径向壁厚 2.200 米", 34, 552),
        ("delivery_aft_rings.png", "后两座 · 径向壁厚 2.200 米", 854, 552),
    )
    for filename, text, x, y in shots:
        draw.text((x, y - 34), text, font=label, fill="#e3eaee")
        with Image.open(HERE / filename) as source:
            shot = source.convert("RGB")
            shot.thumbnail((792, 398), Image.Resampling.LANCZOS)
            page.paste(shot, (x, y))
    page.save(PREVIEW, optimize=True)


def main():
    data = FINAL.read_bytes()
    hull = json.loads((HERE / "verification.json").read_text("utf-8"))
    rings = json.loads((HERE / "barbettes.json").read_text("utf-8"))
    render = json.loads((HERE / "delivery_render.json").read_text("utf-8"))
    structure = json.loads((HERE / "Structure.json").read_text("utf-8"))
    checksum = hash_bytes(data)
    assert checksum == rings["final_sha256"] == render["sha256"] == structure["sha256"]
    assert structure["passed"] and hash_bytes(BACKUP.read_bytes()) == hull["input_sha256"]
    preview()

    source = SAVES / "Schlieffen_V33.na"
    destination = SAVES / FINAL.name
    assert hash_bytes(source.read_bytes()) == hull["input_sha256"], "Latest game save changed"
    if not destination.exists():
        with tempfile.NamedTemporaryFile(dir=SAVES, prefix=".schlieffen-", suffix=".pending", delete=False) as stream:
            pending = Path(stream.name)
            stream.write(data)
        try:
            assert hash_bytes(source.read_bytes()) == hull["input_sha256"], "Latest game save changed"
            pending.rename(destination)
        finally:
            pending.unlink(missing_ok=True)
    assert destination.read_bytes() == data
    (HERE / "Installation.json").write_text(json.dumps({
        "installed_file": str(destination), "sha256": checksum,
        "input_sha256": hull["input_sha256"], "parts": structure["parts"],
        "game_runtime_test": False,
    }, indent=2), encoding="utf-8")

    members = [
        BACKUP, OUTPUT, FINAL, PREVIEW,
        *[HERE / name for name in [
            "repair.py", "barbettes.py", "deliver.py", "verification.json", "barbettes.json",
            "Structure.json", "Installation.json", "views-delivery.json", "delivery_render.json",
            "before_join.png", "delivery_join.png", "delivery_bow.png", "delivery_port.png",
            "delivery_front_rings.png", "delivery_aft_rings.png",
        ]],
    ]
    with ZipFile(RECOVERY, "w", compression=ZIP_DEFLATED) as bundle:
        for member in members:
            bundle.write(member, member.name)
    with ZipFile(RECOVERY) as bundle:
        assert bundle.testzip() is None
        assert all(hash_bytes(bundle.read(m.name)) == hash_bytes(m.read_bytes()) for m in members)
    print(destination)
    print(f"{structure['parts']} parts; SHA-256 {checksum}")


if __name__ == "__main__":
    main()
