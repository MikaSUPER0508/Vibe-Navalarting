from pathlib import Path
p=Path('work/petro_v28_bands/build_v28.py')
s=p.read_text(encoding='utf-8-sig')
i=s.index('            edge=out')
j=s.index('            min_relief',i)
s=s[:i]+'''            # Both the OBJ and these prefabs have a thin ring spaced off
            # the shell, with separate radial attachment feet on the prefab.
            visible=sorted((lo,hi) for lo,hi in spans if hi>out+.08)
            assert visible,('missing perimeter',y,angle,out,spans)
            edge=visible[0][1]
            for lo,hi in visible[1:]:
                assert lo<=edge+.004,('separated rim ends',y,angle,visible)
                edge=max(edge,hi)
            dr=edge-out
            assert .08<dr<.30,(y,angle,out,spans,dr)
'''+s[j:]
i=s.index('                rings.append(v[f])')
s=s[:i]+'''                kind=new[i].get('id')
                local=LIB['v'+kind]
                feet=(local[:,2]<.005) if kind=='1515' else (np.linalg.norm(local[:,[0,2]],axis=1)<.90)
                contact=[]
                for point in v[feet]:
                    origin=np.array([0,point[1],cz])
                    delta=point-origin
                    extent=max(np.concatenate([cast(origin,delta,shell) for shell in body]))
                    contact.append(extent-np.linalg.norm(delta))
                tie=min(contact)
                assert len(contact)>3 and tie>.012,(i,kind,tie)
'''+s[i:]
s=s.replace('center=center_of=body_radii','center=body_radii')
p.write_text(s,encoding='utf-8')
