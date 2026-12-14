from pathlib import Path
import sys

D=Path(__file__).resolve().parent
V36=D.parent/'alaska_v36'
sys.path.insert(0,str(V36))
from survey_v36 import geometry, groups, ids, load, meshes, native, np, xml_xyz, ROOT, STOCK, points, signature, world, render_view, bytes_color, Image, ImageDraw

INPUT=D/'input.na'
MODEL=D/'Alaska_Hull_V3.7.na'


def survey():
    objects,_,main,_=geometry()
    _,p=load(INPUT)
    stock=np.load(STOCK);ms=meshes(p,stock)
    out=[]
    for i in (1324,1325,1337,1481,1482,1484,1486,1490,1492,1496,1500,1740,1741,1742,1743,1744,1745,1746):
        if i in p:
            out.append((i,native.mesh(p[i])[0].round(4).tolist()))
    print(out[:11])
    for k in (54,70,75,797,798,954,1247,1248,1257,1652,1655):
        if str(k) in stock:
            a=points(stock[str(k)]);print(k,a.min(0).round(4),a.max(0).round(4))
    for key,matches in [(2,[6,21,22,38,45,46,47,48,61,98,99,108,109,110,113,114,119,122,123,124,151,152,153,154,155,156,211,212,219,220]),
                        (7,[4,6,7,8,9,44,45,46,47,54,55,71,72,73,74,81,82,83,86,87,88,89,90,92,93,94,158,164,165,178,179,180,181,182,287,288,289,290,293,294,295,365,366,368,372,373,374,375,379,383,409,410])]:
        o=objects[key];tt=o.vertices[o.faces];cs=o.components()
        board=Image.new('RGB',(740,((len(matches)+5)//6)*145),'#18202B'); pen=ImageDraw.Draw(board)
        for j,i in enumerate(matches):
            v=tt[cs[i]];lo,hi=v.min((0,1)),v.max((0,1));center=(lo+hi)*.5
            xx=(j%6)*123; yy=(j//6)*145
            l=max(.125,float(np.max(hi-lo))*.59)
            img=render_view(v,np.tile([151,164,164],(len(v),1)),np.array([.82,.28,.80]),center,[l,l],52/l)
            board.paste(img,(xx+7,yy+21));pen.text((xx+8,yy+5),f'{key}:{i}',fill='#DFDDC3')
        board.save(D/f'Parts_source_{key}.png')
    triangles=np.concatenate(list(ms.values()));col=np.concatenate([np.tile(bytes_color(p[i]),(len(v),1)) for i,v in ms.items()])
    for name,eye,pivot,half,px in [
        ('bridge_input',[.91,.34,.62],[0,21.8,15],[13,7],41),
        ('flight_step_input',[.46,.36,-1],[0,8.5,-60],[13,5],38),
        ('midworks_input',[1,.42,-.26],[0,16.6,-3.5],[25,11],29),
    ]:
        render_view(triangles,col,np.array(eye),np.array(pivot),half,px).save(D/f'{name}.png')


if __name__=='__main__':
    survey()
