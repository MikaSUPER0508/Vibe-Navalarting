
from build_v34 import *
from check_v33 import paint_ids


def samples(cap):
    c = cap.mean(0)
    return np.vstack([c, cap, (cap + c) / 2, (cap + np.roll(cap, -1, axis=0)) / 2])


def check():
    data = json.loads((D / "Build.json").read_text("utf-8"))
    earlier, b, g0 = R.read(BASE)
    ship, a, g1 = R.read(OUT)
    removed, added = set(data["old_tower"]), data["column"]
    assert S.digest(BASE) == data["input_sha256"] == S.digest(LIVE)
    assert S.digest(OUT) == data["sha256"]
    assert b.keys() - a.keys() == removed and a.keys() - b.keys() == {added}
    for i in b.keys() - removed:
        assert ET.tostring(b[i]) == ET.tostring(a[i]), i
    assert ship.attrib == dict(earlier.attrib, description=TITLE)
    for name, ids in g0.items():
        assert g1[name] == [i for i in ids if i not in removed] + ([added] if name == GROUP else [])
    for before, after in zip(earlier.findall("./partGroups/group"), ship.findall("./partGroups/group")):
        assert {k:v for k,v in before.attrib.items() if k != "ids"} == {
            k:v for k,v in after.attrib.items() if k != "ids"}
    for e in earlier:
        if e.tag not in ("part", "partGroups"):
            assert ET.tostring(e) == ET.tostring(ship.find(e.tag))

    palette = paint_ids() & set(a)
    assert all(a[i].get("ignorePhysics") == "true" for i in palette)
    hull = [p for p in a.values() if p.get("id") == "701"]
    assert all(forward(N.mesh(p)[0]) for p in hull)
    part = a[added]
    assert part.get("id") == "0" and part.find("color").get("hex") == "536572"
    assert part.get("ignorePhysics") is None and part.find("armor").get("value") == "12"
    v, f = N.mesh(part)
    assert len(v) == 48 and N.volume(v, f) > 0
    caps = sorted((v[:24], v[24:]), key=lambda cap: cap.mean(0)[1])
    assert np.ptp(caps[0][:, 1]) < 1e-7 and np.ptp(caps[1][:, 1]) < 1e-7
    assert np.max(abs(caps[0].mean(0) - data["bottom"])) < 1e-6
    assert np.max(abs(caps[1].mean(0) - data["top"])) < 1e-6
    assert np.allclose(np.linalg.norm(v[:, [0, 2]] - caps[0].mean(0)[[0, 2]], axis=1), data["radius"], atol=1e-7)

    old = json.loads((V32 / "Geometry.json").read_text("utf-8"))
    upper = next(p["ids"] for p in old["platforms"] if p["source"] == "midfront2")
    upper_surface = V.cat(a, upper)
    lower_surface = V.cat(a, [i for i in g1[GROUP] if a[i].get("id") == "701"
                             and float(a[i].find("position").get("y")) < 11])
    lower_surface = lower_surface[(lower_surface[:,:,1].min(1) < 10.55) &
                                  (lower_surface[:,:,1].max(1) < 10.57)]
    cap_tests = {}
    for label, cap, surface in zip(("bridge_deck", "lookout_platform"), caps, (lower_surface, upper_surface)):
        q = samples(cap)
        p = exterior(q[:,[0,2]], surface[:,:,[1,0,2]], 1.)
        seat = p - q[:,1]
        assert np.isfinite(seat).all() and seat.min() > .002, (label, seat.min())
        cap_tests[label] = {"samples": len(q), "minimum_seat_depth_m": float(seat.min())}

    # Horizontal rays into the column prove both existing wing decks
    # meet it over a continuous strip of the inboard edge.
    reaches = {}
    cylinder = v[f]
    for source, sign in (("midfront15",-1), ("midfront16",1)):
        row = next(p for p in old["platforms"] if p["source"] == source)
        mesh = V.cat(a, [i for i in row["ids"] if i in a])
        z = np.linspace(15.40,17.19,31)
        height = row["y"] - .002
        queries = np.c_[np.full(len(z), height), z]
        inside = exterior(queries,mesh,-sign)
        overlap = []
        for z0, inner in zip(z, inside):
            hits = N.ray_hits([0,height,z0],[sign,0,0],cylinder)
            assert len(hits) and np.isfinite(inner),(source,z0)
            overlap.append(float(hits.max()+inner))
        assert min(overlap)>.006,(source,min(overlap))
        reaches[source] = {"samples": len(z), "minimum_radial_overlap_m": min(overlap)}

    report = {"sha256": data["sha256"], "input_sha256": data["input_sha256"],
              "parts": len(a), "701_forward": len(hull), "paint_physics_verified": len(palette),
              "column_ends": cap_tests, "wing_deck_contacts": reaches, "game_load_checked":False}
    (D / "Verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report)


if __name__ == "__main__":
    check()


