import xml.etree.ElementTree as ET

from fit_radar import native,np
from sculpt import UPPER,shape

HULL="777C7A"
EDGE="929A9A"
GLASS="28383D"
MOUNT="6F797B"


def rect(A,mid,size,color,label,decorative=False):
    i=A.allocate()
    x,y,z=size
    p=native._base(i,0,color,0,5,not decorative)
    data=dict(length=z,height=y,frontWidth=x,backWidth=x,frontSpread=0,backSpread=0,
              upCurve=0,downCurve=0,heightScale=1,heightOffset=0)
    ET.SubElement(p,"data",**{a:native.fmt(b,7) for a,b in data.items()})
    A.parts[i]=native._finish(p,mid,[0,0,0],color,0,5,7)
    A.new[i]={"label":label,"group":UPPER}
    return i


def panel(A,z0,z1,x0,x1,y0,y1,side,color,label,thickness=.038):
    d=.010
    def ring(x,z):
        a,b=sorted([side*(x-d),side*(x+thickness)])
        return shape([a,b],y0,z),shape([a,b],y1,z)
    i=A.pairs(ring(x0,z0),ring(x1,z1),label,color=color)
    A.parts[i].set("ignorePhysics","true")
    return i


def bridge_glazing(A):
    # The bridge house is a flat-ended prism. Use its actual existing wall
    # lines for the glazing and its corner return.
    for center,w in [(-1.824,1.115),(-.606,1.115),(.606,1.115),(1.824,1.115)]:
        rect(A,[center,22.8525,19.307],[w,.535,.049],GLASS,"Pilothouse front glazing",True)
    rect(A,[0,23.362,19.335],[5.275,.174,.13],EDGE,"Pilothouse eyebrow",True)
    for side in (-1,1):
        spans=[(15.21,15.86,4.528,4.528),(15.925,16.54,4.52842,4.53710),
               (16.62,17.276,4.53823,4.54748),(17.36,18.24,4.501,3.621),
               (18.32,19.246,3.541,2.615)]
        for l,r,a,b in spans:
            panel(A,l,r,a,b,22.585,23.120,side,GLASS,"Pilothouse side glazing")
        for l,r,a,b in [(15.16,15.895,4.528,4.528),(15.895,17.313,4.528,4.548),
                        (17.313,19.294,4.548,2.567)]:
            panel(A,l,r,a,b,23.275,23.449,side,EDGE,"Pilothouse eyebrow",.080)


def hangar_lookout(A,t,cc):
    points=np.unique(t[cc[23]].reshape(-1,3),axis=0)
    roof=points[abs(points[:,1]-points[:,1].max())<.0001]
    stages=np.unique(roof[:,2])
    widths=[float(abs(roof[abs(roof[:,2]-z)<.0001,0]).max()) for z in stages]
    y_bottom=15.83318
    z=list(stages)
    A.loft([(w,y_bottom,q) for w,q in zip(widths,z)],
           [(w,18.1227,q) for w,q in zip(widths,z)],"Flight-deck lookout")
    A.loft([(w,18.1227,q) for w,q in zip(widths,z)],
           [(w,18.1727,q) for w,q in zip(widths,z)],"Lookout roof","52575A")
    # The observation booth straddles the hangar's rear edge. Its lower
    # bracket runs back inside the existing roof lip.
    A.loft([(.4335,15.30,-35.8638),(1.3005,15.30,-35.3683),(1.2936,15.50,-35.035)],
           [(.4335,y_bottom,-35.8638),(1.3005,y_bottom,-35.3683),(1.2936,y_bottom,-35.035)],
           "Lookout deck support")
    rect(A,[0,17.65,-35.879],[.75,.48,.046],GLASS,"Lookout aft glazing",True)
    for side in (-1,1):
        panel(A,-35.79,-35.403,.561,1.24,17.41,17.89,side,GLASS,"Lookout corner glazing",.03)
        panel(A,-35.34,-34.35,1.3003,1.294,17.41,17.89,side,GLASS,"Lookout side glazing",.035)


