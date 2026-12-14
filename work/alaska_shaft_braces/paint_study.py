from probe import D,geometry,np,load,native,INPUT
from study import Image,ImageDraw,texture


def projected_deck(obj,tri_ids,atlas,scale=9.):
    x0,z0=-12.5,-108.5
    w,h=int(25*scale),int(217*scale)
    depth=np.full((h,w),-1e8)
    rgb=np.zeros((h,w,3),dtype=np.uint8)
    for f in tri_ids:
        t=obj.vertices[obj.faces[f]]
        p=(t[:,[0,2]]-[x0,z0])*scale
        y=t[:,1]
        u=np.array([p[1]-p[0],p[2]-p[0]])
        if abs(np.linalg.det(u))<.000001:
            continue
        minx,minz=np.maximum(np.floor(p.min(0)).astype(int),0)
        maxx,maxz=np.minimum(np.ceil(p.max(0)).astype(int),[w,h])
        xx,zz=np.meshgrid(np.arange(minx,maxx)+.5,np.arange(minz,maxz)+.5)
        uv=(np.stack((xx,zz),axis=-1)-p[0])@np.linalg.inv(u)
        b,c=uv[...,0],uv[...,1]
        bar=np.stack([1-b-c,b,c],axis=-1)
        ytest=bar@y
        region=depth[minz:maxz,minx:maxx]
        good=np.all(bar>=-.00001,axis=-1)&(ytest>region)
        imuv=bar[good]@obj.uv[f]
        uv_cols=(np.mod(imuv[:,0],1)*atlas.shape[1]).astype(int)
        uv_rows=(np.mod(1-imuv[:,1],1)*atlas.shape[0]).astype(int)
        rgb[minz:maxz,minx:maxx][good]=atlas[uv_rows,uv_cols]
        region[good]=ytest[good]
    return rgb,depth,(x0,z0,scale)


if __name__=="__main__":
    o,_,t,_=geometry()
    atlas=texture("usn_cgn_alaska_deck_tx.jpg")
    Image.fromarray(atlas).save(D/"Deck_atlas.png")
    deck=o[5]
    k=deck.components()
    active=np.concatenate([k[i] for i in (0,3,5,7)])
    rgb,d,extent=projected_deck(deck,active,atlas)
    im=Image.fromarray(rgb).transpose(Image.Transpose.ROTATE_90)
    sh=Image.new("RGB",(im.width,im.height+34),"#18202b")
    sh.paste(im,(0,29))
    draw=ImageDraw.Draw(sh)
    for z in range(-100,106,10):
        x=int((z-extent[1])*extent[2])
        draw.text((x-14,6),str(z),fill="white")
        draw.line((x,23,x,27),fill="white")
    sh.save(D/"Deck_uv.png")
    np.savez_compressed(D/"Deck_uv.npz",rgb=rgb,depth=d,extent=extent)
