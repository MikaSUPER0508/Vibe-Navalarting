from study import *
from orthogonal import SourceHull, cut
from build import native


def report(parts, v, colors):
    ids = [int(p.get('instanceId')) for p in parts]
    for z in [-85,-80,-77.3,-75,-74,-73,-72,-71,-70.5,-70,-69.5,-69,-68,-67,-65.5,-62,-60.5,-60,-58,-55,-50,-45,39.9,40.1,50.1,69.9,70.1,71.1,79.8,88.1,96.5,100.4,104.2,106.3]:
        q = v[(v[:,:,2].min(1)<z)&(v[:,:,2].max(1)>z)]
        selection = [i for i in range(len(v)) if v[i,:,2].min()<z<v[i,:,2].max()]
        print(f'Z {z:7.2f} {len(q):2} | under {sum(w[:,1].max()<=.001 for w in q)}')
        print(' '.join(f'{ids[i]}({v[i,:,1].min():.1f},{v[i,:,1].max():.1f})' for i in selection))
    for i in range(len(v)):
        w=v[i]
        if 1640<=ids[i]<=1665 or 1767<=ids[i]<=1796 or 1825<=ids[i]<=1845:
            print(ids[i], colors[i], np.round(w[[0,2,4,6]],3).tolist())


def draw_sections(v):
    src=SourceHull()
    sections=[-78,-70,-65,-60,-55,40,50,60,70,73,79.7,84,87.8,93.4,97.5,100.65,103.1,105.5]
    from PIL import ImageDraw, ImageFont
    im=Image.new('RGB',(1494, 1110),(25,30,39))
    draw=ImageDraw.Draw(im)
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',15)
    t=v[:,F].reshape(-1,3,3)
    for i,z in enumerate(sections):
        col,row=i%6,i//6
        origin=np.array([col*249+9,row*370+213])
        draw.text((col*249+10,row*370+8),f'Z {z:g} / OBJ cyan',font=font,fill='white')
        for mesh,style in [(t,'#e2b57a'),(src.tris,'#6fdddd')]:
            for a,b in cut(mesh,z+2e-5):
                if max(a[0],b[0]) < -.002:
                    continue
                pts = np.array([a,b])*[18,-18]+origin
                draw.line(list(map(tuple,pts)),fill=style,width=2)
    im.save(D/'sections.png')


if __name__ == '__main__':
    p,w,c=load(D/'input.na')
    report(p,w,c)
    draw_sections(w)
