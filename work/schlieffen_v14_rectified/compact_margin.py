from pathlib import Path
w=Path(__file__).parent
p=w/"bow_rect.py";s=p.read_text(encoding="utf8")
s=s.replace('HOLE=(5,9,6,9)','HOLE=(5,9,6,9)\nLONG_MARGIN={(1,0),(1,1),(3,0),(3,1),(1,10),(1,11)}')
s=s.replace('    y0,y1,z0,z1=HOLE','''    for i,j in LONG_MARGIN:
        ratio=(ROWS[i+1]-ROWS[i])/(ROWS[i+2]-ROWS[i])
        grid[i+1,j:j+2]=(1.-ratio)*grid[i,j:j+2]+ratio*grid[i+2,j:j+2]
    y0,y1,z0,z1=HOLE''')
s=s.replace('''                pts=np.array([grid[i,j],grid[i,j+1],grid[i+1,j+1],grid[i+1,j]])*mirror''',
'''                if (i-1,j) in LONG_MARGIN:
                    continue
                end=i+2 if (i,j) in LONG_MARGIN else i+1
                pts=np.array([grid[i,j],grid[i,j+1],grid[end,j+1],grid[end,j]])*mirror''')
p.write_text(s,encoding="utf8")
p=w/"check_bow_exposure.py";s=p.read_text(encoding="utf-8-sig")
s=s.replace('def visible(mesh,parts,groups,op,side):','def visible(mesh,parts,groups,op,side,published=None):')
s=s.replace('    tris=[]','    if published is not None:\n        old=published\n    tris=[]')
s=s.replace('    for j,v in enumerate(dirs):','    result=[]\n    for j,v in enumerate(dirs):')
s=s.replace('        print(side,j,int(seen.sum()),int(exposed.sum()))','        result.append(int(exposed.sum()))\n        print(side,j,int(seen.sum()),int(exposed.sum()))')
s=s.replace('            pic.save(HERE/f"pipe_check_{j}.png")','            pic.save(HERE/f"pipe_check_{j}.png")\n    return result')
s=s.replace('        visible(m,ids,g,V13["openings"][0],1.)','''        plan=json.loads((HERE/"build.json").read_bytes())
        visible(m,ids,g,V13["openings"][0],1.,None if p==INPUT else plan["bow"][0]["liner"])''')
p.write_text(s,encoding="utf8")

