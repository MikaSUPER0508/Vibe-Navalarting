from pathlib import Path
s=Path('adjust.py').read_text(encoding='utf8').replace('from dock_delta import *','from current import *').replace("source=Path('input.na')","source=Path('live.na')").replace("assert hashlib.sha256(r.raw).hexdigest()=='edd40522cf5344ff826370d527984fc06806110309fb2f21e31b2850e6c7017e'","assert len(p)==7928")
s=s.replace('def pivot(i,dest):','def pivot(i,dest,dz=0.):').replace('offset=(np.array([0.,dy,0.])',"""if dz:u.find('position').set('z',format(xyz(p[i])[2]+dz,'.8f'))
 offset=(np.array([0.,dy,dz])""")
s=s.replace('assert not armor.intersection',"""liveStats=calibrated(p)
diff=liveStats['offset'][2]
slope=sum(float(stats(p[i],spec)[0])/liveStats['mass']-volume(i)/liveStats['volume'] for i in trim[10:15])
for i in trim[10:15]:pivot(i,y(i),-diff/slope)
assert not armor.intersection""")
s=s.replace('delta=predict(p,f,anchor)','delta=calibrated(f)').replace('assert np.max(np.abs(moments))<.00001','assert np.max(np.abs(np.array(moments)[:,:2]))<.00001 and abs(delta["offset"][2])<.001')
s=s.replace("assert max(abs(t) for t in delta['delta'])<.1","assert max(abs(delta[t]-liveStats[t]) for t in ['mass','hp','volume'])<.01 and .5<delta['wl']<.6")
s=s.replace('dict(dock=delta','dict(before=liveStats,ballast_dz=-diff/slope,dock=delta')
Path('current_fit.py').write_text(s,encoding='utf8')
