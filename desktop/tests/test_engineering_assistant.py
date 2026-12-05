from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from seneca_desktop.backup_core import decode, encode, merge
from seneca_desktop.engineering_core import (
    AI_DISCIPLINES, BLUEPRINTS, CATEGORIES, CUSTOM_BLUEPRINT_ID,
    add_custom_resource, add_step, blueprint_by_id,
    build_custom_project_prompt, build_engineering_prompt,
    create_custom_project, create_project, delete_project, filter_blueprints,
    find_project, format_guide_markdown, is_custom_project,
    parse_ai_checklist, project_progress, remove_step, toggle_step,
    update_project_notes, valid_https_url,
)
from seneca_desktop.tutor_core import Conversation, MODES
from seneca_desktop.workspace_core import Workspace


class EngineeringCoreTests(unittest.TestCase):
    def test_blueprints_and_curated_resources_are_valid(self):
        self.assertGreaterEqual(len(BLUEPRINTS), 13)
        for expected_id in (
            'fullstack-web',
            'static-website',
            'backend-api',
            'embedded-iot',
            'pcb-hardware',
            'robotics-mechatronics',
            'cad-mechanical',
            'civil-environmental',
        ):
            self.assertIsNotNone(blueprint_by_id(expected_id))
        seen_ids = set()
        for bp in BLUEPRINTS:
            self.assertNotIn(bp.id, seen_ids)
            seen_ids.add(bp.id)
            self.assertIn(bp.category, CATEGORIES)
            self.assertTrue(bp.prerequisites)
            self.assertTrue(bp.starter_stack)
            self.assertTrue(bp.structure.strip())
            self.assertTrue(bp.steps)
            self.assertTrue(bp.pitfalls)
            self.assertTrue(bp.resources)
            self.assertTrue(bp.checklist)
            for res in bp.resources:
                self.assertEqual(valid_https_url(res.url), res.url)

    def test_https_validation_rejects_unsafe_or_non_https_urls(self):
        for bad in (
            '',
            'http://example.com',
            'file:///C:/Windows/System32',
            'javascript:alert(1)',
            'https://user:pass@example.com',
            'https://example.com/path with space',
        ):
            self.assertEqual(valid_https_url(bad), '')
        self.assertEqual(valid_https_url('  https://react.dev/learn  '), 'https://react.dev/learn')

    def test_filtering_and_lookup(self):
        websites = filter_blueprints('Websites')
        self.assertTrue(websites)
        self.assertTrue(all(bp.category == 'Websites' for bp in websites))
        fastapi = filter_blueprints('All', 'FastAPI')
        self.assertEqual([bp.id for bp in fastapi], ['backend-api'])
        self.assertIsNotNone(blueprint_by_id('python-desktop'))
        self.assertIsNone(blueprint_by_id('nonexistent'))

    def test_project_lifecycle_and_markdown_prompt(self):
        model = Workspace()
        subject = model.add_subject('Software Engineering')
        project = create_project(
            model.data,
            'fullstack-web',
            'Campus Study Hub',
            'Build a course planner web app',
            subject=subject['id'],
        )
        self.assertIs(find_project(model.data, project['id']), project)
        done, total = project_progress(project)
        self.assertEqual(done, 0)
        self.assertGreater(total, 0)

        first_id = project['checklist'][0]['id']
        self.assertTrue(toggle_step(project, first_id))
        self.assertEqual(project_progress(project)[0], 1)

        added = add_step(project, 'Set up CI lint check')
        self.assertEqual(project_progress(project)[1], total + 1)
        self.assertTrue(remove_step(project, added['id']))
        self.assertEqual(project_progress(project)[1], total)

        update_project_notes(project, 'Use SQLite locally and PostgreSQL in production.')
        add_custom_resource(project, 'Repo docs', 'https://github.com/sebasnyc/project-seneca-prototype', 'Reference')
        with self.assertRaises(ValueError):
            add_custom_resource(project, 'Bad', 'http://insecure.example')

        bp = blueprint_by_id('fullstack-web')
        md = format_guide_markdown(bp, project)
        self.assertIn('# Campus Study Hub', md)
        self.assertIn('- [x] ', md)
        self.assertIn('Use SQLite locally', md)
        self.assertIn('https://github.com/sebasnyc/project-seneca-prototype', md)

        prompt = build_engineering_prompt(bp, project=project, focus='architecture', custom_question='Should I use Vite?')
        self.assertIn('Campus Study Hub', prompt)
        self.assertIn('Should I use Vite?', prompt)

        self.assertTrue(delete_project(model.data, project['id']))
        self.assertIsNone(find_project(model.data, project['id']))

    def test_tutor_mode_and_backup_roundtrip_and_merge(self):
        self.assertIn('Engineering assistant', MODES)
        convo = Conversation()
        turn = convo.prepare('Help me scaffold a FastAPI service', 'Engineering assistant')
        self.assertIn('software and web engineering assistant', turn.messages[0]['content'])

        model = Workspace()
        subject = model.add_subject('Web Dev')
        proj = create_project(model.data, 'static-website', 'Portfolio', 'Launch personal site', subject=subject['id'])
        toggle_step(proj, proj['checklist'][0]['id'])
        update_project_notes(proj, 'Deploy on GitHub Pages')
        add_custom_resource(proj, 'MDN', 'https://developer.mozilla.org/', 'Docs')

        bundle = {
            'workspace': model.data,
            'chat_library': {
                'active': proj['id'],
                'records': [{
                    'id': proj['id'],
                    'title': 'Engineering chat',
                    'updated': '2026-12-04T12:00:00+00:00',
                    'state': {
                        'messages': [],
                        'entries': [],
                        'draft': 'Plan my portfolio',
                        'mode': 'Engineering assistant',
                        'minutes': 25,
                        'focus_left': 0,
                        'source_ids': [],
                        'subject_id': subject['id'],
                        'topic_id': None,
                        'brain_note_id': None,
                        'last_sources': [],
                        'source_history': {},
                    },
                }],
            },
            'note_draft': '',
        }
        decoded = decode(encode(bundle))
        self.assertEqual(decoded['workspace']['engineering_projects'][0]['name'], 'Portfolio')
        self.assertEqual(decoded['chat_library']['records'][0]['state']['mode'], 'Engineering assistant')

        merged = merge({'workspace': Workspace().data, 'chat_library': {}, 'note_draft': ''}, bundle)
        merged_proj = merged['workspace']['engineering_projects'][0]
        self.assertNotEqual(merged_proj['id'], proj['id'])
        self.assertEqual(merged_proj['subject'], merged['workspace']['subjects'][0]['id'])

    def test_custom_ai_project_prompt_checklist_and_backup_roundtrip(self):
        self.assertIn('Hardware & Electrical', AI_DISCIPLINES)
        self.assertIn('Mechanical & Robotics', AI_DISCIPLINES)
        prompt = build_custom_project_prompt(
            'Build an ESP32 solar weather station with MQTT logging',
            discipline='Hardware & Electrical',
            constraints='Budget under $45, Beginner friendly',
        )
        self.assertIn('Hardware & Electrical', prompt)
        self.assertIn('ESP32 solar weather station', prompt)
        self.assertIn('Budget under $45', prompt)
        with self.assertRaises(ValueError):
            build_custom_project_prompt('   ')

        sample_md = (
            '## Project Overview\nBuild a compact solar logger.\n\n'
            '## Checklist\n'
            '- [ ] Select photovoltaic panel and LiFePO4 charger\n'
            '- [ ] Prototype BME280 + ESP32 on breadboard\n'
            '- [x] Verify deep-sleep current draw under 1mA\n\n'
            '## Common Pitfalls\n'
            '- Protect I2C lines\n'
        )
        items = parse_ai_checklist(sample_md)
        self.assertEqual(
            items,
            [
                'Select photovoltaic panel and LiFePO4 charger',
                'Prototype BME280 + ESP32 on breadboard',
                'Verify deep-sleep current draw under 1mA',
            ],
        )

        model = Workspace()
        custom = create_custom_project(
            model.data,
            'Solar Weather Node',
            'Measure outdoor temp and upload over Wi-Fi',
            sample_md,
            checklist_items=items,
            discipline='Hardware & Electrical',
        )
        self.assertTrue(is_custom_project(custom))
        self.assertEqual(custom['blueprint_id'], CUSTOM_BLUEPRINT_ID)
        self.assertEqual(len(custom['checklist']), 3)

        md_out = format_guide_markdown(BLUEPRINTS[0], custom)
        self.assertIn('# Solar Weather Node', md_out)
        self.assertIn('**Discipline:** Hardware & Electrical', md_out)
        self.assertNotIn(BLUEPRINTS[0].title, md_out)

        chat_prompt = build_engineering_prompt(BLUEPRINTS[0], project=custom, focus='debug')
        self.assertIn('Solar Weather Node', chat_prompt)
        self.assertIn('Discipline: Hardware & Electrical', chat_prompt)

        bundle = {'workspace': model.data, 'chat_library': {}, 'note_draft': ''}
        decoded = decode(encode(bundle))
        reloaded = decoded['workspace']['engineering_projects'][0]
        self.assertTrue(is_custom_project(reloaded))
        self.assertEqual(reloaded['discipline'], 'Hardware & Electrical')
        merged = merge({'workspace': Workspace().data, 'chat_library': {}, 'note_draft': ''}, bundle)
        self.assertEqual(merged['workspace']['engineering_projects'][0]['discipline'], 'Hardware & Electrical')


