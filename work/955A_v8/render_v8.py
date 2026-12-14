from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'955A_v7'))
from render_v7 import render


if __name__=='__main__':
    views=[('Fairing',(1,.53,.38),([3.6,4.55,57.6],[5.51,6.85,61.6])),
           ('Cover',(.77,1,.29),([3.4,7.30,-1.8],[5.05,8.30,8.9]))]
    render(HERE,views,counts=(21,24))
