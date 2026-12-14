from probe import *
s=parts(tree(pathlib.Path.home()/'Downloads/Schlieffen-V22.na')); print([(i,p.get('id'),xyz(p,'position').tolist()) for i,p in s.items() if p.get('id') in ('1107','420','832')]);
for i,p in parts(tree(STUDY[0])).items():
 pos=xyz(p,'position');
 if abs(pos[0]-6.45)<2.5 and abs(pos[2]-1.6)<2.5 and 17.8<pos[1]<22.8:print(i,p.get('id'),np.round(pos,2),np.round(xyz(p,'rotation'),1),np.round(xyz(p,'scale'),2))

