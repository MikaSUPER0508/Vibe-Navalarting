
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / "Grozovoi_V33"))
from build_v33 import R, S, V, N, ET, np, json, GROUP, V32, forward, exterior

LIVE = Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Grozovoi_V33.na"
BASE = D / "input_live_V33.na"
OUT = D / "Grozovoi_V34.na"
TITLE = "Grozovoi V34 | Cylindrical bridge column"


def support_ids(frozen):
    return [i for i in frozen["support_ids"]
            if frozen["added"][str(i)].startswith("Fore lookout support")]


def build():
    src = S.digest(BASE)
    assert src == S.digest(LIVE)
    S.INPUT, S.OUT, S.MODEL = BASE, D, OUT
    s = S.Ship()
    frozen = json.loads((V32 / "Geometry.json").read_text("utf-8"))
    old = support_ids(frozen)
    assert len(old) == 11 and set(old) <= set(s.groups[GROUP])
    assert all(s.parts[i].get("id") == "701" for i in old)
    original = [s.parts[i] for i in old]
    shade, = {p.find("color").get("hex") for p in original}
    armor, = {int(p.find("armor").get("value")) for p in original}
    assert all(p.get("ignorePhysics") is None for p in original)
    model = V.cat(s.parts, old).reshape(-1, 3)
    bottom, top = model[:, 1].min(), model[:, 1].max()
    crown = model[np.isclose(model[:, 1], top, atol=1e-6)]
    center = (crown.min(0) + crown.max(0)) / 2
    radius = np.ptp(crown[:, 0]) / 2
    lower, upper = center.copy(), center.copy()
    lower[1], upper[1] = bottom, top
    assert abs(center[0]) < 1e-6 and 1.8 < radius < 1.85
    cylinder = N.make_round_hull(0, lower, radius, upper, radius, color=shade, armor=armor, decimals=8)
    for i in old:
        s.remove(i, "Consolidate the forward bridge tower to a single vertical round column")
    column = s.place(cylinder, GROUP, "Round bridge column with the existing crown diameter")
    group = next(g for g in s.ship.findall("./partGroups/group") if g.get("name") == GROUP)
    group.set("ids", ",".join(map(str, s.groups[GROUP])))
    assert int(group.get("primary")) in s.groups[GROUP]
    s.ship.remove(s.parts[column])
    s.ship.insert(0, s.parts[column])
    s.ship.set("description", TITLE)
    ET.indent(s.root, space="  ")
    ET.ElementTree(s.root).write(OUT, encoding="utf-8", xml_declaration=True)
    data = {"input_sha256": src, "sha256": S.digest(OUT), "old_tower": old, "column": column,
            "part_count": len(s.parts), "bottom": lower.tolist(), "top": upper.tolist(),
            "radius": float(radius)}
    (D / "Build.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(data)


if __name__ == "__main__":
    build()

