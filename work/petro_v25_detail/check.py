from setup import *
from mast_survey import T,G,BOXES,connected
from preview import render
from PIL import Image,ImageDraw
archive=np.load(ROOT/'work/petro_v14_full_audit_20261121/local_prefabs.npz')
def load_mesh(p, extra=None):
    code=p.get('id')
    if code in ('0','701'):return ng.mesh(p)
    data=extra if extra is not None and 'v'+code in extra else archive
    if 'v'+code not in data:return None
    v=data['v'+code]*vec(p,'scale')
    return v@ng.rotation(p.find('rotation')).T+vec(p),data['f'+code]

def projection(b,lo,hi,view,center,w,h,sc,extras=None):
    triangles=[];owners=[];colors=[]
    for i,p in b.items():
        c=vec(p)
        if not np.all(c>=np.array(lo)-[4,5,6]) or not np.all(c<=np.array(hi)+[4,5,6]):continue
        m=load_mesh(p,extras)
        if m is None:continue
        v,f=m
        t=v[f]
        mask=clip(t,lo,hi)
        if not np.any(mask):continue
        t=t[mask]
        h0=col(p) or '81919A'
        colors.extend([list(bytes.fromhex(h0[:6]))]*len(t));owners.extend([i]*len(t));triangles.extend(t)
    return render(np.asarray(triangles),np.asarray(colors),np.asarray(owners),(w,h),view,np.asarray(center),sc)

def main():
    b=read_parts(BASE)[2]
    for n in (826,827,708,1090):
        k='v'+str(n)
        if k in archive:
            v=archive[k];print('STOCK BOUNDS',n,len(v),v.min(0).round(5),v.max(0).round(5))
    for i in (598,599,664,665,15009,15008,15003,83,672,673,674):
        p=b[i];print('ITEM',i,p.get('id'),ET.tostring(p,encoding='unicode').strip()[:450].replace('\n',' '))
    zones=[((-5,23,-.3),(5,41.6,10),[0,32.3,5.5],20),
           ((-2,23,-22.3),(2,32.4,-18.8),[0,27.75,-20.85],35),
           ((-4,8.4,-19),(4,22,-11.2),[0,15.2,-15],25),
           ((-2,10.6,-30.6),(2,18.2,-25.8),[0,14.45,-28.1],41)]
    out=Image.new('RGB',(1184,720),(39,52,63))
    for j,(lo,hi,ctr,sc) in enumerate(zones):
        mask=clip(T,lo,hi)
        s=T[mask];raw=np.tile([146,163,174],(len(s),1))
        im,_=render(s,raw,np.ones(len(s),int),(296,360),(1,.075,.026),np.asarray(ctr),sc)
        out.paste(im,(296*j,0))
        im,_=projection(b,lo,hi,(1,.075,.026),ctr,296,360,sc)
        out.paste(im,(296*j,360))
    out.save(D/'check_masts.jpg',quality=85)
    out=Image.new('RGB',(1200,420),(39,52,63))
    for j,(ix,y) in enumerate([(664,10.202),(665,10.202),(599,10.27)]):
        c=vec(b[ix]);c[1]=y
        lo=c-[2.85,1.8,2.85];hi=c+[2.85,3.1,2.85]
        t,o=projection(b,lo,hi,(.37,1,.29),c,400,420,66)
        out.paste(t,(400*j,0))
        draw=ImageDraw.Draw(out)
        draw.text((400*j+12,14),str(ix),fill='white')
    out.save(D/'check_708.jpg',quality=85)
if __name__=='__main__':main()
