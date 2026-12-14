from probe import *
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(ROOT/'work/schlieffen_v4'));sys.modules.pop('probe');from delivery import raster
ps=parts(tree(D/'forward_geometry_final.na'));stat= {};tri=[];rgb=[];inst=[]
for db in [ROOT/'work/schlieffen_v17_upper/stock.npz',D.parent/'funnels/stock.npz']:
 with np.load(db) as dd: stat.update({k:dd[k] for k in dd.files})
stat['792']=np.load(D/'stock792.npy');
for i,p in ps.items():
 a=xyz(p,'position');code=p.get('id');
 if not(17<a[2]<54 and 6<a[1]<38):continue
 m=ng.mesh(p)
 if m:t=m[0][m[1]]
 elif code in stat:t=(stat[code]*xyz(p,'scale'))@ng.rotation(p.find('rotation')).T+a
 else:continue
 h=p.find('color').get('hex');c=[int(h[j:j+2],16) for j in (0,2,4)];tri.append(t);rgb.append(np.tile(c,(len(t),1)));inst.append(np.tile(i,len(t)))
T=np.concatenate(tri); C=np.concatenate(rgb); I=np.concatenate(inst);im=Image.new('RGB',(1000,684),'#182636');d=ImageDraw.Draw(im)
panels=[('Fore bridge',[0,20,31],[1,.50,.66],17,(6,38,18,51),None),('Wheelhouse and forward platform',[0,23.2,30.4],[.7,.53,1],46,(19.7,25.35,23,34),None),('Side passage and bracing',[6.2,14.8,36],[1,.33,-.38],48,(12.7,16.85,32.3,39.6),'truss'),('Ladder and landing',[5.55,11.65,30.17],[1,.28,-.40],80,(10.2,12.82,28.8,31.7),'ladder')]
for k,(name,ctr,dire,scale,(yb,yt,zb,zt),which) in enumerate(panels):
 mask=(T[:,:,1].max(1)>=yb)&(T[:,:,1].min(1)<=yt)&(T[:,:,2].max(1)>=zb)&(T[:,:,2].min(1)<=zt)
 if which=='truss':mask&=(T[:,:,0].max(1)>4.7)&(T[:,:,1].max(1)<17.01)
 if which=='ladder':mask&=(T[:,:,0].max(1)>4.90)&(T[:,:,1].max(1)<13.05)
 tile=raster(T[mask],C[mask],np.array(ctr),dire,[0,0,-1],(500,310),scale); x=(k%2)*500;y=k//2*342;im.paste(tile,(x,y+30));d.text((x+10,y+10),name,fill='#e9e9e9')
im.save(D/'forward_geometry_check.png')

