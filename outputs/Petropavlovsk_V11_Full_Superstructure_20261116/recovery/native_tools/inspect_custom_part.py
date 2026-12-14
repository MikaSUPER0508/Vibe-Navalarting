"""Read-only .napart structural/count/bounds check for the locally verified schema."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from audit_na import AuditError,load_bytes,write_report
from native_geometry import mesh


def inspect_custom(path,max_parts=None,tolerance=1e-4):
    path=Path(path);raw=path.read_bytes();root=ET.fromstring(raw)
    custom=root.find('customPart') if root.tag=='root' else None
    if custom is None or len(root.findall('customPart'))!=1:
        raise AuditError('Expected one root/customPart, not a renamed .na ship')
    wrapper=ET.Element('root');ship=ET.SubElement(wrapper,'ship')
    for part in custom.findall('part'):ship.append(copy.deepcopy(part))
    base=load_bytes(ET.tostring(wrapper,encoding='utf-8'))
    errors=list(base.report['errors']);warnings=[]
    if not base.parts:errors.append('Custom part contains no native parts')
    try:declared=int(custom.get('Parts',''))
    except ValueError:declared=None
    if declared!=base.report['parts']:errors.append('Parts metadata does not equal actual part count')
    if max_parts is not None and base.report['parts']>max_parts:errors.append('Custom-part count exceeds limit')
    metadata={}
    for name in ['Size'+a for a in 'XYZ']+['Center'+a for a in 'XYZ']:
        try:value=float(custom.get(name,''))
        except ValueError:value=float('nan')
        if not math.isfinite(value) or (name.startswith('Size') and value<0):errors.append('Invalid/missing '+name)
        metadata[name]=value if math.isfinite(value) else None
    bounds=[];unsupported=[]
    for part in base.parts.values():
        result=mesh(part)
        if result is None:
            unsupported.append(dict(instanceId=part.get('instanceId'),id=part.get('id')))
        else:
            v,_=result;bounds.extend([v.min(0),v.max(0)])
    maximum=None;actual=None
    if bounds and not unsupported and all(v is not None for v in metadata.values()):
        pts=np.array(bounds);lo,hi=pts.min(0),pts.max(0)
        size,center=hi-lo,(lo+hi)/2
        expected_size=np.array([metadata['Size'+a] for a in 'XYZ']);expected_center=np.array([metadata['Center'+a] for a in 'XYZ'])
        maximum=float(max(abs(size-expected_size).max(),abs(center-expected_center).max()))
        actual=dict(size=size.tolist(),center=center.tolist(),minimum=lo.tolist(),maximum=hi.tolist())
        if maximum>tolerance:errors.append('Size/Center metadata differs from actual native mesh bounds')
    else:warnings.append('Full bounds not verified because geometry is unsupported or metadata is invalid')
    return dict(passed=not errors,file=str(path.resolve()),sha256=hashlib.sha256(raw).hexdigest(),parts=base.report['parts'],declared_parts=declared,type_counts=base.report['type_counts'],bounds_verified=maximum is not None,maximum_metadata_difference=maximum,bounds_tolerance=tolerance,actual_bounds=actual,unsupported_parts=unsupported,warnings=warnings,errors=errors,game_runtime_test=False)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('file');ap.add_argument('--max-parts',type=int);ap.add_argument('--tolerance',type=float,default=1e-4);ap.add_argument('--out');a=ap.parse_args()
    try:
        if not math.isfinite(a.tolerance) or a.tolerance<0:raise AuditError('Invalid bounds tolerance')
        report=inspect_custom(a.file,a.max_parts,a.tolerance);write_report(report,a.out,[a.file]);return 0 if report['passed'] else 1
    except (AuditError,ET.ParseError,OSError,ValueError) as exc:
        print(json.dumps(dict(passed=False,errors=[str(exc)],game_runtime_test=False),ensure_ascii=False));return 1


if __name__=='__main__':
    raise SystemExit(main())
