import unittest
import uuid
import time
from PySide6.QtTest import QTest
from PySide6.QtCore import QCoreApplication
from seneca_desktop.single_instance import SingleInstance

def wait_for(predicate, timeout=2):
    deadline=time.monotonic()+timeout
    while not predicate() and time.monotonic()<deadline:QTest.qWait(10)
    return predicate()

class SingleInstanceTests(unittest.TestCase):
    def test_relaunch_restores_existing_instance_without_starting_another(self):
        app=QCoreApplication.instance() or QCoreApplication([])
        name='SenecaTest-'+uuid.uuid4().hex
        first=SingleInstance(name=name)
        self.assertTrue(first.acquire())
        restored=[];first.restore.connect(lambda:restored.append(True))
        second=SingleInstance(name=name)
        self.assertFalse(second.acquire())
        self.assertTrue(wait_for(lambda:restored==[True]))
        self.assertEqual(restored,[True])
        first.server.close()
        third=SingleInstance(name=name)
        self.assertTrue(third.acquire())
        third.server.close()

if __name__=='__main__':unittest.main()

class RecoveryInstanceTests(unittest.TestCase):
    def test_recovery_command_is_separate_from_show(self):
        app=QCoreApplication.instance() or QCoreApplication([]);name='SenecaRecover-'+uuid.uuid4().hex
        first=SingleInstance(name=name);self.assertTrue(first.acquire());events=[]
        first.restore.connect(lambda:events.append('show'));first.recover.connect(lambda:events.append('recover'))
        second=SingleInstance(name=name,recovery=True);self.assertFalse(second.acquire())
        self.assertTrue(wait_for(lambda:events==['recover']))
        self.assertEqual(events,['recover']);first.server.close()

    def test_fragmented_frame_and_unknown_commands_fail_closed(self):
        from PySide6.QtNetwork import QLocalSocket
        app=QCoreApplication.instance() or QCoreApplication([]);name='SenecaFrames-'+uuid.uuid4().hex
        first=SingleInstance(name=name);self.assertTrue(first.acquire());events=[];first.restore.connect(lambda:events.append('show'));first.recover.connect(lambda:events.append('recover'))
        socket=QLocalSocket();socket.connectToServer(name);self.assertTrue(socket.waitForConnected(250))
        socket.write(b're');socket.waitForBytesWritten(250)
        QTest.qWait(50)
        self.assertEqual(events,[])
        socket.write(b'cover\n');socket.waitForBytesWritten(250)
        self.assertTrue(wait_for(lambda:events==['recover']))
        self.assertEqual(events,['recover'])
        bad=QLocalSocket();bad.connectToServer(name);self.assertTrue(bad.waitForConnected(250));bad.write(b'exec anything\n');bad.waitForBytesWritten(250)
        self.assertTrue(wait_for(lambda:bad.state()==QLocalSocket.LocalSocketState.UnconnectedState))
        self.assertEqual(events,['recover']);first.server.close()
