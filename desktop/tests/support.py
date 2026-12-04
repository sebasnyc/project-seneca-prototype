"""Explicit test fixture only: responses are protocol probes, never AI answers."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json,threading,time

class Fixture:
    def __init__(self):
        self.requests=[]
        owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                payload=json.loads(self.rfile.read(int(self.headers.get('Content-Length','0'))))
                owner.requests.append({'path':self.path,'payload':payload,'auth':self.headers.get('Authorization')})
                mode=payload['model']
                if mode=='fixture-slow':time.sleep(.6)
                if mode=='fixture-redirect':
                    self.send_response(307);self.send_header('Location','https://example.invalid/not-followed');self.send_header('Content-Length','0');self.end_headers();return
                if mode=='fixture-failure':
                    self.send_response(500);body=b'{"error":"TEST FIXTURE server failure"}'
                else:
                    self.send_response(200)
                    body=(b'{"unexpected":true}' if mode=='fixture-malformed' else json.dumps({'choices':[{'message':{'role':'assistant','content':'PROTOCOL FIXTURE ONLY — not an AI answer. Request/response wiring works.'}}]}).encode())
                self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers()
                try:self.wfile.write(body)
                except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.base_url=f'http://127.0.0.1:{self.server.server_port}/v1'
    def start(self):self.thread.start();return self
    def stop(self):self.server.shutdown();self.server.server_close();self.thread.join(timeout=2)

class VoiceFixture:
    """Labeled synthetic-WAV protocol fixture, never a speech recognizer."""
    def __init__(self):
        from email.parser import BytesParser
        from email.policy import default
        self.requests=[];owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                body=self.rfile.read(int(self.headers.get('Content-Length','0')))
                message=BytesParser(policy=default).parsebytes(('Content-Type: '+self.headers['Content-Type']+'\r\nMIME-Version: 1.0\r\n\r\n').encode()+body)
                parts={p.get_param('name',header='content-disposition'):p.get_payload(decode=True) for p in message.iter_parts()}
                owner.requests.append({'path':self.path,'parts':parts,'body':body,'auth':self.headers.get('Authorization')})
                model=parts['model'].decode()
                if model=='voice-slow':time.sleep(.4)
                status=307 if model=='voice-redirect' else 500 if model=='voice-error' else 200
                answer=b'{"unexpected":true}' if model=='voice-malformed' else json.dumps({'text':('X'*9000 if model=='voice-large' else 'VOICE PROTOCOL FIXTURE ONLY — not recognized speech.')}).encode()
                self.send_response(status)
                if status==307:self.send_header('Location','https://example.invalid/refused')
                self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(answer)));self.end_headers()
                try:self.wfile.write(answer)
                except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.base_url=f'http://127.0.0.1:{self.server.server_port}/v1'
    def start(self):self.thread.start();return self
    def stop(self):self.server.shutdown();self.server.server_close();self.thread.join(timeout=2)
