import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from native_geometry import make_round_hull,mesh
from inspect_custom_part import inspect_custom


class CustomPartTests(unittest.TestCase):
    def test_actual_bounds_and_mismatched_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'example.napart';root=ET.Element('root');cp=ET.SubElement(root,'customPart',Parts='1')
            part=make_round_hull(1,[1,2,3],.3,[2,3,7],.6);cp.append(part);v,_=mesh(part);lo,hi=v.min(0),v.max(0)
            for j,a in enumerate('XYZ'):cp.set('Size'+a,str(hi[j]-lo[j]));cp.set('Center'+a,str((hi[j]+lo[j])/2))
            ET.ElementTree(root).write(p,encoding='utf-8');r=inspect_custom(p,max_parts=1)
            self.assertTrue(r['passed'],r);self.assertTrue(r['bounds_verified'])
            cp.set('SizeX','100');ET.ElementTree(root).write(p,encoding='utf-8')
            self.assertFalse(inspect_custom(p)['passed'])

    def test_unknown_geometry_does_not_fabricate_bounds(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'unknown.napart';root=ET.Element('root');cp=ET.SubElement(root,'customPart',Parts='1',SizeX='1',SizeY='1',SizeZ='1',CenterX='0',CenterY='0',CenterZ='0')
            ET.SubElement(cp,'part',id='35795',instanceId='1',modname='sample.namod')
            ET.ElementTree(root).write(p,encoding='utf-8');r=inspect_custom(p)
            self.assertTrue(r['passed']);self.assertFalse(r['bounds_verified']);self.assertEqual(len(r['unsupported_parts']),1)


if __name__=='__main__':
    unittest.main()
