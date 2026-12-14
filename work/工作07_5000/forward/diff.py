from probe import *
new=parts(tree(pathlib.Path.home()/'Downloads/Schlieffen-V22.na')); old=parts(tree());
def box(p):
 a=v(p) if p.get('id') in ('0','701') else np.asarray([xyz(p,'position')]);return ' '.join('%.2f'%n for n in [*a.min(0),*a.max(0)])
for i in set(old)^set(new):
 p=old.get(i,new.get(i)); po=xyz(p,'position');
 if 17<po[2]<56 and 7<po[1]:print('+' if i in new else '-',i,p.get('id'),p.find('color').get('hex'),box(p))
for study in STUDY:
 print(study.name,collections.Counter(x.get('id') for x in tree(study).findall('part')).most_common(70))

