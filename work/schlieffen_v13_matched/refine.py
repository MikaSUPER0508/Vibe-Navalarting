from pathlib import Path
w=Path(__file__).parent
p=w/"base.py";s=p.read_text(encoding="utf-8-sig")
s=s.replace('    back[:, 0] *= .80\n    back[:, 0] += np.clip(q[:, 0] - back[:, 0], -.13, .13) - (q[:, 0] - back[:, 0])','    back[:, 0] -= side*np.minimum(.13,.20*abs(q[:, 0]))')
p.write_text(s,encoding="utf8")

p=w/"hawse_obj.py";s=p.read_text(encoding="utf-8-sig")
s=s.replace('Tube, connector, frame_for','Tube, connector, even_directions, frame_for')
s=s.replace('    center,frame,radii=fitted_ring(raw)','    # The isolated forward point belongs to the upper flare of the pocket.\n    # Keep it in the outer relief, fit the annulus to the lower throat.\n    center,frame,radii=fitted_ring(raw[raw[:,2]>133.])\n    center-=frame[:,1]*.085')
s=s.replace('        a=a/radii\n        a/=np.linalg.norm(a,axis=1)[:,None]','''        # Chord lengths on both rings must stay inside the stock wall.
        angle=np.unwrap(np.arctan2(a[:,1]/radii[1],a[:,0]/radii[0]))
        eq=np.arange(len(angle))*np.sign(angle[-1]-angle[0])*2.*np.pi/len(angle)
        eq+=float(np.mean(angle-eq))
        angle=.50*angle+.50*eq
        a=np.c_[np.cos(angle),np.sin(angle)]''')
a=s.index("        seat_d=");b=s.index("        bands.append(seat)",a)
s=s[:a]+'''        well_depth=fair_x(grid,seat[:,1:])-seat[:,0]
        bands=[outer,crest]
        for t in (.28,.59,.85):
            yz=(1.-t)*crest_yz+t*seat[:,1:]
            flat=fair_x(grid,yz)
            observed=flat-survey.values(yz)
            modeled=well_depth*t**1.42
            use=np.isfinite(observed)&(np.linalg.norm(yz-c,axis=1)>raw_limit+.035)
            observed=np.where(use,np.clip(observed,modeled-.085,modeled+.15),modeled)
            adjustment=observed-modeled
            adjustment=(.50*adjustment+.19*(np.roll(adjustment,1)+np.roll(adjustment,-1))
                        +.06*(np.roll(adjustment,2)+np.roll(adjustment,-2)))
            depth=modeled+.60*adjustment
            bands.append(np.c_[flat-np.maximum(.012,depth),yz])
''' + s[b:]
s=s.replace('        rotated/=np.linalg.norm(rotated,axis=1)[:,None]\n        far=p+rotated*JOINT*core_radius','''        param=even_directions(rotated,np.zeros(3),core_rot,np.full(2,core_radius))
        rotated=param@core_rot[:,[0,2]].T
        far=p+rotated*JOINT*core_radius''')
p.write_text(s,encoding="utf8")

p=w/"counter.py";s=p.read_text(encoding="utf-8-sig")
s=s.replace('values.append(linear+(smooth-linear)*np.sin(np.pi*np.clip(t,0.,1.))**2)','values.append(smooth)')
p.write_text(s,encoding="utf8")

