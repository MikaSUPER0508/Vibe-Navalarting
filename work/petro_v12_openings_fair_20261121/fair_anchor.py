from common import *
from scipy.interpolate import PchipInterpolator,RegularGridInterpolator
from scipy.ndimage import gaussian_filter


def control_grid(part):
    shape=json.loads(part.findtext('advancedHullDesign/payload'))['shape']
    scale=np.array([shape['axisScale'][k] for k in 'xyz'])
    assert np.max(abs(vec(part,'rotation')))<1e-7 and np.max(abs(vec(part,'scale')-1))<1e-6
    center=vec(part,'position')
    pos=np.array([[[q['modelPosition'][k] for k in 'xyz'] for q in ring['points']]
                  for ring in shape['rings']])*scale+center
    half=pos.shape[1]//2
    assert np.max(abs(pos[:,:half]*[-1,1,1]-pos[:,half:][:,::-1]))<1e-5
    return scale,center,pos


def smoothstep(a,b,x):
    t=np.clip((x-a)/(b-a),0.,1.)
    return t*t*t*(10+t*(-15+6*t))


def filter_profile(right,sigma_z,sigma_y):
    z=right[:,0,2]
    ytop=right[:,0,1];ybase=right[:,-1,1]
    t=(ytop[:,None]-right[:,:,1])/(ytop-ybase)[:,None]
    assert np.max(np.ptp(t,axis=0))<2e-6
    t=np.mean(t,axis=0)
    zs=np.linspace(z[0],z[-1],361)
    ts=np.linspace(0.,1.,151)
    density=PchipInterpolator(t,right[:,:,0],axis=1)(ts)
    x=PchipInterpolator(z,density,axis=0)(zs)
    field=gaussian_filter(x,[sigma_z/(zs[1]-zs[0]),sigma_y/(ts[1]-ts[0])/np.mean(ytop-ybase)],
                          mode='nearest',truncate=3.6)
    out=RegularGridInterpolator((zs,ts),field)(np.stack(np.meshgrid(z,t,indexing='ij'),axis=-1))
    return out


def blend_amount(z,y,levels):
    # Longitudinal windows cover the two observed shoulders and taper into
    # both end sections. The deck lip and buried bottom seam stay pinned.
    near_a=smoothstep(105.91,106.28,z)*(1-smoothstep(106.84,107.0,z))
    near_b=smoothstep(103.06,103.57,z)*(1-smoothstep(104.60,105.18,z))
    fade_top=smoothstep(.048,.205,levels)
    fade_low=1-smoothstep(.91,1.,levels)
    return np.maximum(near_a,near_b)*fade_top*fade_low


def fairen(part,settings):
    scale,center,control=control_grid(part)
    width=control.shape[1]//2
    right=control[:,:width]
    fig=filter_profile(right,settings['z'],settings['y'])
    yyyy=right[:,:,1];zzzz=right[:,:,2];original=right[:,:,0]
    levels=(yyyy[:,0,None]-yyyy)/(yyyy[:,0,None]-yyyy[:,-1,None])
    weight=blend_amount(zzzz,yyyy,levels)
    change=fig-original
    # Soft upper/lower movement limits preserve the shell envelope and avoid
    # a derivative kink from hard clamping. Keep the correction to the skin.
    up,down=settings['outward'], settings['inward']
    changes=np.where(change>=0,up*np.tanh(change/up),down*np.tanh(change/down))*weight
    target=original+changes
    result=copy.deepcopy(part)
    payload=json.loads(result.findtext('advancedHullDesign/payload'))
    for line,r in zip(target,payload['shape']['rings']):
        values=np.r_[line,-line[::-1]]
        for x,q in zip(values,r['points']):
            q['modelPosition']['x']=round(float((x-center[0])/scale[0]),9)
    result.find('./advancedHullDesign/payload').text=json.dumps(payload,separators=(',',':'))
    return result,dict(control_delta_min=float(changes.min()),control_delta_max=float(changes.max()),
                       number_of_changed_section_points=int(np.sum(abs(changes)>1e-6)),settings=settings)


CANDIDATES={
    'balanced':dict(z=.244,y=.132,inward=.112,outward=.045),
    'full':dict(z=.32,y=.165,inward=.155,outward=.076),
    'inset':dict(z=.292,y=.15,inward=.160,outward=.024),
}


def main():
    root,by=load(SOURCE)
    aid=PRIOR_BUILD['anchor']['new_1669']
    saved=by[aid]
    ship=root.find('ship');i=list(ship).index(saved);ship.remove(saved)
    for label,settings in CANDIDATES.items():
        part,report=fairen(saved,settings)
        ship.insert(i,part)
        filename=D/('anchor_'+label+'.na')
        ET.ElementTree(root).write(filename,encoding='utf-8',xml_declaration=True)
        report['sha256']=sha(filename)
        write_json(D/('anchor_'+label+'.json'),report)
        print(label, report)
        ship.remove(part)

if __name__=='__main__':
    main()
