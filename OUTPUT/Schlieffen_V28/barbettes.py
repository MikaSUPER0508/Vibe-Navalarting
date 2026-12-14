"""Replace the four main barbette solids with assembly wedges from Toolkit."""
import numpy as np

from geometry import ng
from native_core import Material, make_ring

BASES = (1931, 1937, 1935, 1933)
SEGMENTS = 36
WALL = .35


def apply(b):
    rings = []
    for old_id in BASES:
        old = b.parts[old_id]
        v, _ = ng.mesh(old)
        center = v.mean(0)
        bottom, top = v[:,1].min(), v[:,1].max()
        radius = float(np.linalg.norm(v[:,[0,2]]-center[[0,2]],axis=1).max())
        center[1] = bottom
        color = old.find("color").attrib.copy()
        armor = old.find("armor").attrib.copy()
        model = make_ring(outer_radius=radius, thickness=WALL, height=top-bottom,
                          segments=SEGMENTS, lip_height=0, tilt=0, mode="0",
                          center=tuple(center),
                          material=Material(color=color["hex"],gloss=float(color.get("gloss",0)),
                                            armor=float(armor["value"]),
                                            physics=old.get("ignorePhysics")!="true"))
        ids = []
        for k,built in enumerate(model.parts):
            part = built.xml
            part.find("color").attrib = color.copy()
            part.find("armor").attrib = armor.copy()
            if k == 0:
                ident = b.replace(old_id,part,"main_barbette")
            else:
                ident = b.add(part,"7","main_barbette")
            ids.append(ident)
        rings.append({"ids":ids,"center":center.tolist(),"outer_radius_m":radius,
                      "inner_radius_m":radius-WALL,"base_y_m":float(bottom),
                      "top_y_m":float(top)})
    b.record["barbettes"] = {"toolkit":"NavalArt Native Toolkit v1.1, native_core.make_ring",
                             "segments_each":SEGMENTS,"wall_thickness_m":WALL,"rings":rings}
