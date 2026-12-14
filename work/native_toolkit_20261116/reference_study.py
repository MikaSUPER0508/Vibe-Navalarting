from pathlib import Path
import sys, json, hashlib, shutil
import xml.etree.ElementTree as ET

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / '_deps'))
sys.path.insert(0, r'C:\Users\11596\.codex\skills\navalart-native-shipwright\scripts')
import numpy as np
import native_geometry as ng


def main():
    reports = []
    for number in (1, 2):
        src = Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\CustomParts') / f'素材{number}' / f'素材{number}.napart'
        raw = src.read_bytes()
        target = BASE / 'inputs' / f'reference_{number}.napart'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        root = ET.fromstring(raw); cp = root.find('customPart')
        records = []; allv = []
        for part in cp.findall('part'):
            v, f = ng.mesh(part); allv.append(v)
            records.append(dict(id=part.get('id'), instanceId=part.get('instanceId'),
                                data=part.find('data').attrib if part.find('data') is not None else None,
                                rotation=part.find('rotation').attrib, scale=part.find('scale').attrib,
                                bounds=[v.min(0).tolist(), v.max(0).tolist()], signed_volume=ng.volume(v, f)))
        vv = np.concatenate(allv)
        types = {k: sum(p['id'] == k for p in records) for k in ('0','701')}
        report = dict(source=str(src), sha256=hashlib.sha256(raw).hexdigest(), parts=len(records), types=types,
                      declared=cp.attrib, actual_bounds=[vv.min(0).tolist(), vv.max(0).tolist()], records=records)
        if number == 2:
            vertical = [v for p,v in zip(records, allv) if p['data']['heightOffset'] == '0']
            pts = np.unique(np.round(np.concatenate(vertical)[:,[0,2]], 5), axis=0)
            # Fit a common centre and two concentric radii by iteratively separating the radial bands.
            center = np.mean(pts, axis=0)
            # The tangent normals of the upright panel centre lines give a stable centre estimate.
            aa=[]; bb=[]
            for part in cp.findall('part'):
                if part.find('data').get('heightOffset') != '0': continue
                yaw=np.radians(float(part.find('rotation').get('y')))
                tangent=np.array([np.cos(yaw),-np.sin(yaw)])
                pos=np.array([float(part.find('position').get(k)) for k in ('x','z')])
                aa.append(tangent); bb.append(tangent@pos)
            center=np.linalg.lstsq(np.array(aa),np.array(bb),rcond=None)[0]
            radii=np.linalg.norm(pts-center,axis=1)
            upper=np.concatenate([v for p,v in zip(records,allv) if p['data']['heightOffset'] != '0'])
            report['reference_construction']=dict(center_xz=center.tolist(),
                    upright_vertex_radii_range=[float(radii.min()),float(radii.max())],
                    upper_height_range=[float(upper[:,1].min()),float(upper[:,1].max())],
                    upper_outer_radius=float(np.linalg.norm(upper[:,[0,2]]-center,axis=1).max()),
                    method='Two clamped-front 0 wedges for each upright sector; no rigidly rotated full wall.')
        reports.append(report)
        print(json.dumps({k:v for k,v in report.items() if k!='records'},ensure_ascii=False,indent=2))
    (BASE/'reference_analysis.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__': main()
