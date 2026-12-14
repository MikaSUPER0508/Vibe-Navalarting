from inspect_v24 import *
from preview import render
from PIL import Image, ImageDraw
from collections import defaultdict

sections=[
('low',[0,9.5,-14],(1,.23,-.034),22),
('plan',[0,8.5,-14],(.06,1,-.02),23),
('aftplan',[0,6.4,-42.5],(.04,1,-.02),78),
]
focus=[-8,4.5,-48],[8,12.6,16]
stock={str(i) for i in range(795,811)}
def root(p):return vec(p)
def target_decks(by):
    report={}
    for i,p in by.items():
        if p.get('id') not in ('0','701'):continue
        c=root(p)
        if max(abs(c[0])-14,abs(c[2]+14)-45,abs(c[1]-8)-10)>0:continue
        v,f=ng.mesh(p)
        if not clip(v[None,:,:],*focus)[0]:continue
        lo,hi=v.min(0),v.max(0)
        if np.ptp(v[:,1])<=.6 and hi[1]>5.5 and abs(c[2])<48:
            report[i]=(lo,hi,p,v,f)
    return report

if __name__=='__main__':
    _,_,by,g=read_parts(SNAP)
    group_names={node.get('hotkey'):node.get('name') for node in ET.parse(SNAP).getroot().findall('.//partGroups/group')}
    print('GROUPS',[(k,group_names[k],len(v)) for k,v in g.items()])
    print('CYLINDER REGION')
    for i,p in by.items():
        c=root(p)
        if np.linalg.norm(c[[0,2]]-[0,-31.455])>2.3 or not 5.0<c[1]<15.6:continue
        info=''
        if p.get('id') in ('0','701'):
            v,f=ng.mesh(p);info=(v.min(0).round(5).tolist(),v.max(0).round(5).tolist())
        print(i,p.get('id'),col(p),[k for k,s in g.items() if i in s],c.round(5).tolist(),info,p.find('data').attrib if p.find('data') is not None else '')
    print('RAILINGS')
    for i,p in by.items():
        c=root(p)
        if p.get('id') not in stock or not -50<c[2]<16 or not 5.4<c[1]<12.7:continue
        print(i,p.get('id'),col(p),[k for k,s in g.items() if i in s],c.round(5).tolist(),vec(p,'rotation').round(4).tolist(),vec(p,'scale').round(5).tolist())
    deck=target_decks(by)
    print('DECK PLAN HEIGHTS',Counter(round(p[1][1],4) for p in deck.values()))
    for i,(lo,hi,p,v,f) in deck.items():
        if col(p) in ('503435','687C88','81919A') or abs(hi[1]-5.9)<.035:
            print('deck',i,col(p),lo.round(4).tolist(),hi.round(4).tolist(),[k for k,s in g.items() if i in s])
    t=[];c=[];owner=[]
    for i,(lo,hi,p,v,f) in deck.items():
        rgb=tuple(int(col(p)[a:a+2],16) for a in (0,2,4)) if col(p) else (70,70,70)
        t.extend(v[f]);c.extend([rgb]*len(f));owner.extend([i]*len(f))
    # Mark current native-rail pivots in the same orthographic projection.
    for name,ctr,view,sc in sections:
        pic,idx=render(np.asarray(t),np.asarray(c),np.asarray(owner),(1740,825),view,np.array(ctr),sc)
        d=ImageDraw.Draw(pic)
        camera=np.asarray(view)/np.linalg.norm(view)
        u=np.cross([0,1,0],camera);u/=np.linalg.norm(u)
        up=np.cross(camera,u)
        for i in sorted(set(idx.ravel())):
            if i<=0:continue
            pix=np.argwhere(idx==i)
            if len(pix)<33:continue
            y,x=pix.mean(0);d.text((x,y),str(i),fill='#FFDF8D')
        for i,p in by.items():
            c0=root(p)
            if p.get('id') not in stock or not -50<c0[2]<16 or not 5.4<c0[1]<12.7:continue
            if name=='aftplan' and not (-47<c0[2]<-36 and c0[1]<7.4):continue
            if name=='plan' and not (8.0<c0[1]<10.0):continue
            point=(c0-ctr)@np.array([u,-up]).T*sc+[870,412.5]
            x,y=point
            if 0<=x<1740 and 0<=y<825:
                color='#FF5050' if col(p)=='FF0000' else '#6DFFE5'
                d.ellipse((x-2,y-2,x+2,y+2),fill=color)
                d.text((x+2,y-10),str(i),fill=color)
        pic.save(D/f'rails_{name}.png')

