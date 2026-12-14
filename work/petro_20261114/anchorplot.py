from hull_study import *
fig,ax=plt.subplots(2,4,figsize=(14,7))
for a,z in zip(ax.flat,[103.1,103.5,104,104.5,105,105.5,106,106.65]):
 b,t,w,s=section(z)
 for line in s:a.plot(line[:,0],line[:,1],color='navy')
 a.set_xlim(0,4);a.set_ylim(4.5,7.3);a.set_aspect('equal');a.set_title(str(z));a.grid()
fig.tight_layout();fig.savefig(D/'anchor_sections.png',dpi=140)
