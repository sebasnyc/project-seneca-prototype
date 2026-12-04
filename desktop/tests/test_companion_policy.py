"""Native controller regression paths with explicitly synthetic window metadata."""
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import patch
from PySide6.QtCore import QRect
from seneca_desktop.window import CompanionWindow
from seneca_desktop.perching import WindowSurface
from seneca_desktop.geometry import Rect

class CompanionPolicyTests(TestCase):
    def fixture(self):
        self.surface=WindowSurface(123,456,Rect(100,500,1000,400),Rect(0,0,1920,1080),r'\\.\DISPLAY1')
        self.current=self.surface;self.moves=[];self.notices=[]
        self.screen=NS(name=lambda:'DISPLAY1',geometry=lambda:QRect(0,0,1920,1080),devicePixelRatio=lambda:1)
        obj=NS(perch=self.surface,perch_lost_at=None,ready=True,isVisible=lambda:True,
               surface_reader=NS(read=lambda *_:self.current,last_error='The selected window is hidden or minimized.'),
               snapshot={'pose':{'sit':1},'support':{'x':125,'y':220,'width':250,'height':320}},
               web=NS(width=lambda:250,height=lambda:320,mapTo=lambda _,p:p),width=lambda:250,height=lambda:320,
               _work_area=lambda _:Rect(0,0,1920,1040),move=lambda *p:self.moves.append(p),
               _notice=lambda *p:self.notices.append(p))
        def home():obj.perch=None;self.moves.append('home')
        obj.reset_position=home
        return obj

    def track(self,obj,now):
        with patch('seneca_desktop.window.QGuiApplication',NS(screens=lambda:[self.screen])),patch('seneca_desktop.window.time.monotonic',return_value=now):
            CompanionWindow._track_perch(obj)

    def test_display_alias_tracks_instead_of_reporting_window_unavailable(self):
        obj=self.fixture();self.track(obj,100)
        self.assertIsNotNone(obj.perch);self.assertEqual(self.moves[-1][1]+220,500);self.assertEqual(self.notices,[])

    def test_transient_failure_recovers_but_persistent_loss_returns_home(self):
        obj=self.fixture();self.current=None;self.track(obj,100);self.track(obj,100.5)
        self.assertIsNotNone(obj.perch);self.assertEqual(self.moves,[])
        self.current=self.surface;self.track(obj,100.6);self.assertIsNone(obj.perch_lost_at)
        self.current=None;self.track(obj,101);self.track(obj,102.1)
        self.assertIsNone(obj.perch);self.assertEqual(self.moves[-1],'home');self.assertIn('minimized',self.notices[-1][0])

    def test_stale_standing_snapshot_waits_for_a_seated_contact(self):
        obj=self.fixture();obj.snapshot['pose']['sit']=0;self.track(obj,100)
        self.assertIsNotNone(obj.perch);self.assertEqual(self.moves,[])
        obj.snapshot['pose']['sit']=1;self.track(obj,100.1);self.assertTrue(self.moves)

    def test_selection_waits_for_external_window_instead_of_fixed_delay(self):
        obj=self.fixture();commands=[];stops=[];selections=[];self.current=None
        obj.perch=None;obj.perch_pending=True;obj._quitting=False;obj.perch_deadline=115
        obj.surface_reader.foreground=lambda:self.current;obj.perch_pick_timer=NS(stop=lambda:stops.append(True))
        obj.set_paused=lambda v:commands.append(('pause',v));obj.bridge=NS(send=lambda *a,**kw:commands.append((a,kw)))
        obj._track_perch=lambda:selections.append(True)
        with patch('seneca_desktop.window.time.monotonic',return_value=103):CompanionWindow._select_perch(obj)
        self.assertTrue(obj.perch_pending);self.assertEqual(stops,[])
        self.current=self.surface
        with patch('seneca_desktop.window.time.monotonic',return_value=107):CompanionWindow._select_perch(obj)
        self.assertFalse(obj.perch_pending);self.assertEqual(obj.perch,self.surface);self.assertEqual(selections,[True]);self.assertIn(('pause',False),commands)

    def test_automatic_roaming_yields_to_study_pause_and_perch(self):
        base=dict(quiet=False,next_teleport=0,roaming=True,ready=True,user_paused=False,focused=False,student_activity='idle',perch=None,perch_pending=False,
                  controls=NS(isVisible=lambda:False),study=None,quick=None,workspace_view=None,security=None,menu=NS(isVisible=lambda:False),isVisible=lambda:True)
        visible=NS(isVisible=lambda:True,isMinimized=lambda:False)
        for field,value in [('quiet',True),('roaming',False),('ready',False),('user_paused',True),('focused',True),('student_activity','thinking'),('student_activity','listening'),('student_activity','speaking'),('perch',object()),('perch_pending',True),('controls',visible),('study',visible),('quick',visible),('workspace_view',visible),('security',visible),('isVisible',lambda:False)]:
            calls=[];obj=NS(**(base|{field:value}),teleport_random=lambda:calls.append(True))
            CompanionWindow._roam(obj);self.assertEqual(calls,[],field)
        calls=[];obj=NS(**base,teleport_random=lambda:calls.append(True));CompanionWindow._roam(obj);self.assertEqual(calls,[True])
        calls.clear()
        obj.study=NS(isVisible=lambda:True,isMinimized=lambda:True)
        obj.next_teleport=0
        CompanionWindow._roam(obj)
        self.assertEqual(calls,[True])
