from survey_lower import D, INPUT, LIVE, ARCHIVE, PREVIOUS
import sys
sys.path.insert(0,str(PREVIOUS))
from armor_box import STOCK, model, native, np, load, ids, json, rows, as_report, mass_table
from upgrade import xml_xyz
import trim


def main():
    data = LIVE.read_bytes()
    if not INPUT.exists():
        INPUT.write_bytes(data)
    assert INPUT.read_bytes()==data
    model.INPUT,model.STOCK=INPUT,STOCK
    b = model.Ship()
    for i in (*range(864,883),*range(648,653)):
        p=b.old[i]
        v=b.mesh[i].reshape(-1,3) if i in b.mesh else None
        print(i,p.get('id'),p.attrib,p.find('color').get('hex'),p.find('armor').get('value'),
              tuple(x.get('name') for x in b.groups.values() if i in ids(x)),
              'x,y,z',xml_xyz(p.find('position')).round(3).tolist(),
              f'{v.min(0).round(4).tolist()} {v.max(0).round(4).tolist()}' if v is not None else '-')
        if i in (874,651):print([q.attrib for q in p])
    print('smoke',[(i,p.get('id'),p.find('position').attrib,[q.tag for q in p]) for i,p in b.old.items()
                   if any('smoke' in k.lower() for k in p.attrib) or any('smoke' in q.tag.lower() for q in p)])
    for i,p in b.old.items():
        if p.get('id')=='281':
            print('281',i,p.attrib,[q.attrib for q in p])
    trim.D=D
    spec=mass_table(b.old)
    print(json.dumps(as_report(rows(b.old,spec,[]))))


if __name__=='__main__':
    main()
