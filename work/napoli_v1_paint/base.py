import numpy as np,zipfile,io,collections,xml.etree.ElementTree as E
from pathlib import Path
from PIL import Image
z=zipfile.ZipFile(Path.home()/'Downloads/那不勒斯.zip')
ship=E.parse('source.na').find('ship')
P=ship.findall('part')
C=collections.Counter
def col(p):return p.find('color').get('hex')
