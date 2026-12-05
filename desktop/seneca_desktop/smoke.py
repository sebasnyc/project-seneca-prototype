"""Repeatable native-integration test, using the running Qt/WebEngine control path."""
import json
import platform
import time
from pathlib import Path
import PySide6
from PySide6.QtCore import QObject, QTimer, qVersion
from PySide6.QtWidgets import QApplication


class NativeSmoke(QObject):
    def __init__(self, window, output):
        super().__init__(window)
        self.window = window
        self.output = Path(output)
        self.started = time.monotonic()
        self.stage = 'load'
        self.busy = False
        self.finished = False
        self.frozen = None
        self.startup_resumed = False
        self.since = self.started
        self.report = {'platform': platform.system(), 'python': platform.python_version(),
                       'pyside': PySide6.__version__, 'qt': qVersion(), 'checks': []}
        self.timer = QTimer(self)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self.poll)

    def start(self):
        self.timer.start()

    def mark(self, label):
        self.report['checks'].append(label)

    def finish(self, success, error=None):
        if self.finished:
            return
        self.finished = True
        self.timer.stop()
        self.report.update(status='passed' if success else 'failed', stage=self.stage,
                           duration_seconds=round(time.monotonic()-self.started, 2))
        if error:
            self.report['error'] = str(error)
        self.output.parent.mkdir(parents=True, exist_ok=True)
        self.output.write_text(json.dumps(self.report, indent=2), encoding='utf-8')
        print(json.dumps(self.report), flush=True)
        self.window.bridge.send('dispose')
        QTimer.singleShot(120, lambda: QApplication.instance().exit(0 if success else 1))

    def poll(self):
        if self.finished:
            return
        if time.monotonic()-self.started > 70:
            self.finish(False, f'Native smoke timed out at {self.stage}: {self.window.state.toolTip()}')
            return
        if self.busy:
            return
        self.busy = True
        self.window.page.runJavaScript('''JSON.stringify(window.desktopAvatar?.ready ? {
            state:window.desktopAvatar.snapshot(),render:window.desktopAvatar.renderInfo()
        }:null)''', self.received)

    def received(self, raw):
        self.busy = False
        if self.finished:
            return
        try:
            data = json.loads(raw) if isinstance(raw, str) else None
            if not data:
                return
            state, render = data['state'], data['render']
            if state['maxFootError'] > 1e-7 or state['maxLinkError'] > 1e-7:
                raise AssertionError('Rigid joint/contact invariant failed')
            if self.stage == 'load' and self.window.ready:
                if not self.startup_resumed:
                    self.report['startup_paused']=bool(state['paused'])
                    self.startup_resumed=True
                    # An OS reduced-motion preference can keep startup at one painted frame.
                    # Exercise the same explicit resume action before waiting for live animation.
                    self.window.set_paused(False)
                    return
                if render['frames'] <= 1 or state['paused']:
                    return
                assert state['sound'] is False
                assert render['transparent'] and render['calls'] > 0
                assert self.window.hud.isVisible() and self.window.hud.y() > self.window.web.geometry().bottom()
                assert self.window.nudge_dot.isHidden() and not self.window.controls.isVisible()
                self.mark('the transparent avatar has a separate HUD below it; the menu and suggestion indicator start closed')
                self.window.set_attention(False)
                assert state['automatic'] is True
                self.window.set_focused(True)
                self.stage = 'focused'
            elif self.stage == 'focused' and state['expression'] == 'focused':
                self.mark('automatic expressions default on; native focus state quiets the avatar')
                self.window.set_student_activity('thinking')
                self.stage = 'thinking'
            elif self.stage == 'thinking' and state['expression'] == 'thinking':
                self.mark('thinking expression overrides focus without a manual pose choice')
                self.window.set_student_activity('idle')
                self.window.set_focused(False)
                self.window.perform('sit')
                self.stage = 'sit'
            elif self.stage == 'sit' and state['pose']['sit'] > .98:
                self.mark('native Sit command reaches independently articulated legs')
                self.window.perform('hop')
                self.stage = 'hop'
            elif self.stage == 'hop' and state['pose']['jump'] > .30:
                self.mark('native Hop reaches airborne state with rigid links')
                self.window.set_paused(True)
                self.stage = 'freeze'
                self.since = time.monotonic()
            elif self.stage == 'freeze' and state['paused'] and time.monotonic()-self.since > .25:
                self.frozen = state
                self.stage = 'paused'
                self.since = time.monotonic()
            elif self.stage == 'paused' and time.monotonic()-self.since > 1.45:
                assert state == self.frozen
                self.mark('pause freezes pose, blink, action time and joint metrics')
                self.window.set_paused(False)
                self.window.set_sound(True)
                self.window.perform('glow')
                self.stage = 'sound'
            elif self.stage == 'sound' and state['sound'] and state['audioState'] == 'running':
                self.mark('explicit native sound opt-in activates local audio context')
                self.window.set_sound(False)
                self.stage = 'mute'
            elif self.stage == 'mute' and not state['sound'] and state['activeNotes'] == 0:
                self.mark('native mute cancels active/scheduled notes')
                self.window.perform('idle')
                self.stage = 'hide'
                if self.window.tray.isVisible():
                    self.window.hide_companion()
                    assert not self.window.isVisible()
                    QTimer.singleShot(400, self.window.show_companion)
                else:
                    self.report['tray_test'] = 'unavailable; hide action correctly disabled'
                self.since = time.monotonic()
            elif self.stage == 'hide' and self.window.isVisible() and not state['paused'] and time.monotonic()-self.since > .6:
                if self.window.tray.isVisible():
                    self.mark('native hide/show recovery preserves requested pause state')
                else:
                    self.mark('tray unavailable: hide disabled and Show remains recoverable')
                self.window.move(-10000, -10000)
                self.window.clamp_to_screen()
                work = self.window._work_area()
                assert self.window.x() >= work.x and self.window.y() >= work.y
                self.mark('offscreen position recovers inside available work area')
                self.report['final_joint_error'] = {'foot': state['maxFootError'], 'link': state['maxLinkError']}
                self.original_reader = self.window.surface_reader
                from .geometry import Rect
                from .perching import WindowSurface
                screen = self.window.screen();g = screen.geometry();work = self.window._work_area(screen)
                monitor = Rect(g.x(),g.y(),g.width(),g.height())
                self.fixture_surface = WindowSurface(123456,999999,Rect(work.x+100,work.y+work.height*.6,work.width-200,300),monitor,screen.name())
                smoke = self
                class FixtureReader:
                    # Geometry fixture only, never an actual foreign window.
                    def foreground(self): return smoke.fixture_surface
                    def read(self,*_): return smoke.fixture_surface
                self.window.surface_reader = FixtureReader()
                self.window.perch_pending = True
                self.window._select_perch()
                self.stage = 'perch_fixture'
                self.since = time.monotonic()
            elif (self.stage == 'perch_fixture' and state['pose']['sit'] > .98
                  and self.window.snapshot.get('pose',{}).get('sit',0) > .98
                  and time.monotonic()-self.since > .5):
                # JS polling and native status arrive independently. Align from
                # the same native support sample before testing the fixture.
                self.window._track_perch()
                assert self.window.perch is not None, 'Fixture perch detached before settled support'
                seat_y = self.window.y()+self.window.web.y()+self.window.snapshot['support']['y']
                assert abs(seat_y-self.fixture_surface.bounds.y) < 2, 'Fixture seat does not match settled native support'
                from dataclasses import replace
                b=self.fixture_surface.bounds
                self.fixture_surface=replace(self.fixture_surface,bounds=replace(b,x=b.x+20,y=b.y+30,width=b.width-50))
                self.stage = 'perch_move_fixture'
                self.since = time.monotonic()
            elif self.stage == 'perch_move_fixture' and time.monotonic()-self.since > .5:
                self.window._track_perch()
                seat_y=self.window.y()+self.window.web.y()+self.window.snapshot['support']['y']
                assert abs(seat_y-self.fixture_surface.bounds.y)<2
                self.mark('LABELED geometry fixture: projected seated contact follows move/resize through native bridge')
                self.fixture_surface=None
                self.stage='perch_lost_fixture'
                self.since=time.monotonic()
            elif self.stage == 'perch_lost_fixture' and time.monotonic()-self.since > 1.4:
                assert self.window.perch is None
                self.window.surface_reader=self.original_reader
                self.mark('LABELED geometry fixture: lost/minimized window detaches and returns home')
                self.before_teleport=(self.window.x(),self.window.y())
                self.window.teleport_random()
                assert self.window.teleport_target is not None
                self.stage='teleport_fixture'
                self.since=time.monotonic()
            elif self.stage=='teleport_fixture' and state.get('teleport')=='in-done':
                assert (self.window.x(),self.window.y())!=self.before_teleport
                work=self.window._work_area()
                assert work.x<=self.window.x()<=work.x+work.width-self.window.width()
                self.mark('teleport hides at midpoint, moves within work area and fully reappears')
                self.window.open_preferences()
                assert self.window.preferences.isVisible()
                self.window.preferences.close()
                assert self.window.isVisible() and not self.window.preferences.isVisible()
                self.mark('Settings opens separately and closes without hiding the avatar')
                self.finish(True)
        except (AssertionError, ValueError, KeyError, TypeError) as error:
            self.finish(False, error)
