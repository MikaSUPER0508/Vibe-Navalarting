from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'955A_v5'))
from render_blender import render


VIEWS=[
    ('ForwardFrames',(1,.59,.12),([3.4,3.10,49.4],[6.8,6.85,68.2])),
    ('RecessFrame',(1,.53,.45),([3.7,4.67,58.45],[5.25,6.20,60.61])),
    ('AftFrames',(-1,.59,-.13),([-6.40,3.10,-54.6],[-3.1,5.95,-48.1])),
    ('Walkway',(1,.49,.08),([5.76,3.13,24.0],[6.82,4.83,32.5])),
    ('Bow',(0,.45,.95),([-4.25,1.05,80.03],[4.25,6.10,85.01])),
]


if __name__=='__main__':
    args=[Path(x) for x in sys.argv[sys.argv.index('--')+1:]]
    render(*args,views=VIEWS,scene_name='955A_V6_Review.blend',native_label='V6')
