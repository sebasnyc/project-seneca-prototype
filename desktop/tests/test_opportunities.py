from datetime import date, datetime, timedelta, timezone
import os
import subprocess
import sys
import textwrap
import unittest

from seneca_desktop import opportunity_core as core
from seneca_desktop.backup_core import decode, encode, merge
from seneca_desktop.tutor_core import Conversation, MODES
from seneca_desktop.workspace_core import Workspace

TODAY = date(2026, 12, 4)
NOW = datetime(2026, 12, 4, 15, tzinfo=timezone(timedelta(hours=-5)))


class OpportunityCoreTests(unittest.TestCase):
    def setUp(self):
        self.model = Workspace()
        self.data = self.model.data

    def test_saved_details_are_validated_and_kept_as_typed(self):
        record = core.add(self.data, 'Internship', '  Summer intern  ', 'Example Robotics',
                          'https://example.com/careers/1?ref=a', date(2026, 12, 20), 'Two short answers')
        self.assertEqual((record['title'], record['link'], record['deadline'], record['status'], record['steps'], record['task']),
                         ('Summer intern', 'https://example.com/careers/1?ref=a', '2026-12-20', 'Saved', [], None))
        self.assertIs(core.find(self.data, record['id']), record)
        for bad in (dict(kind='Fellowship'), dict(title='  '), dict(title='x'*141), dict(title='two\nlines'),
                    dict(link='http://example.com/job'), dict(link='https://user:pw@example.com/'),
                    dict(link='https://example.com:8443/'), dict(link='example.com/job'), dict(link='https://localhost/'),
                    dict(link='javascript:alert(1)'), dict(deadline='next Friday'), dict(deadline='2026-02-30'),
                    dict(deadline=NOW), dict(status='Hired'), dict(notes='x'*6001), dict(owner='someone')):
            before = dict(record)
            with self.assertRaises(ValueError, msg=bad):
                core.update(self.data, record['id'], **bad)
            self.assertEqual(record, before, bad)
        with self.assertRaises(ValueError):
            core.add(self.data, 'Job', '')
        self.assertEqual(len(core.records(self.data)), 1)
        with self.assertRaises(ValueError):
            core.find(self.data, 'missing')

    def test_one_invalid_change_applies_none_of_them(self):
        record = core.add(self.data, 'Job', 'Lab technician')
        with self.assertRaises(ValueError):
            core.update(self.data, record['id'], title='Renamed', link='ftp://example.com/x')
        self.assertEqual((record['title'], record['link']), ('Lab technician', ''))

    def test_each_kind_has_its_own_checklist(self):
        record = core.add(self.data, 'Scholarship', 'STEM award')
        self.assertEqual(core.progress(record), (0, len(core.STEPS['Scholarship'])))
        core.set_step(self.data, record['id'], 2, True)
        core.set_step(self.data, record['id'], 0, True)
        core.set_step(self.data, record['id'], 2, True)
        self.assertEqual((record['steps'], core.progress(record)[0], core.next_step(record)[0]),
                         ([0, 2], 2, 'Gather your documents'))
        core.set_step(self.data, record['id'], 0, False)
        self.assertEqual(record['steps'], [2])
        for index, done in ((7, True), (-1, True), (1, 'yes'), (True, True)):
            with self.assertRaises(ValueError):
                core.set_step(self.data, record['id'], index, done)
        core.update(self.data, record['id'], kind='Scholarship', notes='same kind keeps ticks')
        self.assertEqual(record['steps'], [2])
        core.update(self.data, record['id'], kind='Job')
        self.assertEqual((record['steps'], core.next_step(record)[0]), ([], 'Read the whole posting'))
        for kind in core.KINDS:
            self.assertTrue(all(name and detail for name, detail in core.STEPS[kind]))
        for index in range(len(core.steps(record))):
            core.set_step(self.data, record['id'], index, True)
        self.assertIsNone(core.next_step(record))

    def test_work_still_to_do_is_listed_first_by_deadline(self):
        later = core.add(self.data, 'Job', 'Later', deadline='2026-12-30')
        none = core.add(self.data, 'Job', 'No date')
        soon = core.add(self.data, 'Internship', 'Soon', 'Acme', deadline='2026-12-05')
        passed = core.add(self.data, 'Scholarship', 'Missed', deadline='2026-12-01')
        sent = core.add(self.data, 'Research project', 'Sent', deadline='2026-12-04')
        core.update(self.data, sent['id'], status='Submitted')
        self.assertEqual([r['title'] for r in core.ordered(self.data, TODAY)], ['Soon', 'Later', 'No date', 'Missed', 'Sent'])
        self.assertEqual([r['title'] for r in core.ordered(self.data, TODAY, 'Job')], ['Later', 'No date'])
        self.assertEqual(core.summary(soon, TODAY), 'Internship · Acme · Saved · Due tomorrow · Dec 5')
        self.assertEqual(core.deadline_text(later, TODAY), 'Due in 26 days · Dec 30')
        self.assertEqual(core.deadline_text(none, TODAY), 'No deadline saved')
        self.assertEqual(core.deadline_text(passed, TODAY), 'Deadline passed Dec 1')
        # A submitted application is no longer counted down.
        self.assertEqual(core.deadline_text(sent, TODAY), 'Deadline Dec 4')
        core.update(self.data, later['id'], deadline='2027-01-02')
        self.assertEqual(core.deadline_text(later, TODAY), 'Due in 29 days · Jan 2, 2027')

    def test_search_addresses_come_only_from_listed_sites(self):
        self.assertEqual(core.search_url('web', 'Internship', 'mechanical engineering', 'New York'),
                         'https://duckduckgo.com/?q=mechanical+engineering+internship+New+York')
        self.assertEqual(core.search_url('indeed', 'Internship', 'data & analysis', 'Newark, NJ'),
                         'https://www.indeed.com/jobs?q=data+%26+analysis+internship&l=Newark%2C+NJ')
        self.assertEqual(core.search_url('indeed', 'Job', 'lab technician'), 'https://www.indeed.com/jobs?q=lab+technician')
        # USAJOBS has no checked location field, so the location is not sent.
        self.assertEqual(core.search_url('usajobs', 'Job', 'engineer', 'Boston'), 'https://www.usajobs.gov/Search/Results?k=engineer')
        self.assertEqual(core.search_url('web', 'Scholarship', 'first-generation'), 'https://duckduckgo.com/?q=first-generation+scholarship')
        # Directory pages receive nothing the student typed.
        self.assertEqual(core.search_url('nsf-reu', 'Research project', 'private words', 'home town'),
                         'https://www.nsf.gov/funding/initiatives/reu/search')
        self.assertEqual(core.search_url('careeronestop', 'Scholarship'),
                         'https://www.careeronestop.org/Toolkit/Training/find-scholarships.aspx')
        for arguments in (('web', 'Job', ''), ('web', 'Job', 'x'*121), ('indeed', 'Scholarship', 'art'),
                          ('nsf-reu', 'Job', 'art'), ('monster', 'Job', 'art'), ('web', 'Grant', 'art'),
                          ('web', 'Job', 'art', 'x'*81), ('web', 'Job', 'two\nlines')):
            with self.assertRaises(ValueError, msg=arguments):
                core.search_url(*arguments)
        for kind in core.KINDS:
            sites = core.search_sources(kind)
            self.assertEqual(sites[0]['id'], 'web')
            self.assertGreaterEqual(len(sites), 3)
            for site in sites:
                self.assertTrue(core.allowed_search_url(core.search_url(site['id'], kind, 'biology', 'Remote')))
        for value in ('http://duckduckgo.com/?q=a', 'https://duckduckgo.com.example.org/?q=a', 'https://example.org/?q=a',
                      'https://user@duckduckgo.com/?q=a', 'https://www.indeed.com/jobsearch?q=a',
                      'https://www.nsf.gov/funding/initiatives/reu/search?next=https://example.org', '', None):
            self.assertFalse(core.allowed_search_url(value), value)

    def test_deadline_goes_to_calendar_once_and_follows_changes(self):
        record = core.add(self.data, 'Internship', 'Summer intern', deadline='2026-12-10')
        task, created = core.add_deadline_task(self.model, record['id'], NOW)
        self.assertTrue(created)
        self.assertEqual((task['name'], task['due'], record['task']),
                         ('Apply: Summer intern', '2026-12-10T09:00:00-05:00', task['id']))
        core.update(self.data, record['id'], deadline='2026-12-12', title='Summer robotics intern')
        task['notified'] = True
        again, created = core.add_deadline_task(self.model, record['id'], NOW)
        self.assertFalse(created)
        self.assertIs(again, task)
        self.assertEqual((len(self.data['tasks']), task['due'], task['name'], task['notified']),
                         (1, '2026-12-12T09:00:00-05:00', 'Apply: Summer robotics intern', False))
        task['done'] = True
        with self.assertRaises(ValueError):
            core.add_deadline_task(self.model, record['id'], NOW)
        # Removing the assignment in Calendar lets the student add it again.
        self.data['tasks'].clear()
        self.assertTrue(core.add_deadline_task(self.model, record['id'], NOW)[1])
        core.update(self.data, record['id'], deadline='2026-12-03')
        with self.assertRaises(ValueError):
            core.add_deadline_task(self.model, record['id'], NOW)
        core.update(self.data, record['id'], deadline=None)
        with self.assertRaises(ValueError):
            core.add_deadline_task(self.model, record['id'], NOW)
        with self.assertRaises(ValueError):
            core.add_deadline_task(self.model, record['id'], NOW.replace(tzinfo=None))
        # Due today still counts: the reminder is for this morning.
        core.update(self.data, record['id'], deadline='2026-12-04')
        self.assertEqual(core.add_deadline_task(self.model, record['id'], NOW)[0]['due'], '2026-12-04T09:00:00-05:00')

    def test_chat_drafts_use_only_what_the_student_saved(self):
        record = core.add(self.data, 'Research project', 'Materials REU', 'Example University',
                          'https://example.edu/reu?token=private', '2026-12-10', 'Ask Dr. Lee about housing')
        core.set_step(self.data, record['id'], 0, True)
        draft = core.guide_draft(record, TODAY)
        for expected in ('this research project', 'Title: Materials REU', 'Organization: Example University',
                         'Deadline: Due in 6 days · Dec 10', 'Status: Saved',
                         'Next step on my checklist: Learn about the research', 'Ask Dr. Lee about housing',
                         'Seneca cannot open the link'):
            self.assertIn(expected, draft)
        self.assertNotIn('example.edu', draft)
        bare = core.guide_draft(core.add(self.data, 'Job', 'Tutor'), TODAY)
        self.assertIn('Deadline: none saved', bare)
        self.assertNotIn('Organization:', bare)
        self.assertNotIn('My notes', bare)
        plan = core.search_draft('Scholarship', 'civil engineering', 'New Jersey')
        self.assertIn('I’m looking for a scholarship', plan)
        self.assertIn('Field or interest: civil engineering', plan)
        self.assertIn('Location: New Jersey', plan)
        self.assertNotIn('Field or interest', core.search_draft('Job'))

    def test_guide_mode_forbids_invented_listings(self):
        self.assertIn(core.GUIDE_MODE, MODES)
        turn = Conversation().prepare('Help with my essay', core.GUIDE_MODE)
        system = turn.messages[0]['content']
        for rule in ('Never invent listings', 'cannot browse the web', 'truthful to their real experience',
                     'official posting'):
            self.assertIn(rule, system)
        self.assertEqual(turn.messages[-1], {'role': 'user', 'content': 'Help with my essay'})

    def test_backup_keeps_opportunities_and_their_calendar_link(self):
        record = core.add(self.data, 'Scholarship', 'STEM award', 'Example Foundation', 'https://example.org/award',
                          '2026-12-20', 'Essay: 500 words', now=NOW)
        core.update(self.data, record['id'], status='Preparing')
        core.set_step(self.data, record['id'], 1, True)
        task, _ = core.add_deadline_task(self.model, record['id'], NOW)
        orphan = core.add(self.data, 'Job', 'Tutor', now=NOW)
        orphan['task'] = '0'*32
        original = {'workspace': self.data}
        restored = decode(encode(original))
        saved = restored['workspace']['opportunities']
        self.assertEqual(saved[0], record)
        # A link to an assignment that is not in the file is dropped, not kept dangling.
        self.assertIsNone(saved[1]['task'])
        merged = merge({'workspace': Workspace().data}, restored)['workspace']
        copy = merged['opportunities'][0]
        self.assertNotEqual(copy['id'], record['id'])
        self.assertEqual({k: copy[k] for k in ('kind', 'title', 'organization', 'link', 'deadline', 'status', 'notes', 'steps')},
                         {k: record[k] for k in ('kind', 'title', 'organization', 'link', 'deadline', 'status', 'notes', 'steps')})
        linked = [t for t in merged['tasks'] if t['id'] == copy['task']]
        self.assertEqual([t['name'] for t in linked], ['Apply: STEM award'])
        self.assertNotEqual(copy['task'], task['id'])
        # Merging into a profile that already has records keeps both.
        twice = merge({'workspace': merged}, restored)['workspace']
        self.assertEqual(len(twice['opportunities']), 4)
        self.assertEqual(len({r['id'] for r in twice['opportunities']}), 4)
        for field, value in (('kind', 'Grant'), ('link', 'http://example.org'), ('steps', [9]), ('steps', 'all'),
                             ('status', 'Won'), ('deadline', 'soon'), ('created', '2026-12-04'), ('id', 'short')):
            broken = decode(encode(original))
            broken['workspace']['opportunities'][0][field] = value
            with self.assertRaises(ValueError, msg=field):
                merge({'workspace': Workspace().data}, broken)
        # A profile saved before this feature has no list and still loads.
        self.assertEqual(core.records(Workspace().data), [])
        self.assertNotIn('opportunities', decode(encode({'workspace': Workspace().data}))['workspace'])

    def test_limit_is_reported_instead_of_dropping_records(self):
        self.data['opportunities'] = [{'id': str(i)} for i in range(core.MAX_OPPORTUNITIES)]
        with self.assertRaises(ValueError):
            core.add(self.data, 'Job', 'One more')
        self.assertEqual(len(self.data['opportunities']), core.MAX_OPPORTUNITIES)


