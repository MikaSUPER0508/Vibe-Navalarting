from survey import *
from PIL import Image, ImageDraw
from shapely.geometry import LineString

def polyunion(p):
    shapes = list(p)
    return unary_union(shapes).buffer(.00006,join_style=2).buffer(-.00006,join_style=2)

def polygons(g):
    return [x for x in getattr(g,'geoms',[g]) if x.geom_type=='Polygon' and x.area>1e-7]

def source_levels(s, y, tol=.016):
    n = np.cross(s[:,1]-s[:,0],s[:,2]-s[:,0])[:,1]
    return polyunion(Polygon(t[:,[0,2]]) for t in s[(abs(s[:,:,1]-y).max(1)<tol)&(n>.00005)])

def top(p, y, tol=.0002):
    m = ng.mesh(p)
    if m is None:
        return Polygon()
    v,f = m
    if y < v[:,1].min() or y > v[:,1].max()+tol:
        return Polygon()
    ts = v[f]
    sel = ts[abs(ts[:,:,1]-y).max(1)<tol]
    return unary_union([Polygon(t[:,[0,2]]) for t in sel if Polygon(t[:,[0,2]]).area>1e-9])

def footprint_at(parts, y, z0=17, z1=57):
    zone = box(-20,z0,20,z1)
    found = {}
    for i,p in parts.items():
        v = world(p)
        if v[:,2].max()<z0 or v[:,2].min()>z1 or v[:,1].max()<y-.00025 or v[:,1].min()>y+.00025:
            continue
        q = top(p,y).intersection(zone)
        if q.area>1e-8:
            found[i]=q
    return found

def annotate(d, geoms, x0, z0, O, face, edge):
    u, v = O; scale = 46
    px = lambda a,b:(u+(a-x0)*scale, v-(b-z0)*scale)
    for geom in geoms:
        for poly in polygons(geom):
            d.polygon([px(*x) for x in poly.exterior.coords], fill=face, outline=edge,width=1)
            for r in poly.interiors: d.line([px(*x) for x in r.coords],fill=edge,width=2)
    return px

if __name__=='__main__':
    A, G = read(HERE.parent/'input.na')
    B, G2 = read(ROOT/'work/schlieffen_v24/finish_guards.na')
    src = np.concatenate(list(source().values()))
    print('source materials',list(source()))
    near=box(-11,17,11,55)
    lofts=[(10.278,10.381,10.406), (12.677,12.778,12.806),(15.077,15.178,15.206),(17.149,17.247,17.275),(19.877,19.978,20.006),(20.627,20.729,20.757),(22.277,22.378,22.406),(23.304,23.406,23.434),(24.677,24.778,24.806),(27.677,27.778,27.806)]
    lines = []
    for so,st,wo in lofts:
        s=source_levels(src,so).intersection(near)
        fa = footprint_at(A, st); wa = footprint_at(A, wo)
        fb = footprint_at(B, st); wb = footprint_at(B, wo)
        f,w=polyunion(fa.values()),polyunion(wa.values())
        old = polyunion(wb.values())
        delta=s.difference(w)
        print('\nlevel',so,st,wo,'source',round(s.area,3),'steel',round(f.area,3),'wood',round(w.area,3),'missing source',round(delta.area,3),'source out of steel and wood',round(s.difference(f.union(w)).area,3))
        print('missing against previous output',set(fb)-set(fa),set(wb)-set(wa))
        for name,g in [('source',s), ('steel',f),('wood',w),('missing',delta)]:
            print(name, [(round(p.area,3),np.round(p.bounds,3).tolist(),[round(Polygon(r).area,4) for r in p.interiors]) for p in sorted(polygons(g),key=lambda p:-p.area)[:16] if p.area>.018])
        im=Image.new('RGB',(1100,1840),'#202328');d=ImageDraw.Draw(im)
        for z in range(17,56):
            y=1790-(z-17)*46
            if z%2==0:d.line((10,y,1080,y),fill='#40454B');d.text((11,y-15),str(z),fill='white')
        annotate(d, [s], -11,17,(35,1790),'#994A3E','#FFAD90')
        annotate(d, fa.values(),-11,17,(35,1790), '#537678','#98D6C9')
        px=annotate(d, wa.values(),-11,17,(35,1790), None,'#ECC07D')
        for ident, poly in wa.items():
            q=poly.representative_point(); d.text(px(q.x,q.y),str(ident),fill='white')
        for i in set(fb)-set(fa):
            q=fb[i].representative_point()
            d.text(px(q.x,q.y),str(i),fill='#FF5EFF')
        d.text((34,24), f'{so}: OBJ brick, steel teal, wood yellow outline, lost steel pink', fill='white')
        im.save(HERE/f'level_{wo:.3f}.png')
