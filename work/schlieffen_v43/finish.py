from pathlib import Path
f=Path('build.py')
s=f.read_text().replace("r.additions[j].find('scale')","r.additions[j].find('color').attrib.update(p[start].find('color').attrib);r.additions[j].find('scale')")
s=s.replace("out=K/",'''for i in [230013,230037]:
 v=verts(r.edits[i]);sel=abs(abs(v[:,0])-5.56078)<.000001
 v[sel,0]=np.sign(v[sel,0])*5.5608;r.mesh(i,v)
out=K/''')
f.write_text(s)
