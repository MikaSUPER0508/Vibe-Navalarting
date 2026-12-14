import sys
from inventory import D, INPUT
sys.path.insert(0,str(D.parent/'alaska_cgn42_rails'))
from upgrade import STOCK, model, native, np, xml_xyz, ids, mass_table, as_report, rows
import trim

model.INPUT = INPUT
model.STOCK = STOCK
b = model.Ship()
zones = ('Underwater hull','Waterline lower','Waterline','Topsides','Main deck')
for i,p in b.old.items():
    if p.find('color').get('hex')=='D2CDC0' or p.get('id')=='249':
        m = b.mesh.get(i)
        color = p.find('color').get('hex')
        key = [name for name in zones if i in ids(b.groups[name])]
        if m is not None:
            v = m.reshape(-1,3)
            print(i,p.get('id'),color,key,v.min(0).round(4),v.max(0).round(4))
for i in (309,310,311,312,313,314,315,316,320,962,963,964,965,3306,3307,3308,3309):
    p = b.old.get(i)
    if p is None: continue
    print(i,p.attrib,p.find('color').attrib,p.find('armor').attrib,p.find('position').attrib)
    if p.get('id')=='701':
        v,f = native.mesh(p)
        print(v.round(6).tolist())
print('ship',b.ship.attrib)
print('assembly assets missing',sorted({p.get('id') for i,p in b.old.items() if i not in b.mesh}))
print('potential missile launchers and boxes',[(i,p.get('id'),p.get('partName'),xml_xyz(p.find('position')).round(2).tolist())
      for i,p in b.old.items() if p.get('id')=='249' or p.get('isCustomPart')=='true' or i in range(1551,1569)])
trim.D = D
print('hydro',as_report(rows(b.old,mass_table(b.old),[])))
