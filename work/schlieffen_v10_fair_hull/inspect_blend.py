from pathlib import Path
import json

import bpy
import numpy as np


def inspect():
    destination = Path(__file__).resolve().parent
    scene = bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    records = []
    parts = {}
    for obj in scene.objects:
        if obj.type != "MESH":
            continue
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        try:
            if not len(mesh.vertices):
                continue
            local = np.empty(len(mesh.vertices) * 3, np.float32)
            mesh.vertices.foreach_get("co", local)
            transform = np.asarray(evaluated.matrix_world)
            world = local.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3]
            record = {"name": obj.name, "mesh": obj.data.name, "vertex_count": len(world),
                      "faces": len(mesh.polygons), "modifiers": [m.type for m in obj.modifiers],
                      "bounds": [world.min(0).tolist(), world.max(0).tolist()],
                      "materials": [m.name for m in mesh.materials if m],
                      "matrix": transform.tolist()}
            records.append(record)
            if np.ptp(world, axis=0).max() < 5 and not any(
                    s in obj.name.lower() for s in ("hull", "bow", "stern", "anchor", "hawse")):
                continue
            mesh.calc_loop_triangles()
            indices = np.empty(len(mesh.loop_triangles) * 3, np.int32)
            mesh.loop_triangles.foreach_get("vertices", indices)
            parts[obj.name] = world[indices.reshape(-1, 3)]
        finally:
            evaluated.to_mesh_clear()
    np.savez_compressed(destination / "blend_meshes.npz", **parts)
    out = {"file": bpy.data.filepath, "units": scene.unit_settings.system,
           "scale_length": scene.unit_settings.scale_length, "objects": records}
    (destination / "blend_inventory.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Mesh objects", len(records))
    for rec in sorted(records, key=lambda r: r["vertex_count"], reverse=True)[:22]:
        print(rec["name"], rec["vertex_count"], np.round(rec["bounds"], 5).tolist(), rec["modifiers"])


inspect()