class OpportunityPageTests(unittest.TestCase):
    def test_native_page_saves_guides_and_opens_only_reviewed_addresses(self):
        # Disposable Qt process: a fixture owner, no browser, network or AI request.
        script = r'''
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch
from PySide6.QtCore import QDate
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget
from seneca_desktop import opportunity_core as core
from seneca_desktop.home_window import HomeWindow
from seneca_desktop.opportunity_page import OpportunitiesPage
from seneca_desktop.workspace_core import Workspace
app = QApplication([])
model = Workspace()
drafts = []
study = SimpleNamespace(conversation=SimpleNamespace(pending=None, messages=[]), subject_id=None, new_chats=0, mode=None,
                        status=None, persisted=0)
study.input = SimpleNamespace(toPlainText=lambda: drafts[-1] if drafts else '', setPlainText=drafts.append)
def new_chat(): study.new_chats += 1; drafts.clear(); study.conversation.messages = []
study.new_chat = new_chat
study.choose_chat_mode = lambda mode, stem: setattr(study, 'mode', mode)
study.persist = lambda: setattr(study, 'persisted', study.persisted+1)
study.set_status = lambda text: setattr(study, 'status', text)
class Owner(QWidget):
    saves = 0; opened = 0
    def workspace(self): return model
    def save_workspace(self): Owner.saves += 1
    def ensure_study(self): return study
    def open_study(self): Owner.opened += 1
owner = Owner()
assert HomeWindow.destinations[-1] == 'Opportunities'
# Opportunities is embedded in Home. A top-level widget's minimum size can
# override the requested width on Windows before resizeEvent sees it.
page = OpportunitiesPage(owner)
page.setParent(owner)
owner.resize(920, 660)
owner.show()
page.resize(880, 640)
page.show()
app.processEvents()
assert page.empty.isVisible() and not page.list.isVisible() and not page.ask_button.isEnabled()
assert page.detail_title.text() == 'New opportunity' and not any(box.isVisible() for box in page.step_boxes)

# An invalid link is explained and nothing is saved.
page.title.setText('Summer intern'); page.title.textEdited.emit('Summer intern')
page.link.setText('http://example.com/job'); page.save_button.click()
assert 'https://' in page.status.text() and not core.records(model.data) and Owner.saves == 0
page.link.setText('https://example.com/job'); page.organization.setText('Example Robotics')
page.has_deadline.setChecked(True); deadline = date.today()+timedelta(days=9)
page.deadline.setDate(QDate(deadline.year, deadline.month, deadline.day)); page.save_button.click()
first = core.records(model.data)[0]
assert (first['title'], first['link'], first['deadline'], first['kind']) == ('Summer intern', 'https://example.com/job', deadline.isoformat(), 'Internship')
assert page.current == first['id'] and page.list.count() == 1 and page.list.isVisible() and Owner.saves == 1
assert page.save_button.text() == 'Save changes' and page.calendar_button.isEnabled() and page.open_button.isEnabled()
assert [box.isVisible() for box in page.step_boxes] == [True]*7 and page.step_boxes[0].text() == '1. Read the whole posting'

# Ticking a step saves immediately.
page.step_boxes[0].click(); page.step_boxes[2].click()
assert first['steps'] == [0, 2] and page.steps_title.text() == 'Application steps · 2 of 7 done' and Owner.saves == 3
page.step_boxes[2].click()
assert first['steps'] == [0]

# A second record; unsaved edits to it are kept when another row is chosen.
page.add_button.click()
assert page.current is None and page.title.text() == '' and page.status.text().startswith('Enter the details')
page.kind.setCurrentText('Scholarship'); page.title.setText('STEM award'); page.title.textEdited.emit('STEM award'); page.save_button.click()
second = core.records(model.data)[1]
assert second['kind'] == 'Scholarship' and second['deadline'] is None and not page.calendar_button.isEnabled() and not page.open_button.isEnabled()
assert page.step_boxes[0].text() == '1. Check eligibility and requirements' and not page.step_boxes[0].isChecked()
page.notes.setPlainText('Essay is 500 words')
page.list.setCurrentRow(0); app.processEvents()
assert second['notes'] == 'Essay is 500 words' and page.current == first['id'] and page.title.text() == 'Summer intern'
assert page.step_boxes[0].isChecked() and page.list.currentItem().text().startswith('Summer intern')
# An edit that cannot be saved stays on screen instead of being discarded.
page.link.setText('not a link'); page.link.textEdited.emit('not a link')
page.list.setCurrentRow(1); app.processEvents()
assert page.current == first['id'] and page.link.text() == 'not a link' and first['link'] == 'https://example.com/job'
assert page.list.currentRow() == 0 and 'address' in page.status.text()
page.link.setText('https://example.com/job'); page.save_button.click()
page.filter.setCurrentText('Scholarship')
assert page.list.count() == 1 and page.title.text() == 'Summer intern'
page.filter.setCurrentText('All kinds')

# Calendar: one assignment, however often it is requested.
page.calendar_button.click(); page.calendar_button.click()
assert len(model.data['tasks']) == 1 and model.data['tasks'][0]['name'] == 'Apply: Summer intern'
assert 'Calendar updated' in page.status.text() and '9:00 AM' in page.status.text()

with patch('seneca_desktop.opportunity_page.QDesktopServices.openUrl', return_value=True) as browser:
    page.open_button.click()
    assert browser.call_args[0][0].toString() == 'https://example.com/job'

# Application help becomes a separate unsent draft in the guide mode.
drafts.append('unfinished class question'); study.subject_id = 'course'
page.ask_button.click()
assert study.new_chats == 1 and study.mode == 'Opportunity guide' and Owner.opened == 1 and study.persisted == 1
assert drafts[-1].startswith('I’m applying for this internship') and 'Title: Summer intern' in drafts[-1] and 'example.com' not in drafts[-1]
assert 'unsent draft' in study.status
study.conversation.pending = object(); count = len(drafts)
page.ask_button.click()
assert len(drafts) == count and Owner.opened == 1 and 'current chat reply' in page.status.text()
study.conversation.pending = None

# Find: the previewed address is exactly what opens, and only after a click.
page.tabs.setCurrentIndex(1)
assert not page.search_button.isEnabled() and page.preview.text() == 'Enter a field, role or interest.'
assert [page.sources.item(i).text().split('\n')[0] for i in range(page.sources.count())] == ['Web search (DuckDuckGo)', 'Indeed', 'USAJOBS', 'Pathways to Science']
with patch('seneca_desktop.opportunity_page.QDesktopServices.openUrl', return_value=True) as browser:
    page.keywords.setText('mechanical engineering'); page.location.setText('New York')
    assert page.search_button.isEnabled() and browser.call_count == 0
    assert page.preview.text() == 'Your browser will open: https://duckduckgo.com/?q=mechanical+engineering+internship+New+York'
    page.sources.setCurrentRow(1); page.search_button.click()
    assert browser.call_args[0][0].toString() == 'https://www.indeed.com/jobs?q=mechanical+engineering+internship&l=New+York'
    assert page.status.text().startswith('Opened Indeed in your browser')
    page.find_kind.setCurrentText('Research project'); page.sources.setCurrentRow(1); page.keywords.clear()
    assert page.search_button.isEnabled() and page.preview.text().endswith('https://www.nsf.gov/funding/initiatives/reu/search')
    with patch('seneca_desktop.opportunity_page.core.allowed_search_url', return_value=False):
        page.search_button.click()
    assert browser.call_count == 1 and page.status.text() == 'That search site is not available.'
with patch('seneca_desktop.opportunity_page.QDesktopServices.openUrl', return_value=False):
    page.search_button.click()
    assert page.status.text() == 'Your browser did not open. Copy this address instead: https://www.nsf.gov/funding/initiatives/reu/search'
page.plan_button.click()
assert drafts[-1].startswith('I’m looking for a research project') and Owner.opened == 2
next(b for b in page.tabs.widget(1).findChildren(type(page.plan_button)) if b.text() == 'Add one I found').click()
assert page.tabs.currentIndex() == 0 and page.current is None and page.kind.currentText() == 'Research project'

# Delete asks first and mentions the Calendar deadline that stays.
page.list.setCurrentRow(0); app.processEvents()
with patch('seneca_desktop.opportunity_page.QMessageBox.question', return_value=QMessageBox.StandardButton.Cancel) as ask:
    page.delete_button.click()
    assert 'Calendar deadline stays' in ask.call_args[0][2] and len(core.records(model.data)) == 2
with patch('seneca_desktop.opportunity_page.QMessageBox.question', return_value=QMessageBox.StandardButton.Yes):
    page.delete_button.click()
assert [r['title'] for r in core.records(model.data)] == ['STEM award'] and page.current is None and len(model.data['tasks']) == 1
assert page.list.count() == 1 and page.detail_title.text() == 'New opportunity'

# Narrow windows stack the list above the details.
# The page must be able to shrink below the breakpoint to stack at all.
assert page.minimumSizeHint().width() < 560, page.minimumSizeHint()
page.resize(560, 520); app.processEvents()
assert page.width() == 560, page.width()
assert page.split.direction() == page.split.Direction.TopToBottom
assert page.find_actions.direction() == page.find_actions.Direction.TopToBottom
page.resize(900, 640); app.processEvents()
assert page.split.direction() == page.split.Direction.LeftToRight
assert page.find_actions.direction() == page.find_actions.Direction.LeftToRight
print('OPPORTUNITIES PAGE OK')
'''
        result = subprocess.run([sys.executable, '-c', textwrap.dedent(script)],
                                env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'}, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertIn('OPPORTUNITIES PAGE OK', result.stdout)

    def test_application_help_reaches_the_real_chat_as_an_unsent_guide_draft(self):
        # The real embedded Chat, with every network call forbidden.
        script = r'''
from datetime import date, timedelta
from unittest.mock import patch
from PySide6.QtWidgets import QApplication, QWidget
from seneca_desktop import opportunity_core as core
from seneca_desktop.opportunity_page import OpportunitiesPage
from seneca_desktop.study_window import StudyWindow
from seneca_desktop.tutor_core import MODES
from seneca_desktop.workspace_core import Workspace
app = QApplication([])
model = Workspace()
study = StudyWindow(embedded=True)
class Owner(QWidget):
    opened = 0
    def workspace(self): return model
    def save_workspace(self): pass
    def ensure_study(self): return study
    def open_study(self): Owner.opened += 1
owner = Owner()
core.add(model.data, 'Internship', 'Summer intern', 'Example Robotics', 'https://example.com/job?token=PRIVATE',
         date.today()+timedelta(days=9), 'Two short answers.')
page = OpportunitiesPage(owner); page.list.setCurrentRow(0); app.processEvents()
study.input.setPlainText('EARLIER CLASS DRAFT'); study.persist()
refuse = AssertionError('Unexpected network request')
with patch('PySide6.QtNetwork.QNetworkAccessManager.post', side_effect=refuse), \
        patch('PySide6.QtNetwork.QNetworkAccessManager.get', side_effect=refuse):
    page.ask_button.click(); app.processEvents()
draft = study.input.toPlainText()
assert study.mode.currentText() == 'Opportunity guide' and Owner.opened == 1
assert not study.conversation.messages and not study.conversation.pending
assert 'Title: Summer intern' in draft and 'example.com' not in draft and 'PRIVATE' not in draft
assert 'unsent draft' in study.state.text()
# The earlier class draft is kept as its own saved chat.
assert len(study.library.records) == 2 and 'EARLIER CLASS DRAFT' in repr(study.library.records)
# Sending would carry the guide's rules.
assert MODES['Opportunity guide'] in repr(study.conversation.prepare(draft, study.mode.currentText(), '', 0))
print('OPPORTUNITIES CHAT OK')
'''
        result = subprocess.run([sys.executable, '-c', textwrap.dedent(script)],
                                env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'}, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertIn('OPPORTUNITIES CHAT OK', result.stdout)


if __name__ == '__main__':
    unittest.main()
