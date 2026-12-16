"""Run in any directory: python /path/to/skill/scripts/test_geometry.py."""
import unittest
import xml.etree.ElementTree as ET
import numpy as np
from native_geometry import mesh,volume,convex_error,ray_hits,make_round_hull,make_vertex_hull,fmt,native701_sides


class GeometryTests(unittest.TestCase):
    def test_zero_decimal_format_preserves_integer_zeroes(self):
        self.assertEqual(fmt(100,0),'100')
        self.assertEqual(fmt(-120,0),'-120')
        self.assertEqual(fmt(10,5),'10')

    def test_circular_frustum_volume_and_endpoints(self):
        p = make_round_hull(9,[2,3,4],1,[2.6,4.2,12],.5)
        v,f = mesh(p)
        centers = [v[:24].mean(0),v[24:].mean(0)]
        for expected in ([2,3,4],[2.6,4.2,12]):
            self.assertLess(min(np.linalg.norm(c-expected) for c in centers),2e-5)
        polygon_area = 24/2*np.sin(2*np.pi/24)
        expected = polygon_area*np.linalg.norm([.6,1.2,8])*(1+.5+.25)/3
        self.assertAlmostEqual(volume(v,f),expected,delta=1e-4)
        self.assertLess(convex_error(v,f),1e-9)
        self.assertEqual(p.find('data').get('heightScale'),'0.5')

    def test_expanding_frustum_and_mirror(self):
        a,b = [3,-7,-125],[2.8,-6.8,-105]
        one = make_round_hull(10,a,.3,b,.6)
        two = make_round_hull(11,np.array(a)*[-1,1,1],.3,np.array(b)*[-1,1,1],.6)
        v,_ = mesh(one);w,_ = mesh(two)
        distance = np.linalg.norm(v[:,None,:]*[-1,1,1]-w[None,:,:],axis=2)
        self.assertLess(distance.min(1).max(),3e-5)
        self.assertLessEqual(float(one.find('data').get('heightScale')),1)

    def test_cube_actual_F_and_rays(self):
        vertices = [[1,1,1],[-1,1,1],[1,-1,1],[-1,-1,1],
                    [1,1,-1],[-1,1,-1],[1,-1,-1],[-1,-1,-1]]
        p = make_vertex_hull(12,vertices)
        v,f = mesh(p)
        self.assertAlmostEqual(volume(v,f),8)
        self.assertAlmostEqual(ray_hits([3,0,0],[-2,0,0],v[f])[0],2)
        with self.assertRaises(ValueError):
            make_vertex_hull(13,np.array(vertices)*[-1,1,1])
        split,faces,normals=native701_sides(v)
        self.assertEqual(split.shape,(24,3))
        self.assertAlmostEqual(volume(split,faces),8)
        self.assertEqual(len(np.unique(normals.round(8),axis=0)),6)
        for start in range(0,24,4):
            self.assertTrue(np.allclose(normals[start:start+4],normals[start]))

    def test_701_requires_ab_and_i_ii_in_plus_y_by_default(self):
        upside_down = [[1,-1,-1],[-1,-1,-1],[1,1,-1],[-1,1,-1],
                       [1,-1,1],[-1,-1,1],[1,1,1],[-1,1,1]]
        with self.assertRaises(ValueError):
            make_vertex_hull(14, upside_down)
        p = make_vertex_hull(15, upside_down, require_y_up=False)
        v, f = mesh(p)
        self.assertAlmostEqual(volume(v, f), 8)

    def test_height_clipping_is_real_geometry(self):
        p = make_round_hull(1,[0,0,0],1,[0,0,3],1)
        p.find('data').set('heightOffset','0.5')
        v,_ = mesh(p)
        self.assertEqual(v[:24,1].max(),1)
        self.assertAlmostEqual(v[:24,1].min(),0)

    def test_unknown_type_not_fabricated(self):
        self.assertIsNone(mesh(ET.Element('part',id='35795',modname='example.namod')))


if __name__=='__main__':
    unittest.main()
