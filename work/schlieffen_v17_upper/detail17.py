from pathlib import Path
w=Path(__file__).parent
p=w/"fittings17.py";s=p.read_text(encoding="utf8")
s=s.replace('def bow_fittings(e,deck):','''def attach_tip(e,deck):
    # Complete the missing narrow center deck sitting between V16's
    # paired right/left rim pieces 6219 and 6220.
    old=e.meshes[6219][0]
    stations=np.unique(old[:,2].round(5))
    assert len(stations)==2
    band=[]
    for z in stations:
        limb=old[abs(old[:,2]-z)<.0001]
        inner=limb[:,0].min()
        y=limb[:,1].min()
        hi=limb[:,1].max()
        band.append(np.array([[-inner,y,z],[inner,y,z],[inner,hi,z],[-inner,hi,z]]))
    i=e.slab(FLOOR,band[0],band[1],METAL,role="艏尖导缆底座缺口齐平补板",armor=5)
    deck=Deck(e)
    links=[]
    contacts=[]
    stations=(141.545,141.66455,142.253845,142.74894,143.144085)
    for side in (1.,-1.):
        eaves=[]
        for z in stations:
            x,y,z=deck.edge(z,side)
            inner=x-side*np.interp(z,[141.545,143.144085],[.46,.56])
            eaves.append(np.array([[inner,y-.038,z],[x-side*.009,y-.037,z],
                                    [x,y,z],[inner,y+.087,z]]))
            contacts.append([x,y,z])
        for a,b in zip(eaves,eaves[1:]):
            links.append(e.slab(FIXTURE,a,b,GRAY,role="导缆底脚沿勾边共曲线座",armor=6))
    e.plan["tip_rim"]=dict(infill=i, mounts=links, contacts=contacts)
    return Deck(e)


def bow_fittings(e,deck):
    deck=attach_tip(e,deck)''')
s=s.replace('    construct_tip(e)','    construct_tip(e)\n    e.plan["fairlead"]["rim_foot_ids"]=e.plan["tip_rim"]["mounts"]')
s=s.replace('                                  roof=row[:,2].tolist()))','                                  roof=row[:,2].tolist()))\n    return deck')
p.write_text(s,encoding="utf8")
p=w/"build17.py";s=p.read_text(encoding="utf8").replace("    bow_fittings(e,deck)","    deck=bow_fittings(e,deck)")
p.write_text(s,encoding="utf8")
p=w/"hull17.py";s=p.read_text(encoding="utf8").replace('(5.49,5.50,WOOD,WOOD_COLOR,True)','(5.49,5.50,WOOD,METAL,False)')
p.write_text(s,encoding="utf8")
p=w/"rail17.py";s=p.read_text(encoding="utf8").replace('length/base),GRAY,physics=False','length/base),"55666D",physics=False')
p.write_text(s,encoding="utf8")
p=w/"stack17.py";s=p.read_text(encoding="utf8")
s=s.replace('(23.06,3.06,5.63),(25.58,2.54,5.18)','(23.06,3.06,5.63),(24.47,2.83,5.35),(25.58,2.54,5.18)')
s=s.replace('        # Side intake trunk,','''        for side in (-1.,1.):
            bearings.append(e.beam(STACK,[side*1.10,top-.02,z-2.52],
                                   [side*2.55,top-.62,z-1.42],.12,.125,label+"帽口斜撑",DARK))
        bearings.append(e.beam(STACK,[-2.58,top-.27,z+.60],[2.58,top-.27,z+.60],
                              .105,.128,label+"横架中承梁",DARK))
        # Side intake trunk,''')
p.write_text(s,encoding="utf8")

