from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import hashlib
import sys

import numpy as np
from PIL import Image, ImageDraw

D = Path(__file__).resolve().parent
SCALE = 68.80939110569811


def load(archive):
    with ZipFile(archive) as package:
        obj = package.read(next(n for n in package.namelist() if n.endswith('.obj')))
        mtl = package.read(next(n for n in package.namelist() if n.endswith('.mtl')))
        textures = {n: Image.open(BytesIO(package.read(n))).convert('RGB')
                    for n in package.namelist() if n.endswith('.jpg') and 'spec' not in n}
    materials = {}
    for line in mtl.decode().splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] == 'newmtl':
            material = fields[1]
        if fields[0] == 'map_Kd':
            materials[material] = fields[1]
    vertices, uv, objects = [], [], defaultdict(list)
    for line in obj.decode().splitlines():
        fields = line.split()
        if not fields:
            continue
        tag = fields[0]
        if tag == 'v':
            vertices.append(tuple(map(float, fields[1:4])))
        elif tag == 'vt':
            uv.append(tuple(map(float, fields[1:3])))
        elif tag == 'o':
            name = fields[1].split('los_angeles_')[-1]
        elif tag == 'usemtl':
            material = fields[1]
        elif tag == 'f':
            references = [tuple(int(x) - 1 for x in field.split('/')[:2]) for field in fields[1:]]
            for i in range(1, len(references) - 1):
                objects[name].append((references[0], references[i], references[i+1], materials[material]))
    return np.array(vertices)*SCALE, np.array(uv), objects, textures, hashlib.sha256(obj).hexdigest()


def components(vertices, faces):
    points, unique_ids = np.unique(vertices, axis=0, return_inverse=True)
    parent = list(range(len(points)))

    def root(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for face in faces:
        a, b, c = (unique_ids[v[0]] for v in face[:3])
        parent[root(b)] = root(a)
        parent[root(c)] = root(a)
    groups = defaultdict(list)
    for face in faces:
        groups[root(unique_ids[face[0][0]])].append(face)
    return sorted(groups.values(), key=len, reverse=True)


def indices(faces):
    return np.array([[reference[0] for reference in f[:3]] for f in faces])


def textured_preview(vertices, uv, objects, textures):
    for direction, depth, dimensions in [('side',0,(2,1)),('top',1,(2,0))]:
        canvas = Image.new('RGB',(1510,340),'#b9c4cd')
        draw = ImageDraw.Draw(canvas)
        rows = []
        for name, faces in objects.items():
            if name not in ('5','rudders_7','sailplanes_8','sternplanes_9','sail_surfaced_10','prop_6'):
                continue
            for face in faces:
                ids, uids = zip(*face[:3])
                p = vertices[list(ids)]
                image = textures[face[3]]
                u,v = uv[list(uids)].mean(0)
                color = image.getpixel((min(image.width-1,int(u%1*image.width)),
                                        min(image.height-1,int((1-v)%1*image.height))))
                rows.append((float(p[:,depth].mean()),p[:,dimensions],color))
        for _,p,color in sorted(rows,key=lambda row: row[0]):
            draw.polygon([(755+x*12.5,194-y*12.5) for x,y in p],fill=color)
        for y in range(-5,11):
            draw.text((15,194-y*12.5-6),str(y),fill='black')
        draw.text((35,25),direction,fill='black')
        canvas.save(D/f'source_{direction}.png')


def study(archive):
    vertices, uv, objects, textures, digest = load(archive)
    print('source sha256', digest)
    for name, faces in objects.items():
        if name not in ('5','rudders_7','sailplanes_8','sternplanes_9','sail_surfaced_10','prop_6'):
            continue
        for j, group in enumerate(components(vertices, faces)):
            pts = vertices[indices(group)].reshape(-1,3)
            print(name,j,len(group),np.round(pts.min(0),3),np.round(pts.max(0),3))
    texture = textures['textures/usn_ssn_los_angeles_tx.jpg']
    texture.resize((1024,1024)).save(D/'texture_atlas.png')
    textured_preview(vertices,uv,objects,textures)


if __name__ == '__main__':
    study(Path(sys.argv[1]))
