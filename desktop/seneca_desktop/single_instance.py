"""A same-user local socket accepts only 'show' or 'recover' for safe launcher recovery."""
from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket


class SingleInstance(QObject):
    restore = Signal()
    recover = Signal()
    auth_link = Signal(str)

    def __init__(self, parent=None, name='SenecaDesktopSession-v1', recovery=False, deep_link=''):
        super().__init__(parent)
        self.name = name
        self.recovery = recovery
        self.deep_link = deep_link
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self._incoming)

    def _notify_existing(self):
        socket = QLocalSocket(self)
        socket.connectToServer(self.name)
        connected = socket.waitForConnected(250)
        if connected:
            if self.deep_link and len(self.deep_link) <= 2048 and '\n' not in self.deep_link:
                socket.write(b'auth ' + self.deep_link.encode('ascii', errors='ignore') + b'\n')
            else:
                socket.write(b'recover\n' if self.recovery else b'show\n')
            socket.waitForBytesWritten(250)
            socket.disconnectFromServer()
        socket.deleteLater()
        return connected

    def acquire(self):
        if self._notify_existing():
            return False
        if self.server.listen(self.name):
            return True
        # Recheck before removing an abandoned socket, to avoid a launcher race.
        if self._notify_existing():
            return False
        QLocalServer.removeServer(self.name)
        if not self.server.listen(self.name):
            raise RuntimeError('Seneca could not create its local recovery socket.')
        return True

    def _incoming(self):
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            def read(s=socket,state={'data':bytearray(),'done':False}):
                if state['done']:return
                state['data'].extend(bytes(s.read(2055-len(state['data']))))
                if len(state['data'])>2054:
                    state['done']=True;s.disconnectFromServer();return
                if b'\n' not in state['data']:return
                state['done']=True;message=bytes(state['data'])
                if message==b'show\n':self.restore.emit()
                elif message==b'recover\n':self.recover.emit()
                elif message.startswith(b'auth seneca-study://') and message.count(b'\n') == 1:
                    self.auth_link.emit(message[5:-1].decode('ascii', errors='replace'))
                s.disconnectFromServer()
            socket.readyRead.connect(read)
            socket.disconnected.connect(socket.deleteLater)
            if socket.bytesAvailable():
                read()
