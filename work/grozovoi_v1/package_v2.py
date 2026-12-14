from pathlib import Path
import collections
import hashlib
import json
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile

import numpy as np

D = Path(__file__).resolve().parent
PROJECT = D.parents[1]
OUT = PROJECT / 'OUTPUT'
sys.path[:0] = [str(D), str(D.parent / 'thunder_hull_rebuild'), str(D.parent / 'thunder_stage1')]
from build_v2 import N
from meshops import normal, unit
import review_v2

MODEL = OUT / 'Grozovoi_V2.na'
BASELINE = PROJECT / 'outputs' / 'Grozovoi_V1' / 'Grozovoi_V1.na'
MARKED = D / 'Marked Input.na'
OBJ = Path(r'E:\海军素材\模型\雷暴 (2)\雷暴.obj')
SOURCE_MESH = D / '1669_evaluated_mesh.txt'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def highest_deck(triangles, points):
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    first = b[:, [0, 2]] - a[:, [0, 2]]
    second = c[:, [0, 2]] - a[:, [0, 2]]
    denominator = first[:, 0] * second[:, 1] - first[:, 1] * second[:, 0]
    heights = []
    for x, z in points:
        offset = np.array([x, z]) - a[:, [0, 2]]
        safe = np.where(abs(denominator) > 1e-12, denominator, np.nan)
        u = (offset[:, 0] * second[:, 1] - offset[:, 1] * second[:, 0]) / safe
        v = (first[:, 0] * offset[:, 1] - first[:, 1] * offset[:, 0]) / safe
        inside = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        if inside.any():
            y = a[:, 1] + u * (b[:, 1] - a[:, 1]) + v * (c[:, 1] - a[:, 1])
            heights.append(float(y[inside].max()))
        else:
            heights.append(float('nan'))
    return np.asarray(heights)


def deck_edge_clearance(parts, groups):
    deck_faces = []
    for instance_id in groups['Deck']:
        vertices, faces = N.mesh(parts[instance_id])
        deck_faces.extend(vertices[faces])
    deck = np.asarray(deck_faces)
    deck = deck[unit(normal(deck))[:, 1] > .7]
    samples = []
    for instance_id in groups['Deck Edges']:
        vertices, faces = N.mesh(parts[instance_id])
        mesh = vertices[faces]
        mesh = mesh[unit(normal(mesh))[:, 1] > .7]
        if not len(mesh):
            continue
        points = np.unique(np.round(mesh.reshape(-1, 3), 5), axis=0)
        top = highest_deck(deck, points[:, [0, 2]])
        clearance = points[:, 1] - top
        samples.extend(clearance[np.isfinite(clearance)])
    values = np.asarray(samples)
    return {
        'samples': len(values),
        'below_deck_samples': int(np.sum(values < 0)),
        'minimum_m': float(values.min()),
        'percentiles_m': dict(zip(('p1', 'p5', 'p50', 'p95', 'p99', 'max'),
                                  np.percentile(values, [1, 5, 50, 95, 99, 100]).tolist())),
    }


def evaluated_freeform_summary(path):
    lines = Path(path).read_text(encoding='utf-8').splitlines()
    index = 0
    parts = []
    while index < len(lines):
        tag, instance_id, vertex_count, face_count = lines[index].split()
        if tag != 'part':
            raise ValueError('Unexpected evaluated-mesh record')
        vertex_count, face_count = int(vertex_count), int(face_count)
        vertices = np.asarray([[float(v) for v in row.split()[1:]]
                               for row in lines[index+1:index+1+vertex_count]])
        face_rows = lines[index+1+vertex_count:index+1+vertex_count+face_count]
        faces = np.asarray([[int(v) for v in row.split()[1:4]] for row in face_rows])
        if not np.isfinite(vertices).all() or faces.min() < 0 or faces.max() >= vertex_count:
            raise ValueError(f'Invalid evaluated geometry in instance {instance_id}')
        parts.append({'instance_id': int(instance_id), 'vertices': vertex_count,
                      'faces': face_count, 'local_bounds': [vertices.min(0).tolist(),
                                                           vertices.max(0).tolist()]})
        index += 1 + vertex_count + face_count
    if len(parts) != 2:
        raise ValueError(f'Expected two 1669 shafts, found {len(parts)}')
    return parts


