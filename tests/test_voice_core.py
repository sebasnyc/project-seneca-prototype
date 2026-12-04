import unittest,wave
from io import BytesIO
from seneca_desktop.voice_core import Clip,RecordingBuffer,TranscriptionConfig

class VoiceCoreTests(unittest.TestCase):
    def test_wav_is_bounded_pcm_with_matching_duration(self):
        clip=Clip(b'\0\0'*16000,16000,1)
        with wave.open(BytesIO(clip.wav())) as w:
            self.assertEqual((w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes()),(16000,1,2,16000))
        self.assertEqual(clip.seconds,1)
        for c in [Clip(b'\0'*100,16000,1),Clip(b'\0'*640001,16000,1),Clip(b'\0'*640002,16000,1),Clip(b'\0'*40000,22050,1)]:
            with self.assertRaises(ValueError):c.wav()

    def test_capture_buffer_caps_input_and_discards_working_copy(self):
        b=RecordingBuffer(16000,1);self.assertTrue(b.append(b'\0'*(b.limit+10000)));self.assertEqual(len(b.data),b.limit)
        clip=b.finish();self.assertEqual(clip.seconds,20);self.assertEqual(b.data,b'')
        b.append(b'\0'*1000);b.clear();self.assertEqual(b.data,b'')

    def test_transcription_has_separate_route_and_secret_free_repr(self):
        c=TranscriptionConfig('local','http://localhost:8000/v1/','speech-model','SECRET-TEST-ONLY').validated()
        self.assertEqual(c.endpoint,'http://127.0.0.1:8000/v1/audio/transcriptions');self.assertNotIn('SECRET',repr(c))
        for args in [('cloud','http://example.com/v1','model'),('local','http://192.168.1.1/v1','model'),('local','http://127.0.0.1/v1/audio/transcriptions','model'),('local','http://127.0.0.1/v1','')]:
            with self.assertRaises(ValueError):TranscriptionConfig(*args).validated()
