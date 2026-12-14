from basis import *
from shapely.ops import polygonize
def section(v,f,y):
    segments=[]
    for tri in v[f]:
        t=tri[:,1]-y;points=[]
        for i,j in ((0,1),(1,2),(2,0)):
            if t[i]*t[j]<0:
                a=tri[i]+(tri[j]-tri[i])*(-t[i]/(t[j]-t[i]))
                points.append(tuple(np.round(a[[0,2]],6)))
        if len(points)==2 and points[0]!=points[1]:segments.append(LineString(points))
    return closed(list(polygonize(segments)))
def roofs(parts,ids,y):
    tops=[];tall=[]
    for i in ids:
        if i not in parts:continue
        e=parts[i];v,f=ng.mesh(e);lo=v[:,1].min();hi=v[:,1].max()
        if abs(hi-y)<.0002:tops.append(flat_top(e,hi))
        elif lo<y+.0004 and hi>y+.10:tall.append(section(v,f,y+.00039))
    return closed(tops),closed(tall)

