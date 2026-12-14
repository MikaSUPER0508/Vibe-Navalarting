from pathlib import Path
import sys

D=Path(__file__).resolve().parent
V37=D.parent/'alaska_v37'
sys.path.insert(0,str(V37))
from build_v37 import Finish, STOCK as STOCK37, UPPER, basis, native, np, points, world, xml_xyz, groups, ids, load
from survey_v37 import ROOT, Image, ImageDraw, render_view, bytes_color, meshes, signature

INPUT=D/'input.na'
MODEL=D/'Alaska_Hull_V3.8.na'
STOCK=D/'stock.npz'
SAVES=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
LIVE=SAVES/'Alaska_Hull_V3.7.na'


def extract_stock():
    import stock_v35
    stock_v35.V34=V37
    stock_v35.D=D
    stock_v35.EXTRA=(1087,1088,1089,1253,1254,1258,1265,1269,1423,1540,1541,1542,1543,1544,1545,1546,1547,1655)
    stock_v35.extract()


if __name__=='__main__':
    if not INPUT.exists():
        with INPUT.open('xb') as f:
            f.write(LIVE.read_bytes())
    extract_stock()
