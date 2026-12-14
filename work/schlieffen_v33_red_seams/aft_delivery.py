import json
import os
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageDraw, ImageFont

from aft_panels import FINAL, OUT, ZONE
from deliver import BACKUP, HERE, PREVIEW, SAVES
from repair import hash_bytes, read, verts

IMAGE = HERE / "Schlieffen_V33_Aft10_Preview.png"
ARCHIVE = HERE / "Schlieffen_V33_Aft10_Recovery.zip"


def comparison():
    canvas = Image.new("RGB", (1520, 1010), "#111b24")
    draw = ImageDraw.Draw(canvas)
    fonts = Path(os.environ["WINDIR"]) / "Fonts"
    title = ImageFont.truetype(str(fonts / "msyhbd.ttc"), 36)
    label = ImageFont.truetype(str(fonts / "msyh.ttc"), 24)
    draw.text((37, 17), "施里芬 V33  |  艉段舷侧外板减件", fill="#f2f5f7", font=title)
    with Image.open(HERE / "aft10_aft_panels.png") as source:
        image = source.convert("RGB").crop((0, 64, 1520, 625)).resize((1444, 533))
        canvas.paste(image, (38, 78))
    for path, top, caption in (
        (FINAL, 629, "合并前 · 34 件"),
        (OUT, 815, "合并后 · 10 件"),
    ):
        _, parts = read(path.read_bytes())
        draw.text((38, top), caption, fill="#e3eaee", font=label)
        for index, iid in enumerate(sorted(ZONE & parts.keys())):
            positive = verts(parts[iid])[[1, 3, 7, 5]]
            points = [(150 + (-z - 106) * 62, top + 164 - (y - 3.0775) * 49) for _, y, z in positive]
            fill = ("#315768", "#426f85", "#375f74")[index % 3]
            draw.polygon(points, fill=fill, outline="#b6ced6", width=2)
    canvas.save(IMAGE, optimize=True)


def main():
    raw = OUT.read_bytes()
    checksum = hash_bytes(raw)
    aft_check = json.loads((HERE / "Aft_Check.json").read_text("utf-8"))
    audit = json.loads((HERE / "Aft_Structure.json").read_text("utf-8"))
    render = json.loads((HERE / "aft10_render.json").read_text("utf-8"))
    assert audit["passed"] and checksum == audit["sha256"] == aft_check["sha256"] == render["sha256"]
    comparison()
    previous = SAVES / FINAL.name
    current = SAVES / "Schlieffen_V33.na"
    target = SAVES / OUT.name
    assert hash_bytes(previous.read_bytes()) == aft_check["input_sha256"]
    assert current.read_bytes() == BACKUP.read_bytes()
    if not target.exists():
        with tempfile.NamedTemporaryFile(dir=SAVES, prefix=".schlieffen-", suffix=".pending", delete=False) as stream:
            pending = Path(stream.name)
            stream.write(raw)
        try:
            assert hash_bytes(previous.read_bytes()) == aft_check["input_sha256"]
            assert current.read_bytes() == BACKUP.read_bytes()
            pending.rename(target)
        finally:
            pending.unlink(missing_ok=True)
    assert target.read_bytes() == raw
    installation = HERE / "Aft_Installation.json"
    installation.write_text(json.dumps({
        "installed_file": str(target), "sha256": checksum, "parts": audit["parts"],
        "previous_sha256": aft_check["input_sha256"], "game_runtime_test": False,
    }, indent=2), encoding="utf-8")
    members = [
        BACKUP, HERE / "Schlieffen_V33_Red_Seam_Fix.na", FINAL, OUT, PREVIEW, IMAGE, installation,
        *[HERE / name for name in [
            "repair.py", "barbettes.py", "deliver.py", "aft_panels.py", "aft_delivery.py",
            "verification.json", "barbettes.json", "Aft_Check.json", "Aft_Structure.json",
            "views-aft-final.json", "aft10_render.json", "delivery_render.json",
            "delivery_join.png", "delivery_front_rings.png", "delivery_aft_rings.png",
            "aft10_aft_panels.png", "aft10_aft_broadside.png",
        ]],
    ]
    with ZipFile(ARCHIVE, "w", compression=ZIP_DEFLATED) as archive:
        for member in members:
            archive.write(member, member.name)
    with ZipFile(ARCHIVE) as archive:
        assert archive.testzip() is None
        assert all(hash_bytes(archive.read(m.name)) == hash_bytes(m.read_bytes()) for m in members)
    print(target)
    print(f"{audit['parts']} parts; SHA-256 {checksum}")


if __name__ == "__main__":
    main()
