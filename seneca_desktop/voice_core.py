"""Voice payload policy. No device, network, disk or GUI side effects."""
from dataclasses import dataclass,field
from io import BytesIO
import wave
from .tutor_core import ProviderConfig

MAX_SECONDS=20
MAX_TRANSCRIPT=8000

@dataclass(frozen=True)
class TranscriptionConfig:
    kind:str
    base_url:str
    model:str
    api_key:str=field(default='',repr=False)

    def validated(self):
        p=ProviderConfig(self.kind,self.base_url,self.model,self.api_key).validated()
        if p.base_url.endswith('/audio/transcriptions'):
            raise ValueError('Enter the base URL, not the audio/transcriptions route.')
        return TranscriptionConfig(p.kind,p.base_url,p.model,p.api_key)

    @property
    def endpoint(self):return self.base_url+'/audio/transcriptions'

@dataclass(frozen=True)
class Clip:
    pcm:bytes=field(repr=False)
    rate:int
    channels:int

    @property
    def seconds(self):return len(self.pcm)/(self.rate*self.channels*2)

    def wav(self):
        if self.rate not in (16000,44100,48000) or self.channels not in (1,2):
            raise ValueError('Unsupported microphone format; use 16-bit mono or stereo PCM.')
        if len(self.pcm)%(self.channels*2) or not .25<=self.seconds<=MAX_SECONDS:
            raise ValueError('Hold to talk for at least a quarter second, up to 20 seconds.')
        output=BytesIO()
        with wave.open(output,'wb') as w:
            w.setnchannels(self.channels);w.setsampwidth(2);w.setframerate(self.rate);w.writeframes(self.pcm)
        return output.getvalue()

class RecordingBuffer:
    def __init__(self,rate,channels):
        if rate not in (16000,44100,48000) or channels not in (1,2):raise ValueError('Unsupported recording format.')
        self.rate=rate;self.channels=channels;self.limit=rate*channels*2*MAX_SECONDS;self.data=bytearray()
    def append(self,chunk):
        self.data.extend(chunk[:max(0,self.limit-len(self.data))])
        return len(self.data)>=self.limit
    def finish(self):
        aligned=len(self.data)//(self.channels*2)*(self.channels*2)
        clip=Clip(bytes(self.data[:aligned]),self.rate,self.channels);self.clear();clip.wav();return clip
    def clear(self):self.data.clear()
