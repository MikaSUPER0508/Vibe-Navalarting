from live_diff import *
from probe import read_obj, vec
from study import section,connected
from collections import Counter
from preview import render,font
from PIL import Image,ImageDraw

NPZ=D/'upper_source.npz'
if not NPZ.exists():
    v,f,l,objs,mats=read_obj()
    q=v[f]
    target=((q[:,:,0].min(1)<6)&(q[:,:,0].max(1)>-6)&(q[:,:,1].max(1)>=15.75)&(q[:,:,1].min(1)<=26)&(q[:,:,2].max(1)>1)&(q[:,:,2].min(1)<16.4))
    np.savez_compressed(NPZ,mesh=q[target],group=np.array(objs)[l[target,0]])
d=np.load(NPZ);Q=d['mesh'];G=d['group'];K=Q[np.char.startswith(G,'HP_MidBack')]
A=Q[G=='HP_MidBack_2']
def survey():
    print('groups',Counter(G).most_common(24))
    for z in (4.63,4.89,5.09,5.38,6.01,6.80,7.1,7.6):
        print('Z',z)
        for n in np.unique(G):
            q=Q[G==n]
            p=section(q,2,z).reshape(-1,2,3)
            m=(p[:,:,0].max(1)<2.8)&(p[:,:,1].min(1)>21.9)&(p[:,:,1].max(1)<25.2)
            se=p[m][:,:,[0,1]]
            if len(se)<1:continue
            if n=='HP_MidBack_2':
                from profile import glom
                print(n,glom(se))
            elif n.startswith(('HP','MP_RM199')):
                print(n,len(se),se.min((0,1)),se.max((0,1)))
    u=A[(A[:,:,1].min(1)>22.02)&(A[:,:,1].max(1)<24.1)&(A[:,:,2].max(1)>3.8)&(A[:,:,2].min(1)<7.9)&(abs(A[:,:,0]).max(1)<2.3)]
    g=connected(u)
    for re in g[:40]:
        print('piece',len(re),re.min((0,1)),re.max((0,1)),Counter(re[:,:,1].round(5).ravel()).most_common(12))
    x=K[(K[:,:,1].max(1)>18)&(K[:,:,1].min(1)<25.1)&(K[:,:,2].max(1)>3)&(K[:,:,2].min(1)<15.5)]
    for n,v,c in [('upper',(0.75,.54,-.62),[0,22.5,8.5]),('upper_side',(1,.16,-.1),[0,22.3,8.7]),('upper_top',(.25,1,.26),[0,22.2,8.4])]:
        rgb=np.tile((163,178,190),(len(x),1))
        im,ids=render(x,rgb,np.arange(len(x)),(1120,800),v,np.asarray(c),118)
        im.save(D/f'obj_full_{n}.png')

if __name__=='__main__':survey()

