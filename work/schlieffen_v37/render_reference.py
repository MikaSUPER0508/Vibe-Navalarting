import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
source = np.load(HERE / "source_surfaces.npz")

scene = bpy.context.scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "MATERIAL"
scene.display.shading.show_cavity = True
scene.display.shading.cavity_type = "BOTH"
scene.display.shading.show_shadows = True
scene.display.shading.background_type = "WORLD"
scene.world.color = (.055, .07, .09)
scene.view_settings.view_transform = "Standard"

material = bpy.data.materials.new("Reference shell")
material.diffuse_color = (.37, .41, .44, 1)
for name in source.files:
    triangles = source[name]
    vertices, face = np.unique(triangles.reshape(-1, 3), axis=0, return_inverse=True)
    coords = vertices[:, [0, 2, 1]] * [1, -1, 1]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(coords.tolist(), [], face.reshape(-1, 3).tolist())
    mesh.materials.append(material)
    ob = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(ob)

camera = bpy.data.cameras.new("OBJ comparison")
view = bpy.data.objects.new("OBJ comparison", camera)
scene.collection.objects.link(view)
scene.camera = view
camera.type = "ORTHO"
camera.clip_end = 2000
scene.render.resolution_percentage = 100
for key, (location, look, zoom, width, height) in json.loads((HERE/"views.json").read_text("utf-8")).items():
    view.location = location
    view.rotation_euler = (Vector(look) - view.location).to_track_quat("-Z", "Y").to_euler()
    camera.ortho_scale = zoom
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.filepath = str(HERE/f"obj_{key}.png")
    bpy.ops.render.render(write_still=True)