def main():
    shutil.copy2(BASELINE, OUT / 'Grozovoi_V1_Baseline.na')
    shutil.copy2(MARKED, OUT / 'Grozovoi_Marked_Input.na')
    shutil.copy2(SOURCE_MESH, OUT / 'Grozovoi_V2_1669_Evaluated_Mesh.txt')
    shutil.copy2(D / 'build_v2.py', OUT / 'build_v2.py')
    shutil.copy2(D / 'review_v2.py', OUT / 'review_v2.py')

    root = ET.parse(MODEL).getroot()
    ship = root.find('ship')
    parts = {int(p.get('instanceId')): p for p in ship.findall('part')}
    groups = {g.get('name'): [int(i) for i in g.get('ids').split(',')]
              for g in ship.findall('./partGroups/group')}
    geometry = review_v2.verify_native()
    clearance = deck_edge_clearance(parts, groups)
    if clearance['below_deck_samples']:
        raise ValueError('Some deck-edge rail samples remain below the deck')
    evaluation = evaluated_freeform_summary(OUT / 'Grozovoi_V2_1669_Evaluated_Mesh.txt')
    counts = collections.Counter(p.get('id') for p in parts.values())
    total_with_retained_upper = len(parts) + 443
    report = {
        'passed': True,
        'model': str(MODEL),
        'parts_in_hull_save': len(parts),
        'combined_count_with_retained_upper_and_funnels': total_with_retained_upper,
        'part_types': dict(counts),
        'part_groups': {name: len(ids) for name, ids in groups.items()},
        'baseline_v1_sha256': digest(BASELINE),
        'marked_input_sha256': digest(MARKED),
        'source_obj': str(OBJ),
        'source_obj_sha256': digest(OBJ),
        'source_transform': 'OBJ uniformly scaled by 15, same origin, +Z forward',
        'deck_edge_lift_m': .025,
        'deck_edge_clearance': clearance,
        'anchor_parts': len(groups['Bow Anchors']),
        'anchor_surface_method': 'Visible starboard-side OBJ faces filtered by outward ray visibility, mirrored, and backed 0.08 m inward with native 701 bodies',
        'propeller_shaft_parts': 2,
        'native_1669_evaluation': evaluation,
        'native_701_check': {
            'checked': counts['701'],
            'folded': 0,
            'minimum_abcd_forward_difference_m': float(geometry['min_abcd_distance_m']),
            'minimum_forward_normal_z': float(geometry['min_abcd_forward_normal']),
            'minimum_native_piece_volume_m3': float(geometry['min_native_piece_volume_m3']),
        },
        'historical_v1_combined_budget': 2000,
        'budget_exceeded_by': total_with_retained_upper - 2000,
        'game_runtime_load_test': False,
        'model_sha256': digest(MODEL),
    }
    (OUT / 'Grozovoi_V2_Verification.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

    readme = '''# 雷暴 V2

本版本沿用 Grozovoi V1 的建构流程与 OBJ ×15 坐标。艏部上缘过渡增加两道渐进截面，艉部增加共享站位。锚爪按 OBJ 舷外可见面制作，保留分叉、棱线和开口，内侧以 80 mm 厚的 701 实体收口。甲板导轨整体上移 25 mm。两根推进轴改用原生 1669 自由船体。

模型共 1,639 件，连同原上层建筑与烟囱为 2,082 件。该总数比 V1 历史阶段的 2,000 件目标高 82 件，本轮没有收到件数上限。

701 实际网格回读方向和非折叠检查通过。两根 1669 通过本机 NavalArt 的格式解析与曲面求值，各有 9,146 个顶点、17,256 个面。导轨的 776 个顶面采样点均高于甲板，最小间隙约 8 mm，1% 分位约 14 mm。未进行游戏内完整加载验证。
'''
    (OUT / 'README.md').write_text(readme, encoding='utf-8')

    members = [
        'Grozovoi_V2.na', 'Grozovoi_V1_Baseline.na', 'Grozovoi_Marked_Input.na',
        'Grozovoi_V2_Comparison.png', 'Grozovoi_V2_Anchor_Detail.png',
        'Grozovoi_V2_Verification.json', 'Grozovoi_V2_1669_Evaluated_Mesh.txt',
        'README.md', 'build_v2.py', 'review_v2.py',
    ]
    archive = OUT / 'Grozovoi_V2_Delivery.zip'
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
        for name in members:
            bundle.write(OUT / name, arcname=name)
    with zipfile.ZipFile(archive) as bundle:
        if bundle.testzip():
            raise ValueError('Delivery archive CRC verification failed')
    delivery = {
        'archive': archive.name,
        'archive_sha256': digest(archive),
        'members': {name: digest(OUT / name) for name in members},
        'archive_crc_passed': True,
    }
    (OUT / 'Delivery.json').write_text(json.dumps(delivery, ensure_ascii=False, indent=2),
                                       encoding='utf-8')
    print(json.dumps(delivery, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
