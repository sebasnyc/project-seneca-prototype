import unittest
from seneca_desktop.geometry import Rect
from seneca_desktop.perching import WindowSurface, logical_bounds, perch_position

class PerchingTests(unittest.TestCase):
    def test_physical_to_logical_negative_origin_and_mixed_scale(self):
        surface=WindowSurface(1,2,Rect(-2700,600,1200,900),Rect(-3000,0,3000,1800),'display')
        self.assertEqual(logical_bounds(surface,Rect(-2000,0,2000,1200)),Rect(-1800,400,800,600))

    def test_support_stays_on_edge_during_move_resize_and_seated_blend(self):
        work=Rect(-1600,0,1600,1000)
        for bounds in [Rect(-1500,450,1000,500),Rect(-1200,550,800,350),Rect(-1400,600,500,300)]:
            for support in [(160,280),(161,240),(158,210)]:
                pos=perch_position(bounds,work,(320,410),support)
                self.assertIsNotNone(pos)
                x,y=pos
                self.assertEqual(y+support[1],bounds.y)
                self.assertTrue(bounds.x<=x+support[0]<=bounds.x+bounds.width)
                self.assertTrue(work.x<=x and x+320<=work.x+work.width)
                self.assertTrue(work.y<=y and y+410<=work.y+work.height)

    def test_unsafe_or_insufficient_geometry_is_refused(self):
        work=Rect(0,0,1920,1040)
        for bounds in [Rect(100,20,900,900),Rect(100,1000,900,200),Rect(2000,500,900,300),Rect(100,500,0,100)]:
            self.assertIsNone(perch_position(bounds,work,(320,410),(160,250)))
        for support in [(float('nan'),250),(160,float('inf')),(-1,100),(100,900)]:
            self.assertIsNone(perch_position(Rect(100,500,900,500),work,(320,410),support))
