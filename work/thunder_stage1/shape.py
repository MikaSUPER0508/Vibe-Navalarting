from collections import Counter
from study import *
from source import load
V,F,G=load()
C=np.load(D/'components.npz')
for k in parts:
    key=k.split('_')[3]
    print('\n',k)
    comps=components(F[k])
    for i in [0,1,2,3,5,7,8,9,10,12,14,15,16,17,18,22,24,34,39,41,42,65,66,90,98,103,118]:
        f=C[key+str(i)]
        if key=='bow' and i not in [0,1,2,3,5,7,8,9,10,12,14,15,16,17,22,24,34,39]:continue
        ix=comps[i]
        t=V[f];n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        h=t.mean(1)
        if i==0 or (key=='midfront' and i==1):
            print('bins',[(int(y),int((np.floor(h[:,1])==y).sum())) for y in sorted(set(np.floor(h[:,1])))])
            print('up flat',np.round(np.quantile(h[(n[:,1]>.95*np.linalg.norm(n,axis=1)),1],np.linspace(0,1,9)),3))
            print('down flat',np.round(np.quantile(h[(n[:,1]<-.95*np.linalg.norm(n,axis=1)),1],np.linspace(0,1,9)),3))
        print(i,len(f),Counter(G[k][j].rsplit('_',1)[-1] for j in ix),t.min((0,1)).round(2),t.max((0,1)).round(2))
colors={0:(130,157,185),1:(180,121,69),2:(185,50,210),3:(50,210,140),7:(201,73,68),8:(201,73,68),15:(60,150,80),16:(195,55,180),17:(195,55,180),22:(243,135,35),23:(243,135,35),24:(238,63,70),25:(238,63,70),49:(120,60,245),50:(120,60,245),51:(170,60,245),52:(170,60,245),62:(330,165,35),63:(330,165,35),220:(150,115,53),221:(150,115,53),242:(90,155,220),243:(90,155,220),240:(215,85,155),241:(215,85,155)}
for title,arr in [('bow_skin',[0,16,17]),('bow_anchor',[0,7,8,22,23,24,25,49,50,51,52,62,63,220,221,240,241,242,243]),('bow_deck',[0,2,3,4,5,6,7,8,9,10,11,16,17,34,39,40,62,63,212,213,220,221])]:
    ts=np.concatenate([V[C['bow'+str(i)]] for i in arr]);cs=np.concatenate([np.tile(colors.get(i,[220,170,65]),(len(C['bow'+str(i)]),1)) for i in arr])
    paint(ts,cs,[0,0,-1],[0,1,0],title+'_side.png',scale=90,limits=(-67,-55,1,7))
    paint(ts,cs,[0,0,1],[1,0,0],title+'_top.png',scale=60,limits=(52,68.5,-5.4,5.4))


