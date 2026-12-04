import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from seneca_desktop.app_commands import parse_command
from seneca_desktop.backup_core import decode, encode, merge
from seneca_desktop.brain_core import add_relationship, new_note
from seneca_desktop.group_core import Invite, Room, request
from seneca_desktop.learning_core import PassageIndex, course_path, learning_gaps, simulate, sources
from seneca_desktop.open_practice import extract, page_url
from seneca_desktop.workspace_core import Workspace, key


class LearningRoadmapTests(unittest.TestCase):
    def test_scope_and_prerequisites_and_reviewed_attempts(self):
        model = Workspace()
        course = model.add_subject('Biology')
        a = model.add_topic(course['id'],'Membranes')
        b = model.add_topic(course['id'],'Transport')
        first = new_note(model.data,'Lecture','Osmosis changes membrane equilibrium.',course['id'],a['id'])
        add_relationship(model.data,a['id'],b['id'],'prerequisite')
        passages = PassageIndex(sources(model.data))
        self.assertEqual(passages.search('How does osmosis work?')[0].document,first['id'])
        self.assertFalse(passages.search('Which rocket landed?'))
        course['learning_order'] = [b['id'],a['id']]
        d = model.add_deck('Test','quiz',[{'question':'Which one?', 'choices':['A','B'],'answer':1}],course['id'],b['id'],True)
        when = datetime(2026,11,18,12,tzinfo=timezone.utc)
        model.attempt(d['id'],0,0,when)
        model.attempt(d['id'],0,0,when+timedelta(minutes=2))
        self.assertEqual(learning_gaps(model.data)[0]['misses'],2)
        self.assertEqual([r['topic'] for r in course_path(model.data,course['id'],30,when)],[a['id'],b['id']])
        model.attempt(d['id'],0,1,when+timedelta(minutes=3))
        self.assertFalse(learning_gaps(model.data))

    def test_backup_keeps_memory_order_and_resumable_session_and_remaps_ids(self):
        model = Workspace()
        course = model.add_subject('Biology')
        topic = model.add_topic(course['id'],'Membranes')
        course['learning_order'] = [topic['id']]
        model.data['student_memory'] = [{'id':key(),'kind':'Goal','body':'Clear explanation','subject':course['id']}]
        model.data['guided_session'] = {'subject':course['id'],'topic':topic['id'],'minutes':15,'left':600,'goal':'Study'}
        imported = decode(encode({'workspace':model.data}))
        restored = merge({},imported)['workspace']
        subject = restored['subjects'][0]
        self.assertNotEqual(subject['id'],course['id'])
        self.assertEqual(subject['learning_order'],[subject['topics'][0]['id']])
        self.assertEqual(restored['student_memory'][0]['subject'],subject['id'])
        self.assertEqual(restored['guided_session']['left'],600)
        self.assertEqual(restored['guided_session']['topic'],subject['topics'][0]['id'])

    def test_simulations(self):
        self.assertEqual(simulate('Linear functions',2,1,3)[0],'y = 7')
        self.assertEqual(simulate('Binomial probability',5,.5,3)[0],'P(X = 3) = 0.3125')
        self.assertAlmostEqual(sum(y for _,y in simulate('Binomial probability',15,.35,3)[1]),1)
        self.assertIn('landed',simulate('Projectile motion',15,45,10)[0])
        with self.assertRaises(ValueError):
            simulate('Binomial probability',5,1.1,3)

    def test_actual_exercise_elements_and_ascii_math_are_read_without_scripts(self):
        raw=b'<main><div data-type="exercise"><div data-type="problem">Simplify this expression <math><semantics><mfrac><mn>1</mn><mn>2</mn></mfrac><annotation-xml><mn>EXIT</mn></annotation-xml></semantics></math><script>NOPE</script></div>answer</div></main>'
        result=extract(raw,'simplify expression')
        self.assertIn('(1)/(2)',result)
        for unsupported in ('EXIT','NOPE','answer'):
            self.assertNotIn(unsupported,result)
        self.assertEqual(page_url('https://openstax.org/books/a/pages/b?foo=3').toString(),'https://openstax.org/books/a/pages/b')
        for url in ['https://openstax.org.example.com/books/a/pages/b','http://openstax.org/books/a/pages/b','https://openstax.org:8772/books/a/pages/b']:
            with self.assertRaises(ValueError):
                page_url(url)

    def test_voice_parser_requires_literal_supported_app_and_verb(self):
        self.assertEqual(parse_command('Close Notepad.','win32').verb,'Close')
        self.assertEqual(parse_command('open Text Edit','darwin').target,'com.apple.TextEdit')
        for text in ('could you open calculator','open notepad && calc','open PowerShell','open Calculator after Notepad'):
            self.assertIsNone(parse_command(text,'win32'))

    def test_group_tls_pin_single_use_invite_and_revocation(self):
        room = Room('127.0.0.1','Algebra','Teacher')
        try:
            invite = room.issue()
            self.assertEqual(Invite.parse(invite.encode()),invite)
            with self.assertRaises(PermissionError):
                request(replace(invite,fingerprint='0'*64),'join',alias='Guest')
            joined = request(invite,'join',alias='Guest')
            guest = replace(invite,token=joined['session'])
            with self.assertRaises(PermissionError):
                request(invite,'join',alias='Another guest')
            self.assertEqual(request(guest,'message',body='Hello')['messages'][0]['body'],'Hello')
            room.remove(joined['members'][0]['id'])
            with self.assertRaises(PermissionError):
                request(guest,'state')
            expired=room.issue()
            with room.lock:
                room.invites[expired.token]['join_until'] = 0
            with self.assertRaises(PermissionError):
                request(expired,'join',alias='Too late')
        finally:
            room.close()
