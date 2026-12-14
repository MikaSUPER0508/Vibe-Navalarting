import numpy as np

from survey_rebuild import OBJ, resolved, sha
from build_rebuild import End, Ship, FINAL
from mesh_patch import edge_loops, polygons, triangles, combine_pairs, simplify_flat_fans, source
from sections import cut, crossings


def show(name, collection):
    u=np.asarray(collection)
    print(name, len(u), [(len(q),q.min(0).round(3).tolist(),q.max(0).round(3).tolist(),q.mean(0).round(3).tolist()) for q in edge_loops(u)])


if __name__=='__main__':
    h,d,s,f,l=source()
    from anchor_probe import boundaries
    from build_v7 import pipe_centers
    for shell,deck,nn,ee,test,diam in ((h,d,8,5,5.65,.62),(s,f,6,6,2.60,.40)):
        print('loops',[(len(q),q[:,0].mean()) for q in boundaries(shell)],[(len(q),q[:,0].mean()) for q in boundaries(deck)])
        mouth=next(q for q in boundaries(shell) if len(q)==nn and q[:,0].mean()>-.001)
        exit=next(q for q in boundaries(deck) if len(q)==ee and q[:,0].mean()>-.001)
        a,b=pipe_centers(mouth,exit,test,diam)
        print('MOUTH',mouth.mean(0),'normal',np.linalg.svd(mouth-mouth.mean(0))[2][-1],'DECK',exit.mean(0),'pipe',a,b)
    show('Bow full',h);show('Bow deck',d)
    from delivery import raster
    from PIL import Image
    pages=Image.new('RGB',(1140,640),'#15222e')
    for i,(title,target,geom,angles) in enumerate([('Bow',[2.5,6.4,133.7],np.r_[h,d],[(1,.1,.22),(.72,.56,.40),(.38,.36,-.88)]),('Stern',[0,3.38,-137.1],np.r_[s,f,l],[(.12,.14,-1),(.64,.52,-.65),(-.62,.28,-.70)])]):
        for j,angle in enumerate(angles):
            col=np.repeat([[141,153,166]],len(geom),axis=0)
            axis=np.array(angle)/np.linalg.norm(angle)
            right=np.cross([0,1,0],axis);right/=np.linalg.norm(right)
            im=raster(geom,col,np.array(target),axis,right,(380,320),46. if i==0 else 61.)
            pages.paste(im,(j*380,i*320))
    pages.save('work/schlieffen_rebuild/Raw_V9.png')
    m=Ship(); b=End(m,h,d,116.,1); a=End(m,s,f,-114.,-1)
    print('INPUT',sha(FINAL),OBJ)
    for e in (b,a):
        print(e.tag);print(np.c_[e.levels,e.rows[:,-1,1],e.rows[:,-2,1,::2]].round(4))
        for ix in (0,1,3,5,-2,-1):
            print(ix,e.rows[ix,:,1,::2].round(3).tolist())
    for bounds in ([130.4,136.42,4.17,8.0],[130.4,136.42,4.17,8.32],[131.55,136.28,4.17,8.33],[131.55,136.28,4.17,8.18]):
        z,Z,y,Y=bounds
        t=np.array(list(triangles(polygons(h,[(0,.5,1),(2,z,1),(2,Z,-1),(1,y,1),(1,Y,-1)]))))
        s1,_,_=simplify_flat_fans(t,.006)
        show(bounds,t);print('reduced',len(combine_pairs(s1,.003)))
    show('Stern',s);show('Raw stern liner',l)
    for yz in [4.28,5.,5.5,6.,6.63,7.,7.6,8.,8.3]:
        print('X raw',yz,[crossings(cut(h,2,z),1,[yz],0)[0].round(3).tolist() for z in (131.5,132.,132.5,133.,133.5,134.,134.5,135.,135.5,136.)])
