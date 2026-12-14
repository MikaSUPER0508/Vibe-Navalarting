from study_v27 import *
from deck_sections import cross
mcur={}
for i,p in cur.items():
 c=vec(p)
 if not (abs(c[0])<8 and 6<c[1]<20 and .2<c[2]<14):continue
 m=load_mesh(p,stock)
 if m:
    v,f=m;mcur[i]=v[f]

def actual_floor(y):
 sc=[]
 for i,t in mcur.items():
    if col(cur[i])!='503435':continue
    q=tris_at(t,y)
    if len(q):sc.append(q)
 return np.concatenate(sc)

def detail():
 for lev,y in enumerate((10.8355,15.3355)):
    pic=Image.new('RGB',(1180,720),(39,52,62));d=ImageDraw.Draw(pic)
    def pt(xz):
        return (xz[0]+5.6)*174+16,(xz[1]-4.77)*174+16
    region=((-5.55,4.8),(.85,8.75))
    def visible(a,c):
        return all(min(t)>-.2 and max(t)<b for t,b in [(list(np.array([pt(a),pt(c)])[:,0]),1181),(list(np.array([pt(a),pt(c)])[:,1]),721)])
    for t in actual_floor(y):
        d.polygon([pt(q) for q in t],fill='#79564F')
    print('LEVEL',y)
    for i,t in mcur.items():
        s=slice_segs(t,y+.51)
        if len(s)==0:continue
        if s[:,:,0].min()>region[1][0] or s[:,:,0].max()<region[0][0] or s[:,:,1].min()>region[1][1] or s[:,:,1].max()<region[0][1]:continue
        kind=cur[i].get('id')
        paint={'0':'#CDD5D7','701':'#CDD5D7','318':'#F283D6'}.get(kind,'#AECDAE')
        for a,e in s:
            d.line([pt(a),pt(e)],fill=paint,width=1)
        xy=s.mean((0,1));xx,yy=pt(xy)
        if 40<xx<1150 and 30<yy<680 and np.linalg.norm(np.ptp(s,axis=(0,1)))>.13:
            d.text((xx,yy),str(i),fill='#FFD98C',stroke_width=1,stroke_fill='#162933')
        if s[:,:,0].min()<-1.3 and s[:,:,1].min()<7.5 and s[:,:,1].max()>5.7:
            print(i,kind,col(cur[i]),s.min((0,1)).round(4).tolist(),s.max((0,1)).round(4).tolist())
    for x in np.arange(-5.5,1.1,.25):
        d.text(pt((x,4.8)),str(x),fill='white')
        ix,jj=pt((x,4.88));d.line([(ix,jj),(ix,jj+9)],fill='white')
    for z in np.arange(5,8.8,.25):
        d.text(pt((-5.5,z)),str(z),fill='white')
    pic.save(D/f'target{lev}.jpg',quality=90)
    for z in np.arange(5.85,7.34,.10):
        print(round(z,4),np.asarray(cross(actual_floor(y),z)).round(4).tolist())
    for i in (16784,16776,16765,16766,17187,16779,16809,16810,16811,16812,17296,17308,17317):
        qq=tris_at(mcur[i],y)
        if len(qq):print('T',i,np.unique(qq.reshape(-1,2).round(5),axis=0).tolist())
if __name__=='__main__':detail()
