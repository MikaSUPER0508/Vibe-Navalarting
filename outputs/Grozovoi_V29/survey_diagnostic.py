from build_v29 import *
_, parts, group = R.read(BASE)
floor = {MAIN: V.cat(parts, group['Deck']), UPPER: V.cat(parts, T.v26['aft']['floor'])}
for run in rail_source()[:5]:
    seat=seat_func(floor[run['support']],run['side'],run['offset_m'])
    lo,hi=run['span']
    raw=np.array([seat(z) for z in np.linspace(lo, hi, int(np.ceil((hi-lo)/.145))+1)])
    old=np.array(run['foot'])
    fit_x=np.interp(raw[:,2],old[:,2],old[:,0])
    fit_y=np.interp(raw[:,2],old[:,2],old[:,1])
    x=np.abs(np.diff(raw[:,0],2))
    y=np.abs(np.diff(raw[:,1],2))
    print(run['span'])
    print('x bumps', [(raw[i+1].round(4),round(x[i],4)) for i in np.argsort(x)[-7:]])
    print('y bumps', [(raw[i+1].round(4),round(y[i],4)) for i in np.argsort(y)[-7:]])
    print('original foot interpolated max axis difference',np.max(np.abs(fit_x-raw[:,0])),np.max(np.abs(fit_y-raw[:,1])))
    for z in raw[:,2][1:-1][(x>.025)|(y>.014)]:
        print('break', np.array([seat(k) for k in np.linspace(z-.34,z+.34,7)]).round(4))

