from assemble_v23 import *
from preview import render,font
from PIL import Image,ImageDraw

def load(p,lo,hi):
    _,_,by,_=read_parts(p)
    t=[];rgb=[];owner=[]
    for i,x in by.items():
        if x.get('id') not in ('0','701'):continue
        pos=vec(x)
        if max(abs(pos[0])-12,abs(pos[2]-11)-16,abs(pos[1]-20)-14)>0:continue
        v,f=ng.mesh(x)
        if not clip(v[None,:,:],lo,hi)[0]:continue
        h=part_color(x)
        t.extend(v[f]);rgb.extend([tuple(int(h[z:z+2],16) for z in (0,2,4))]*len(f));owner.extend([i]*len(f))
    return np.array(t),np.array(rgb),np.array(owner)

if __name__=='__main__':
    used=[INPUT,OUT]
    m={p:load(p,[-6,11,3.5],[6,27,20.5]) for p in used}
    result=json.loads((D/'v23_verification.json').read_text(encoding='utf-8'))
    assert result['sha256']==sha256(OUT.read_bytes()).hexdigest()
    views=[
        ('blue_port',(-.76,.41,.63),[-3.4,13.6,12.3],141),
        ('blue_star',(.80,.45,.58),[3.46,13.75,12.32],132),
        ('green_and_red_aft',(.74,.34,-.54),[.3,20.6,8.8],112),
        ('green_and_red_top',(.43,.88,-.34),[0,21.7,9.5],110),
        ('green_front',(.73,.40,.64),[0,21.7,11.7],101)]
    visibility=Counter()
    for name,v,c,sc in views:
        im=Image.new('RGB',(1020,1280),'#E5EFF3')
        d=ImageDraw.Draw(im)
        for j,p in enumerate(used):
            pic,ids=render(*m[p],(1020,610),v,np.asarray(c),sc)
            d.text((10,j*640+3),('最新标色 V21','V23')[j],font=font(18),fill='#273E49')
            im.paste(pic,(0,j*640+30))
            if j:
                keys,counts=np.unique(ids,return_counts=True)
                for k,x in zip(keys,counts):
                    visibility[int(k)]=max(visibility[int(k)],int(x))
        im.save(D/f'v23_{name}.png')
    roles={int(i):c for i,c in result['roles'].items()}
    for name in ('blue_small_fold','green_large_fold','red_rail_bar'):
        print(name,sum(visibility[i]>10 for i in roles if roles[i]==name),sum(q==name for q in roles.values()))

