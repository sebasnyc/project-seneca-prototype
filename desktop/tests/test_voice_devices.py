"""Capture-stop behavior with an in-memory fake device; never opens hardware."""
import unittest
from types import SimpleNamespace as NS
from PySide6.QtCore import QCoreApplication
from PySide6.QtTextToSpeech import QTextToSpeech
from seneca_desktop.voice_devices import Microphone,SystemSpeech
from seneca_desktop.voice_core import RecordingBuffer

class VoiceDeviceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QCoreApplication.instance() or QCoreApplication([])
    def test_release_preserves_queued_tail_but_discard_does_not_emit_audio(self):
        for discard in (False,True):
            mic=Microphone();clips=[];stops=[];mic.finished.connect(clips.append)
            buffer=RecordingBuffer(16000,1);buffer.append(b'\0\0'*8000)
            mic.buffer=buffer;mic.recording=True;mic.io=NS(readAll=lambda:b'\0\0'*1600)
            mic.audio=NS(stop=lambda:stops.append(True),deleteLater=lambda:None)
            mic.stop(discard)
            self.assertEqual(stops,[True]);self.assertFalse(mic.recording);self.assertIsNone(mic.io);self.assertIsNone(mic.audio);self.assertEqual(buffer.data,b'')
            if discard:self.assertEqual(clips,[])
            else:self.assertAlmostEqual(clips[0].seconds,.6)
    def test_system_speech_stop_uses_immediate_boundary(self):
        speech=SystemSpeech();stops=[];states=[];speech.active.connect(states.append)
        speech.engine=NS(stop=lambda boundary:stops.append(boundary));speech.reading=True;speech.stop()
        self.assertEqual(stops,[QTextToSpeech.BoundaryHint.Immediate]);self.assertEqual(states,[False]);self.assertFalse(speech.reading)
