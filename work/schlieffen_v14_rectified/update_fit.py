from pathlib import Path
w=Path(__file__).parent
p=w/"stern_lane.py";s=p.read_text(encoding="utf-8-sig")
s=s.replace('from loft import perimeter','from loft import perimeter\nfrom stern_fair import fair_stern')
a=s.index('    xy=outer[:,:2]');b=s.index('    ids=[]',a)
s=s[:a]+'''    # Start on the player's existing vertical run. A new fit at the
    # intermediate points tracks the normals of neighboring long plates.
    xy=outer[:,:2]*.47+seat[:,:2]*.53
    mid=np.c_[xy,depth(xy)]
    l=len(p);n=len(outer)
    end=[0,l-1,l,n-1]
    mid[end]=.47*outer[end]+.53*seat[end]
    mid,seat=fair_stern(outer,mid,seat,h,(seat-ring.center)@h)
''' + s[b:]
p.write_text(s,encoding="utf8")
p=w/"bow_rect.py";s=p.read_text(encoding="utf8")
s=s.replace('2.,2.55,3.,','2.,2.275,2.55,3.,').replace('132.40,132.65,133.00','132.40,132.65,132.825,133.00').replace('HOLE=(4,10,4,8)','HOLE=(4,10,5,9)')
s=s.replace('    d=np.array([[0.,0.],[.035,0.],[-.035,0.],[0.,.038],[0.,-.038]])',
'''    d=np.array([[dy,dz] for dy in (-.15,-.075,0.,.075,.15)
                for dz in (-.15,-.075,0.,.075,.15)])''')
s=s.replace('    change=np.clip(observed-fair,-.83,.62)*influence','''    change=np.clip(observed-fair,-.83,.62)*influence
    shift=change.reshape(grid[1:-1,1:-1,0].shape)
    neighbors=np.pad(shift,((1,1),(1,1)),mode="constant")
    mean=(neighbors[2:,1:-1]+neighbors[:-2,1:-1]+neighbors[1:-1,2:]+neighbors[1:-1,:-2])*.25
    change=(.76*shift+.24*mean).ravel()''')
p.write_text(s,encoding="utf8")