class EngineeringUiTests(unittest.TestCase):
    def test_engineering_page_and_chat_handoff_without_network(self):
        with TemporaryDirectory() as tmp:
            code = f'''
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QWidget
from seneca_desktop.engineering_window import EngineeringPage
from seneca_desktop.home_window import HomeWindow
from seneca_desktop.study_window import StudyWindow
from seneca_desktop.workspace_core import Workspace

app = QApplication([])

class Owner(QWidget):
    profile = None
    def __init__(self):
        super().__init__()
        self._ws = Workspace()
        self.study = StudyWindow(self, embedded=True)
        self.focus = self.study.focus
        self.calls = []
    def workspace(self):
        return self._ws
    def save_workspace(self):
        self.calls.append('save')
    def ensure_study(self):
        return self.study
    def open_preferences(self):
        pass
    def open_home(self, section):
        self.calls.append(('home', section))
    def open_engineering_chat(self, prompt_text=''):
        self.study.mode.setCurrentText('Engineering assistant')
        if prompt_text:
            self.study.input.setPlainText(prompt_text)
        self.calls.append(('chat', self.study.mode.currentText()))

owner = Owner()
with patch('PySide6.QtNetwork.QNetworkAccessManager.post', side_effect=AssertionError('Unexpected network call')):
    page = EngineeringPage(owner)
    home = HomeWindow(owner)
    assert 'Projects' in home.navigation
    home.show_page('Projects', page)
    app.processEvents()
    page.search.setText('FastAPI')
    app.processEvents()
    assert page.blueprint_list.count() == 1
    assert page.current_blueprint().id == 'backend-api'

    from seneca_desktop.engineering_core import create_project
    proj = create_project(owner.workspace().data, 'backend-api', 'Study API', 'REST backend')
    page.current_project_id = proj['id']
    page.refresh_projects()
    page.render_current()
    assert page.checklist_widget.count() == len(proj['checklist'])
    item = page.checklist_widget.item(0)
    item.setCheckState(Qt.CheckState.Checked)
    app.processEvents()
    assert proj['checklist'][0]['done'] is True

    page.res_label.setText('FastAPI Docs')
    page.res_url.setText('https://fastapi.tiangolo.com/')
    page.add_project_resource()
    assert len(proj['resources']) == 1

    page.custom_question.setText('How do I structure routers?')
    page.send_prompt_to_chat('architecture')
    assert owner.study.mode.currentText() == 'Engineering assistant'
    assert 'Study API' in owner.study.input.toPlainText()
    assert 'How do I structure routers?' in owner.study.input.toPlainText()
    assert ('chat', 'Engineering assistant') in owner.calls

    from seneca_desktop.exchange_files import write_new
    from seneca_desktop.engineering_core import format_guide_markdown
    out = Path({repr(tmp)}) / 'study-api-guide.md'
    write_new(str(out), format_guide_markdown(page.current_blueprint(), proj), {{'.md'}})
    assert out.is_file() and '# Study API' in out.read_text(encoding='utf-8')

    from seneca_desktop.ui import themes
    from seneca_desktop.ui.typography import apply_theme
    from PySide6.QtGui import QPalette
    assert page.tabs.tabText(0) == 'Guide && Stack'
    assert page.tabs.tabText(2) == 'Project Checklist && Notes'
    assert page.tabs.tabText(3) == 'AI Project Builder'
    for theme_name, theme_tokens in themes.THEMES.items():
        apply_theme(app, theme_name, rescale=False)
        page.apply_theme(theme_name)
        assert page.guide_view.palette().color(QPalette.ColorRole.Base).name().lower() == theme_tokens['PAPER'].lower()
        assert page.guide_view.palette().color(QPalette.ColorRole.Text).name().lower() == theme_tokens['INK'].lower()
        assert page.ai_output.palette().color(QPalette.ColorRole.Base).name().lower() == theme_tokens['PAPER'].lower()
        assert page.ai_output.palette().color(QPalette.ColorRole.Text).name().lower() == theme_tokens['INK'].lower()
        rendered_html = page.guide_view.toHtml()
        assert theme_tokens['INK'].lower() in rendered_html.lower()
'''
            result = subprocess.run(
                [sys.executable, '-c', code],
                cwd=str(Path(__file__).resolve().parents[1]),
                env={**__import__('os').environ, 'QT_QPA_PLATFORM': 'offscreen'},
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_ai_project_builder_llm_connection_and_cloud_preview_cancel(self):
        with TemporaryDirectory() as tmp:
            code = f'''
import time
from unittest.mock import patch
from PySide6.QtWidgets import QApplication, QDialog, QWidget
from seneca_desktop.engineering_window import EngineeringPage
from seneca_desktop.study_window import StudyWindow
from seneca_desktop.tutor_core import ProviderConfig
from seneca_desktop.workspace_core import Workspace
from tests.support import Fixture

app = QApplication([])

class Owner(QWidget):
    profile = None
    def __init__(self):
        super().__init__()
        self._ws = Workspace()
        self.study = StudyWindow(self, embedded=True)
        self.focus = self.study.focus
    def workspace(self):
        return self._ws
    def save_workspace(self):
        pass
    def ensure_study(self):
        return self.study
    def open_preferences(self):
        pass

owner = Owner()
fixture = Fixture().start()
try:
    page = EngineeringPage(owner)
    assert 'Not connected' in page.ai_connection_label.text()

    # Cloud connection must open RequestPreview and send nothing when cancelled.
    cloud_cfg = ProviderConfig('cloud', 'https://api.example.com/v1', 'gpt-4o-mini', 'not-a-real-key').validated()
    owner.study.config = cloud_cfg
    page.refresh_connection()
    assert 'api.example.com' in page.ai_connection_label.text()

    page.ai_discipline.setCurrentText('Mechanical & Robotics')
    page.ai_idea.setPlainText('Build a 3-DOF desktop robotic arm controller')
    page.ai_constraints.setText('Use STM32 and inverse kinematics')
    with patch('seneca_desktop.study_window.RequestPreview.exec', return_value=QDialog.DialogCode.Rejected):
        page.generate_ai_guide()
    assert 'cancelled' in page.status.text().lower()
    assert len(fixture.requests) == 0

    # Local fixture LLM completes end-to-end and saves a tracked custom project.
    local_cfg = ProviderConfig('local', fixture.base_url, 'fixture-ok').validated()
    owner.study.config = local_cfg
    page.refresh_connection()
    assert 'fixture-ok' in page.ai_connection_label.text()

    page.generate_ai_guide()
    deadline = time.monotonic() + 5.0
    while page.transport.reply is not None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.02)
    app.processEvents()

    assert len(fixture.requests) == 1
    sent_payload = fixture.requests[0]['payload']
    assert sent_payload['messages'][0]['role'] == 'system'
    assert 'Mechanical & Robotics' in sent_payload['messages'][-1]['content']
    assert page.save_ai_project_btn.isEnabled()
    assert 'PROTOCOL FIXTURE ONLY' in page.ai_output.toPlainText()

    with patch('seneca_desktop.engineering_window.QInputDialog.getText', return_value=('My 3-DOF Arm', True)):
        page.save_ai_project()
    projects = owner.workspace().data['engineering_projects']
    assert len(projects) == 1
    assert projects[0]['name'] == 'My 3-DOF Arm'
    assert projects[0]['blueprint_id'] == 'custom-ai'
    assert projects[0]['discipline'] == 'Mechanical & Robotics'
    assert 'PROTOCOL FIXTURE ONLY' in projects[0]['notes']
finally:
    fixture.stop()
'''
            result = subprocess.run(
                [sys.executable, '-c', code],
                cwd=str(Path(__file__).resolve().parents[1]),
                env={**__import__('os').environ, 'QT_QPA_PLATFORM': 'offscreen'},
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
