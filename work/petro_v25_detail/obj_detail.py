from setup import *
from mast_survey import T,G,connected
def summarize(t):
    a,b=t.min((0,1)),t.max((0,1))
    v=np.unique(t.reshape(-1,3),axis=0)
    _,_,w=np.linalg.svd(v-v.mean(0),full_matrices=False)
    dp=(v-v.mean(0))@w[0]
    ep=np.vstack((v[dp<dp.min()+.12].mean(0),v[dp>dp.max()-.12].mean(0)))
    return len(t),np.round(a,4),np.round(b,4),np.round(ep,4)
reg=[
 ('fore_under',[ -3,27.0,1.2],[3,33.17,9.7],['HP_MidBack_2']),
 ('fore_spans',[-8,27,0],[8,32,9.15],['HP_MidBack_2','HP_MidBack_6']),
 ('aft_base',[-3,22.4,-22],[3,24.34,-15.2],['HP_MidBack_2']),
 ('aft_upper',[-1.3,24.4,-22],[1.3,32.25,-20.2],['HP_MidBack_2','HP_MidBack_6']),
 ('small',[-1.4,15.5,-29.6],[1.4,17.2,-25.9],['HP_MidBack_2','HP_MidBack_6'])
]
for nm,lo,hi,cats in reg:
 print('REG',nm)
 for g in cats:
  subs=T[clip(T,lo,hi)&(G==g)]
  for t in connected(subs):
   n,a,b,ep=summarize(t)
   if n>90 or np.any(a<np.asarray(lo)-.02) or np.any(b>np.asarray(hi)+.02):continue
   span=b-a
   if (nm=='fore_under' and span[1]>.22 and (a[1]<b[1]-.18 and b[1]<33.16) or
       nm=='fore_spans' and (n>=12 and max(abs(a[0]),abs(b[0]))>2.1 and span[0]>.35 and abs(b[1]-28.8)<1) or
       nm=='aft_base' and span[1]>.20 and span[2]>.19 or
       nm=='aft_upper' and ((n>=12 and span[1]>.2 and a[1]>29.85) or (n>=7 and (b[1]-a[1])>.65 and span[0]>.1)) or
       nm=='small' and (span[1]>.28 or n>40)):
    print(g,n,a,b,ep.tolist())
