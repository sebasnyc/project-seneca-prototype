import unittest,random
from seneca_desktop.geometry import Rect
from seneca_desktop.teleport import destination
from seneca_desktop.perching import screen_index

class TeleportTests(unittest.TestCase):
    def test_destinations_use_all_screens_and_stay_in_available_space(self):
        rng=random.Random(4);works=[Rect(-1600,0,1600,900),Rect(0,0,1920,1040)]
        visited=set();current=(1600,700)
        for _ in range(500):
            p=destination(works,(250,320),current,rng.random)
            matching=[i for i,r in enumerate(works) if r.x<=p[0]<=r.x+r.width-250 and r.y<=p[1]<=r.y+r.height-320]
            self.assertEqual(len(matching),1);visited.update(matching);current=p
        self.assertEqual(visited,{0,1})
        self.assertIsNone(destination([Rect(0,0,100,100)],(250,320),(0,0),rng.random))

    def test_display_name_variants_do_not_cause_window_unavailable(self):
        screens=[('DISPLAY1',1920,1080,1),('DISPLAY2',1600,900,1)]
        self.assertEqual(screen_index(r'\\.\DISPLAY1',screens,Rect(0,0,1920,1080)),0)
        self.assertEqual(screen_index(r'\\?\DISPLAY2',screens,Rect(-1600,0,1600,900)),1)
        self.assertEqual(screen_index('unusual-driver-name',[('screen',1920,1080,1)],Rect(0,0,1920,1080)),0)
        self.assertIsNone(screen_index('unknown',screens,Rect(0,0,1920,1080)))
