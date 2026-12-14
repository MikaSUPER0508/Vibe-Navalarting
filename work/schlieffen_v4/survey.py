from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile

import numpy as np


WORK = Path(__file__).resolve().parent
PROJECT = WORK.parents[1]
sys.path.insert(0, str(PROJECT / 'NavalArt_Agent_Kit/navalart-native-shipwright/scripts'))
import native_geometry as ng

GAME = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
BASE = GAME / '施里芬_船体阶段1_V3.na'
ZIP = Path.home() / 'Downloads/施里芬.zip'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze_inputs():
    if not (WORK / 'Input_V3.na').exists():
        shutil.copyfile(BASE, WORK / 'Input_V3.na')
    with zipfile.ZipFile(ZIP) as archive:
        inputs = [f for f in archive.infolist() if Path(f.filename).suffix.lower() in ('.obj', '.mtl')]
        for entry in inputs:
            target = WORK / ('Source' + Path(entry.filename).suffix.lower())
            if not target.exists():
                target.write_bytes(archive.read(entry))
    return {str(p): sha(p) for p in (ZIP, WORK / 'Source.obj', WORK / 'Source.mtl', WORK / 'Input_V3.na')}


def read_obj(path, scale=15):
    verts = []
    objects = defaultdict(list)
    key = ('default', '')
    with path.open('r', encoding='utf-8-sig', errors='replace') as obj:
        for line in obj:
            fields = line.split()
            if not fields:
                continue
            tag = fields[0]
            if tag == 'v':
                verts.append(tuple(map(float, fields[1:4])))
            elif tag in ('o', 'g'):
                key = (' '.join(fields[1:]), key[1])
            elif tag == 'usemtl':
                key = (key[0], ' '.join(fields[1:]))
            elif tag == 'f':
                indices = [int(f.split('/')[0]) for f in fields[1:]]
                ids = [i - 1 if i > 0 else len(verts) + i for i in indices]
                objects[key].extend((ids[0], ids[j], ids[j + 1]) for j in range(1, len(ids) - 1))
    return np.array(verts) * scale, {k: np.asarray(f, dtype=int) for k, f in objects.items()}


def xyz(e, tag, default=0):
    node = e.find(tag)
    return [float(node.get(axis, default)) if node is not None else default for axis in 'xyz']


def bounds(v):
    return np.round([v.min(0), v.max(0)], 5).tolist()


def inspect_save(path, reference=False):
    ship = ET.parse(path).getroot().find('ship')
    parts = ship.findall('part')
    stats = defaultdict(list)
    instances = []
    aft = min(xyz(e, 'position')[2] for e in parts)
    fore = max(xyz(e, 'position')[2] for e in parts)
    for e in parts:
        pos = xyz(e, 'position')
        if reference and aft + 24 < pos[2] < fore - 24 and e.get('id') not in ('84', '85', '893', '894', '1194', '1669'):
            continue
        m = ng.mesh(e)
        if m:
            v, f = m
            stats[e.get('id')].append(v)
        else:
            v = np.array([pos])
        c = e.find('color')
        instances.append(dict(id=e.get('instanceId'), type=e.get('id'), pos=pos, rotation=xyz(e, 'rotation'),
                              scale=xyz(e, 'scale', 1), color=c.get('hex') if c is not None else None,
                              bounds=bounds(v), design=[dict(d.attrib) for d in e
                              if d.tag in ('data', 'vertexData', 'advancedHullDesign')],
                              world_v=np.round(v, 6).tolist() if reference and m else None))
    return dict(path=str(path), sha256=sha(path), count=len(parts), types=Counter(e.get('id') for e in parts),
                native_bounds={k: bounds(np.concatenate(v)) for k, v in stats.items()},
                groups=[dict(g.attrib) for g in ship.findall('./partGroups/group')], instances=instances)


if __name__ == '__main__':
    inputs = freeze_inputs()
    verts, objects = read_obj(WORK / 'Source.obj')
    overview = [dict(object=k[0], material=k[1], triangles=len(f), bounds=bounds(verts[f.reshape(-1)]))
                for k, f in objects.items()]
    base = inspect_save(WORK / 'Input_V3.na')
    refs = [GAME / name for name in ('USSR Petropavlovsk.na', 'HMS Vanguard.na', 'RM Napoli.2.na', 'Grozovoi_V52.na')]
    refs.append(Path('E:/海军素材/ShipSaves/HMS Invincible.na'))
    report = dict(inputs=inputs, source={'scale': 15, 'objects': overview, 'bounds': bounds(verts)},
                  base=base, references=[inspect_save(path, True) for path in refs])
    (WORK / 'Survey.json').write_text(json.dumps(report, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('Base', base['count'], base['types'], base['native_bounds'])
    print('Groups', [(g.get('name'), len(g.get('ids', '').split(','))) for g in base['groups']])
    print('References', [(Path(x['path']).name, x['count'], len(x['instances'])) for x in report['references']])
    print('OBJ', verts.shape, len(objects), bounds(verts))
    for p in sorted(overview, key=lambda x: -x['triangles'])[:65]:
        print(p['object'], p['material'], p['triangles'], p['bounds'])
