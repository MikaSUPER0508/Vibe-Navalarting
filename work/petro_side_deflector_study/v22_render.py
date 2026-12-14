from assemble_v22 import *
from preview import render,font
from probe import vec
from PIL import Image,ImageDraw

def mesh(path):
    _,_,by,_=read_parts(path)
    t,c,ids=[],[],[]
    for i,p in by.items():
        if p.get('id') not in ('701','0'):continue
        c0=vec(p)
        if max(abs(c0[0])-11,abs(c0[2]-11)-15,abs(c0[1]-20)-13)>0:continue
        v,f=ng.mesh(p)
        if not clip(v[None,:,:],[-5,13.8,3.8],[5,31,19.8])[0]:continue
        h=part_color(p)
        rgb=[int(h[k:k+2],16) for k in (0,2,4)]
        t.extend(v[f]);c.extend([rgb]*len(f));ids.extend([i]*len(f))
    return np.asarray(t),np.asarray(c),np.asarray(ids)

if __name__=='__main__':
    report=json.loads((D/'v22_verification.json').read_text(encoding='utf-8'))
    assert report['final_sha']==sha256(OUT.read_bytes()).hexdigest()
    meshes=[mesh(p) for p in (INPUT,OUT)]
    coverage=Counter()
    for name,v,ctr,sc in [('tower_aft',(.74,.42,-.54),[0,20.4,8.9],94),('tower_top',(.40,1,.22),[0,21.0,9.35],114),
                           ('fold_port',(-.6,.25,-.90),[0,23,5.7],165),('fold_star',(.6,.25,-.90),[0,23,5.7],165),
                           ('yellow',(.60,.43,.80),[0,16.55,15.0],120)]:
        pix=[render(*m,(960,660),v,np.asarray(ctr),sc) for m in meshes]
        im=Image.new('RGB',(960,1380),'#EAF1F5')
        d=ImageDraw.Draw(im)
        for j,(pic,owners) in enumerate(pix):
            d.text((14,5+j*690),('用户修改的 V21','V22')[j],font=font(20),fill='#273C49')
            im.paste(pic,(0,30+j*690))
            if j:
                keys,counts=np.unique(owners,return_counts=True)
                for k,x in zip(keys,counts):
                    coverage[int(k)]=max(coverage[int(k)],int(x))
        im.save(D/f'v22_{name}.png')
    new={k:[int(i) for i,v in report['new_ids'].items() if v==k] for k in report['added']}
    print('coverage',[(k,len(ids),sum(coverage[i]>5 for i in ids)) for k,ids in new.items()])

