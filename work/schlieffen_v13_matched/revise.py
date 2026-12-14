from pathlib import Path
p=Path(__file__).with_name("hawse_obj.py")
s=p.read_text(encoding="utf8")
a=s.index("        core_id,old_core")
b=s.index("        item=copy",a)
s=s[:a]+"""        core_id=spec["barrel"]
        core=edit.parts[core_id]
        core_rot=ng.rotation(core.find("rotation"))
        core_center=rvec(core,"position")
        core_scale=rvec(core,"scale")
        axis=core_rot[:,1]
        cut=.34
        p=core_center+axis*cut
        core_radius=core_scale[0]*.5
        upper=Tube(core_center,core_rot,np.full(2,core_radius),(cut-.052,core_scale[1]*.5))
        upper.install(edit,"455059",label+"上段原位整件管")
        edit.remove([core_id],"源喉口与原甲板通道顺接")
        old_axis=-ring.frame[:,1]
        radial=near-near.mean(0)
        cross=np.cross(old_axis,axis)
        alignment=old_axis@axis
        rotated=radial+np.cross(cross,radial)+np.cross(cross,np.cross(cross,radial))/(1.+alignment)
        rotated/=np.linalg.norm(rotated,axis=1)[:,None]
        far=p+rotated*JOINT*core_radius
        outer_near=near+radial*.17
        outer_far=p+rotated*1.21*core_radius
        connector(edit,near,far,outer_near,outer_far,label+"源喉口到底管内衬")
""" + s[b:]
s=s.replace('item["joints"][1]=[core_id,far.tolist()]','item["barrel"]=upper.instance\n        item["joints"][1]=[upper.instance,far.tolist()]\n        item["joints"][3][0]=upper.instance')
p.write_text(s,encoding="utf8")