def rail_circle(A,center,r,tube,sides,label):
    y=center[1]
    a=np.arange(sides)*np.pi*2/sides
    p=np.c_[center[0]+r*np.cos(a),np.full(sides,y),center[2]+r*np.sin(a)]
    for start,end in zip(p,np.roll(p,-1,axis=0)):
        A.round(start,end,tube,tube,label,color=MOUNT)
    return p


def equipment(A,t,cc):
    seats=[]
    for component,base_y in [(68,23.6844),(69,23.6844),(71,20.9595),(72,20.9595)]:
        q=t[cc[component]].reshape(-1,3)
        z=(q[:,2].min()+q[:,2].max())*.5
        y=(q[:,1].min()+q[:,1].max())*.5
        radius=abs(q[:,0]).max()
        A.round([0,base_y-.022,z],[0,y-.063,z],1.073,1.043,"Director stand",color=HULL)
        cap=A.round([0,y-.09,z],[0,y+.147,z],1.042,.87,"Director cap",color=MOUNT)
        seats.append((cap,y+.147,z))
        p=rail_circle(A,[0,y+.017,z],radius-.056,.058,12,"Director rim")
        for q in p[::3]:
            A.round([q[0]*.48,y+.014,z+(q[2]-z)*.48],q,.063,.063,"Director rim support",color=MOUNT)

    # Upper signal fixtures wrap the already installed round mast.
    for c in (17,18,19):
        p=t[cc[c]].reshape(-1,3)
        y=(p[:,1].min()+p[:,1].max())*.5
        z=(p[:,2].min()+p[:,2].max())*.5
        radius=max(abs(p[:,0]))-.027
        rail_circle(A,[0,y,z],radius,.028,8,"Upper mast cage")
        A.round([0,y-.077,z],[0,y+.077,z],.37,.37,"Mast cage collar",color=MOUNT)
    p=t[cc[13]].reshape(-1,3)
    z=(p[:,2].min()+p[:,2].max())*.5
    A.round([0,51.688,z],[0,51.958,z],.478,.40,"Mast top cap",color=MOUNT)
    return seats


def side_davits(A,t,cc):
    for side,cases in ((1,(62,63)),(-1,(64,65))):
        for member in cases:
            v=np.unique(t[cc[member]].reshape(-1,3),axis=0)
            z=float((v[:,2].min()+v[:,2].max())*.5)
            ylo,yhi=v[:,1].min(),v[:,1].max()
            lo=v[v[:,1]<ylo+.26].mean(0)
            hi=v[v[:,1]>yhi-.27].mean(0)
            A.round([5.81*side,lo[1],z],lo,.145,.13,"Davit lower bracket",color=HULL)
            A.round(lo,hi,.14,.13,"Davit arm",color=MOUNT)
            A.round([5.82*side,hi[1],z],hi,.11,.105,"Davit upper beam",color=HULL)
            A.round([hi[0],hi[1]-.06,z],[hi[0],hi[1]-.72,z],.07,.048,"Davit hook stem",color=MOUNT)
            rect(A,[5.97*side,float(lo[1])+1.40,z],[.16,2.95,.43],HULL,"Davit mounting spine")
    # Doors on the raised central walls follow the four port/starboard
    # rectangular recesses in the source object.
    for side in (-1,1):
        for z in (17.20, 7.96, 2.65, -7.94):
            height=11.92 if z>-7 else 11.84
            rect(A,[5.957*side,height,z],[.076,1.72,.86],"5D686B","Deckhouse access door",True)
            rect(A,[6.006*side,height+.04,z+.24],[.050,.13,.065],"9DA4A2","Access door handle",True)


def add_upper_details(A,obj,t):
    cc=obj.components()
    bridge_glazing(A)
    hangar_lookout(A,t,cc)
    seats=equipment(A,t,cc)
    side_davits(A,t,cc)
    return seats
