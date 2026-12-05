"""Native Engineering Assistant hub: starter guides, curated resources, and local project tracking."""
import html
from urllib.parse import urlsplit
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPalette
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QPlainTextEdit, QPushButton, QScrollArea, QTabWidget, QTextBrowser,
    QVBoxLayout, QWidget,
)

from .engineering_core import (
    AI_DISCIPLINES, BLUEPRINTS, CATEGORIES, PROMPT_FOCUSES,
    add_custom_resource, add_step, blueprint_by_id, build_custom_project_prompt,
    build_engineering_prompt, create_custom_project, create_project,
    delete_project, ensure_projects, filter_blueprints, find_project,
    format_guide_markdown, is_custom_project, parse_ai_checklist,
    project_progress, remove_step, toggle_step, update_project_notes,
    valid_https_url,
)
from .exchange_files import write_new
from .privacy import protect_turn
from .response_format import response_html
from .theme import role, workspace_card
from .tutor_core import Conversation
from .tutor_transport import TutorTransport
from .ui import tokens
from .ui.components import PrimaryButton, SecondaryButton, Sidebar, Toast, panel_layout


USER_ROLE = Qt.ItemDataRole.UserRole


class EngineeringPage(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.current_blueprint_id = BLUEPRINTS[0].id
        self.current_project_id = None
        self._loading_project = False
        self._connected_study = None
        self._active_token = None
        self._last_ai_request = None
        self._last_ai_markdown = ''
        self._last_ai_checklist = []

        self.transport = TutorTransport(self)
        self.transport.succeeded.connect(self._ai_succeeded)
        self.transport.failed.connect(self._ai_failed)
        self.transport.cancelled.connect(self._ai_cancelled)

        shell = QHBoxLayout(self)
        shell.setContentsMargins(8, 8, 8, 8)
        shell.setSpacing(10)

        # Left navigation sidebar: filter + blueprints + saved projects
        sidebar = Sidebar()
        sidebar.setMinimumWidth(220)
        sidebar.setMaximumWidth(285)
        side = panel_layout(sidebar, compact=True)

        side.addWidget(role(QLabel('Engineering guides'), 'section'))
        self.category = QComboBox()
        self.category.setAccessibleName('Project category filter')
        self.category.addItems(list(CATEGORIES))
        self.category.currentTextChanged.connect(self.refresh_blueprints)
        side.addWidget(self.category)

        self.search = QLineEdit()
        self.search.setAccessibleName('Filter engineering guides')
        self.search.setPlaceholderText('Search guides, stacks, tools…')
        self.search.textChanged.connect(self.refresh_blueprints)
        side.addWidget(self.search)

        self.blueprint_list = role(QListWidget(), 'flat')
        self.blueprint_list.setAccessibleName('Project starter guides')
        self.blueprint_list.currentRowChanged.connect(self.select_blueprint_row)
        side.addWidget(self.blueprint_list, 2)

        side.addWidget(role(QLabel('My projects'), 'section'))
        self.project_list = role(QListWidget(), 'flat')
        self.project_list.setAccessibleName('Saved engineering projects')
        self.project_list.currentRowChanged.connect(self.select_project_row)
        side.addWidget(self.project_list, 1)

        proj_actions = QHBoxLayout()
        self.new_project_btn = PrimaryButton('+ New project')
        self.new_project_btn.clicked.connect(self.start_project_dialog)
        proj_actions.addWidget(self.new_project_btn, 1)
        self.delete_project_btn = SecondaryButton('Delete')
        self.delete_project_btn.clicked.connect(self.delete_active_project)
        proj_actions.addWidget(self.delete_project_btn)
        side.addLayout(proj_actions)
        shell.addWidget(sidebar)

        # Right column: tabbed workspace
        content = QWidget()
        main = QVBoxLayout(content)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(8)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        self.guide_title = role(QLabel(), 'title')
        self.guide_title.setWordWrap(True)
        title_box.addWidget(self.guide_title)
        self.guide_meta = role(QLabel(), 'muted')
        self.guide_meta.setWordWrap(True)
        title_box.addWidget(self.guide_meta)
        self.ai_connection_label = role(QLabel(), 'muted')
        self.ai_connection_label.setWordWrap(True)
        title_box.addWidget(self.ai_connection_label)
        header.addLayout(title_box, 1)

        self.start_from_guide_btn = PrimaryButton('Start project from guide')
        self.start_from_guide_btn.clicked.connect(self.start_project_dialog)
        header.addWidget(self.start_from_guide_btn)
        self.ask_chat_btn = SecondaryButton('Ask Seneca in Chat')
        self.ask_chat_btn.clicked.connect(lambda: self.send_prompt_to_chat('kickoff'))
        header.addWidget(self.ask_chat_btn)
        self.ai_connection_btn = SecondaryButton('AI connection…')
        self.ai_connection_btn.clicked.connect(self.configure_connection)
        header.addWidget(self.ai_connection_btn)
        main.addLayout(header)

        self.tabs = QTabWidget()
        main.addWidget(self.tabs, 1)

        self.build_guide_tab()
        self.build_resources_tab()
        self.build_project_tab()
        self.build_ai_builder_tab()

        self.status = Toast('')
        main.addWidget(self.status)
        shell.addWidget(content, 1)

        self._notes_timer = QTimer(self)
        self._notes_timer.setSingleShot(True)
        self._notes_timer.setInterval(300)
        self._notes_timer.timeout.connect(self.save_notes)

        self.refresh_connection()
        self.refresh_blueprints()
        self.refresh_projects()
        self.apply_theme()

    def build_guide_tab(self):
        tab = QWidget()
        layout = panel_layout(tab, compact=True)

        self.guide_view = QTextBrowser()
        self.guide_view.setAccessibleName('Engineering starter guide')
        self.guide_view.setOpenExternalLinks(False)
        self.guide_view.setOpenLinks(False)
        layout.addWidget(self.guide_view, 1)

        actions = QHBoxLayout()
        copy_btn = SecondaryButton('Copy guide (Markdown)')
        copy_btn.clicked.connect(self.copy_guide)
        actions.addWidget(copy_btn)
        export_btn = SecondaryButton('Export guide (.md)…')
        export_btn.clicked.connect(self.export_guide)
        actions.addWidget(export_btn)
        actions.addStretch()
        layout.addLayout(actions)
        self.tabs.addTab(tab, 'Guide && Stack')

    def build_resources_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName('settingsContent')
        scroll.setWidget(body)
        layout = panel_layout(body, compact=True)

        note = role(QLabel(
            'Official documentation and starter tools for this guide. Links open in your browser only when you click Open.'
        ), 'muted')
        note.setWordWrap(True)
        layout.addWidget(note)

        card, box = workspace_card('Curated starter resources')
        self.resource_list = QListWidget()
        self.resource_list.setAccessibleName('Curated starter resources')
        self.resource_list.setMinimumHeight(180)
        self.resource_list.itemActivated.connect(lambda _item: self.open_selected_resource(self.resource_list))
        box.addWidget(self.resource_list)
        open_row = QHBoxLayout()
        open_btn = PrimaryButton('Open selected in browser')
        open_btn.clicked.connect(lambda: self.open_selected_resource(self.resource_list))
        open_row.addWidget(open_btn)
        copy_url_btn = SecondaryButton('Copy URL')
        copy_url_btn.clicked.connect(lambda: self.copy_selected_resource_url(self.resource_list))
        open_row.addWidget(copy_url_btn)
        open_row.addStretch()
        box.addLayout(open_row)
        layout.addWidget(card)

        self.custom_res_card, custom_box = workspace_card('Saved project links')
        self.custom_resource_hint = role(QLabel('Select or start a project to save custom repository, design, or doc links.'), 'muted')
        self.custom_resource_hint.setWordWrap(True)
        custom_box.addWidget(self.custom_resource_hint)
        self.custom_resource_list = QListWidget()
        self.custom_resource_list.setAccessibleName('Saved project resource links')
        self.custom_resource_list.setMinimumHeight(120)
        self.custom_resource_list.itemActivated.connect(lambda _item: self.open_selected_resource(self.custom_resource_list))
        custom_box.addWidget(self.custom_resource_list)

        add_row = QHBoxLayout()
        self.res_label = QLineEdit()
        self.res_label.setPlaceholderText('Link label (e.g. Figma mockup)')
        self.res_url = QLineEdit()
        self.res_url.setPlaceholderText('https://...')
        self.res_note = QLineEdit()
        self.res_note.setPlaceholderText('Short note (optional)')
        self.res_add_btn = SecondaryButton('Save link')
        self.res_add_btn.clicked.connect(self.add_project_resource)
        add_row.addWidget(self.res_label, 1)
        add_row.addWidget(self.res_url, 2)
        add_row.addWidget(self.res_note, 1)
        add_row.addWidget(self.res_add_btn)
        custom_box.addLayout(add_row)

        custom_open_row = QHBoxLayout()
        self.open_custom_btn = SecondaryButton('Open saved link')
        self.open_custom_btn.clicked.connect(lambda: self.open_selected_resource(self.custom_resource_list))
        custom_open_row.addWidget(self.open_custom_btn)
        custom_open_row.addStretch()
        custom_box.addLayout(custom_open_row)
        layout.addWidget(self.custom_res_card)
        layout.addStretch()

        self.tabs.addTab(scroll, 'Resources')

    def build_project_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName('settingsContent')
        scroll.setWidget(body)
        layout = panel_layout(body, compact=True)

        self.project_banner = role(QLabel(), 'reading')
        self.project_banner.setWordWrap(True)
        layout.addWidget(self.project_banner)

        check_card, check_box = workspace_card('Setup & build checklist')
        self.checklist_widget = QListWidget()
        self.checklist_widget.setAccessibleName('Project checklist')
        self.checklist_widget.setMinimumHeight(180)
        self.checklist_widget.itemChanged.connect(self.checklist_item_changed)
        check_box.addWidget(self.checklist_widget)

        step_row = QHBoxLayout()
        self.new_step_input = QLineEdit()
        self.new_step_input.setPlaceholderText('Add a custom task or milestone…')
        self.new_step_input.returnPressed.connect(self.add_project_step)
        self.add_step_btn = SecondaryButton('Add step')
        self.add_step_btn.clicked.connect(self.add_project_step)
        self.remove_step_btn = SecondaryButton('Remove selected')
        self.remove_step_btn.clicked.connect(self.remove_project_step)
        step_row.addWidget(self.new_step_input, 1)
        step_row.addWidget(self.add_step_btn)
        step_row.addWidget(self.remove_step_btn)
        check_box.addLayout(step_row)
        layout.addWidget(check_card)

        notes_card, notes_box = workspace_card('Project notes & architecture decisions')
        self.project_notes = QPlainTextEdit()
        self.project_notes.setAccessibleName('Project notes')
        self.project_notes.setPlaceholderText('Record tech choices, setup commands, API endpoints, or next steps…')
        self.project_notes.setMinimumHeight(110)
        self.project_notes.textChanged.connect(self._schedule_notes_save)
        notes_box.addWidget(self.project_notes)
        layout.addWidget(notes_card)

        ai_card, ai_box = workspace_card('Get tailored help in Seneca Chat')
        prompt_row = QHBoxLayout()
        self.prompt_focus = QComboBox()
        self.prompt_focus.setAccessibleName('Engineering prompt focus')
        for key_name, label in PROMPT_FOCUSES.items():
            self.prompt_focus.addItem(label, key_name)
        prompt_row.addWidget(self.prompt_focus, 1)
        self.draft_prompt_btn = PrimaryButton('Prepare prompt in Chat')
        self.draft_prompt_btn.clicked.connect(lambda: self.send_prompt_to_chat(self.prompt_focus.currentData()))
        prompt_row.addWidget(self.draft_prompt_btn)
        ai_box.addLayout(prompt_row)

        self.custom_question = QLineEdit()
        self.custom_question.setPlaceholderText('Optional specific question (e.g. "How should I deploy this with a free DB?")…')
        ai_box.addWidget(self.custom_question)
        layout.addWidget(ai_card)
        layout.addStretch()

        self.tabs.addTab(scroll, 'Project Checklist && Notes')

    def build_ai_builder_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName('settingsContent')
        scroll.setWidget(body)
        layout = panel_layout(body, compact=True)

        note = role(QLabel(
            'Describe any project across any engineering discipline. Uses Seneca\'s configured LLM connection '
            '(with privacy redaction and cloud send preview).'
        ), 'muted')
        note.setWordWrap(True)
        layout.addWidget(note)

        form_card, form_box = workspace_card('Describe your engineering project')
        disc_row = QHBoxLayout()
        disc_row.addWidget(role(QLabel('Discipline'), 'field'))
        self.ai_discipline = QComboBox()
        self.ai_discipline.setAccessibleName('Engineering discipline')
        self.ai_discipline.addItems(list(AI_DISCIPLINES))
        disc_row.addWidget(self.ai_discipline, 1)
        form_box.addLayout(disc_row)

        self.ai_idea = QPlainTextEdit()
        self.ai_idea.setAccessibleName('Custom engineering project idea')
        self.ai_idea.setPlaceholderText(
            'What do you want to design or build? (e.g. "ESP32 solar soil monitor with web dashboard", '
            '"3-DOF desktop robotic arm", or "Next.js study group scheduler")…'
        )
        self.ai_idea.setMinimumHeight(80)
        form_box.addWidget(self.ai_idea)

        self.ai_constraints = QLineEdit()
        self.ai_constraints.setAccessibleName('Project constraints or tools')
        self.ai_constraints.setPlaceholderText('Optional tools, budget, parts on hand, skill level, or deadline…')
        form_box.addWidget(self.ai_constraints)

        btn_row = QHBoxLayout()
        self.generate_ai_btn = PrimaryButton('Generate project guide')
        self.generate_ai_btn.clicked.connect(self.generate_ai_guide)
        btn_row.addWidget(self.generate_ai_btn)
        self.stop_ai_btn = SecondaryButton('Stop')
        self.stop_ai_btn.setEnabled(False)
        self.stop_ai_btn.clicked.connect(self.cancel_work)
        btn_row.addWidget(self.stop_ai_btn)
        self.send_ai_chat_btn = SecondaryButton('Send to Chat instead')
        self.send_ai_chat_btn.clicked.connect(self.send_ai_builder_to_chat)
        btn_row.addWidget(self.send_ai_chat_btn)
        self.ai_builder_conn_btn = SecondaryButton('Configure LLM…')
        self.ai_builder_conn_btn.clicked.connect(self.configure_connection)
        btn_row.addWidget(self.ai_builder_conn_btn)
        btn_row.addStretch()
        form_box.addLayout(btn_row)
        layout.addWidget(form_card)

        out_card, out_box = workspace_card('Generated project guide & starter plan')
        self.ai_output = QTextBrowser()
        self.ai_output.setAccessibleName('Generated AI engineering guide')
        self.ai_output.setOpenExternalLinks(False)
        self.ai_output.setOpenLinks(False)
        self.ai_output.setMinimumHeight(230)
        out_box.addWidget(self.ai_output, 1)

        out_actions = QHBoxLayout()
        self.save_ai_project_btn = PrimaryButton('Save AI guide as project')
        self.save_ai_project_btn.setEnabled(False)
        self.save_ai_project_btn.clicked.connect(self.save_ai_project)
        out_actions.addWidget(self.save_ai_project_btn)
        self.copy_ai_btn = SecondaryButton('Copy guide (Markdown)')
        self.copy_ai_btn.setEnabled(False)
        self.copy_ai_btn.clicked.connect(self.copy_ai_guide)
        out_actions.addWidget(self.copy_ai_btn)
        self.export_ai_btn = SecondaryButton('Export (.md)…')
        self.export_ai_btn.setEnabled(False)
        self.export_ai_btn.clicked.connect(self.export_ai_guide)
        out_actions.addWidget(self.export_ai_btn)
        out_actions.addStretch()
        out_box.addLayout(out_actions)
        layout.addWidget(out_card, 1)

        self.tabs.addTab(scroll, 'AI Project Builder')

    def current_blueprint(self):
        return blueprint_by_id(self.current_blueprint_id) or BLUEPRINTS[0]

    def active_project(self):
        if not self.current_project_id:
            return None
        return find_project(self.owner.workspace().data, self.current_project_id)

    def select_blueprint(self, blueprint_id):
        if blueprint_by_id(blueprint_id) is None:
            return
        self.current_blueprint_id = blueprint_id
        for row in range(self.blueprint_list.count()):
            item = self.blueprint_list.item(row)
            if item.data(USER_ROLE) == blueprint_id:
                self.blueprint_list.setCurrentRow(row)
                break
        self.render_current()

    def refresh_blueprints(self):
        matches = filter_blueprints(self.category.currentText(), self.search.text())
        self.blueprint_list.blockSignals(True)
        self.blueprint_list.clear()
        selected_row = -1
        for idx, bp in enumerate(matches):
            item = QListWidgetItem(f'{bp.title}\n{bp.category} · {bp.difficulty}')
            item.setData(USER_ROLE, bp.id)
            self.blueprint_list.addItem(item)
            if bp.id == self.current_blueprint_id:
                selected_row = idx
        if selected_row >= 0:
            self.blueprint_list.setCurrentRow(selected_row)
        elif matches:
            self.current_blueprint_id = matches[0].id
            self.blueprint_list.setCurrentRow(0)
        self.blueprint_list.blockSignals(False)
        self.render_current()

    def _study(self):
        ensure = getattr(self.owner, 'ensure_study', None)
        if not callable(ensure):
            return None
        study = ensure()
        if study is not None and study is not self._connected_study and hasattr(study, 'stateChanged'):
            try:
                study.stateChanged.connect(self.refresh_connection)
            except (TypeError, RuntimeError):
                pass
            self._connected_study = study
        return study

    def refresh_connection(self):
        study = self._study()
        config = getattr(study, 'config', None) if study is not None else None
        if config is None:
            self.ai_connection_label.setText(
                'LLM connection: Not connected — curated offline guides are ready, or click "AI connection…" to generate custom guides.'
            )
        else:
            mode_kind = 'Local' if getattr(config, 'kind', '') == 'local' else 'Cloud (with preview)'
            host = urlsplit(getattr(config, 'base_url', '')).netloc or (
                'Local server' if getattr(config, 'kind', '') == 'local' else 'Cloud provider'
            )
            model = getattr(config, 'model', '')
            detail = f'{host} · {model}' if model else host
            self.ai_connection_label.setText(f'LLM connection: {detail} [{mode_kind}]')

    def configure_connection(self):
        study = self._study()
        if study is None:
            self.status.setText('Open Seneca Chat settings to configure your LLM connection.')
            return
        configure = getattr(study, 'configure', None)
        if callable(configure):
            configure()
        else:
            open_conn = getattr(study, 'open_connections', None)
            if callable(open_conn):
                open_conn()
        self.refresh_connection()

    def refresh_projects(self):
        projects = ensure_projects(self.owner.workspace().data)
        self.project_list.blockSignals(True)
        self.project_list.clear()
        selected_row = -1
        for idx, proj in enumerate(projects):
            done, total = project_progress(proj)
            bp = blueprint_by_id(proj.get('blueprint_id'))
            if is_custom_project(proj):
                tag = f'AI · {proj.get("discipline") or "Custom guide"}'
            else:
                tag = bp.category if bp else 'Project'
            item = QListWidgetItem(f'{proj["name"]} ({done}/{total})\n{tag}')
            item.setData(USER_ROLE, proj['id'])
            self.project_list.addItem(item)
            if proj['id'] == self.current_project_id:
                selected_row = idx
        if selected_row >= 0:
            self.project_list.setCurrentRow(selected_row)
        elif self.current_project_id and not find_project(self.owner.workspace().data, self.current_project_id):
            self.current_project_id = None
        self.project_list.blockSignals(False)
        self.delete_project_btn.setEnabled(self.active_project() is not None)

    def select_blueprint_row(self, row):
        if row < 0:
            return
        item = self.blueprint_list.item(row)
        if not item:
            return
        self.current_blueprint_id = item.data(USER_ROLE)
        self.current_project_id = None
        self.project_list.blockSignals(True)
        self.project_list.setCurrentRow(-1)
        self.project_list.blockSignals(False)
        self.delete_project_btn.setEnabled(False)
        self.render_current()

    def select_project_row(self, row):
        if row < 0:
            return
        item = self.project_list.item(row)
        if not item:
            return
        project = find_project(self.owner.workspace().data, item.data(USER_ROLE))
        if not project:
            return
        self.current_project_id = project['id']
        if blueprint_by_id(project.get('blueprint_id')):
            self.current_blueprint_id = project['blueprint_id']
        self.delete_project_btn.setEnabled(True)
        self.render_current()

    def render_current(self):
        bp = self.current_blueprint()
        proj = self.active_project()
        if proj and is_custom_project(proj):
            done, total = project_progress(proj)
            discipline = proj.get('discipline') or 'Custom AI guide'
            self.guide_title.setText(proj['name'])
            goal = f' · {proj["goal"]}' if proj.get('goal') else ''
            self.guide_meta.setText(f'Custom AI Project ({done}/{total} steps done) · {discipline}{goal}')
            self.guide_view.setHtml(self._render_custom_guide_html(proj))
        elif proj:
            done, total = project_progress(proj)
            self.guide_title.setText(proj['name'])
            goal = f' · {proj["goal"]}' if proj.get('goal') else ''
            self.guide_meta.setText(f'Project ({done}/{total} steps done) · Blueprint: {bp.title}{goal}')
            self.guide_view.setHtml(self._render_guide_html(bp))
        else:
            self.guide_title.setText(bp.title)
            self.guide_meta.setText(f'{bp.category} · {bp.difficulty} · {bp.summary}')
            self.guide_view.setHtml(self._render_guide_html(bp))

        self.render_resources(bp, proj)
        self.render_project_panel(bp, proj)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_connection()
        if getattr(self, '_theme_colors', None) != (tokens.PAPER, tokens.INK, tokens.GOLD_DEEP):
            self.apply_theme()

    def _apply_browser_theme(self, browser):
        palette = browser.palette()
        palette.setColor(QPalette.ColorRole.Base, QColor(tokens.PAPER))
        palette.setColor(QPalette.ColorRole.Text, QColor(tokens.INK))
        palette.setColor(QPalette.ColorRole.WindowText, QColor(tokens.INK))
        browser.setPalette(palette)
        browser.document().setDefaultStyleSheet(
            f'body, p, li, td, th {{ color: {tokens.INK}; font-size: {tokens.BODY}px; line-height: 1.5; }}'
            f'h1, h2, h3, h4 {{ color: {tokens.GOLD_DEEP}; margin-top: 12px; margin-bottom: 4px; }}'
            f'a {{ color: {tokens.GOLD_DEEP}; }}'
            f'blockquote {{ border-left: 3px solid {tokens.GOLD_DEEP}; padding-left: 10px; color: {tokens.MUTED}; }}'
            f'code {{ font-family: "{tokens.MONO_FONT}"; background-color: {tokens.SUNKEN}; color: {tokens.INK}; padding: 1px 4px; }}'
            f'pre {{ font-family: "{tokens.MONO_FONT}"; background-color: {tokens.WASH}; color: {tokens.INK}; padding: 10px; border: 1px solid {tokens.BORDER}; }}'
        )

    def apply_theme(self, _name=None):
        self._theme_colors = (tokens.PAPER, tokens.INK, tokens.GOLD_DEEP)
        self._apply_browser_theme(self.guide_view)
        self._apply_browser_theme(self.ai_output)
        if self._last_ai_markdown:
            self.ai_output.setHtml(response_html(self._last_ai_markdown))
        elif self._active_token is None and not self.ai_output.toPlainText().strip():
            self.ai_output.setHtml(
                f'<p style="color:{tokens.MUTED};">Generated AI guide will appear here after you describe your project above and click Generate.</p>'
            )
        self.render_current()

    def _render_custom_guide_html(self, proj):
        notes = (proj.get('notes') or '').strip()
        if notes:
            return response_html(notes)
        return (
            f'<p style="color:{tokens.MUTED};">No custom guide text is saved yet. '
            'Add notes in <b>Project Checklist &amp; Notes</b> or generate a guide in <b>AI Project Builder</b>.</p>'
        )

    def _render_guide_html(self, bp):
        esc = html.escape
        prereq_html = ''.join(f'<li>{esc(item)}</li>' for item in bp.prerequisites)
        stack_html = ''.join(
            f'<li><b>{esc(layer)}:</b> {esc(tool)} — {esc(purpose)}</li>'
            for layer, tool, purpose in bp.starter_stack
        )
        steps_html = []
        for idx, step in enumerate(bp.steps, 1):
            cmd = f'<br><code>{esc(step.command)}</code>' if step.command else ''
            steps_html.append(f'<li><b>{idx}. {esc(step.title)}</b> — {esc(step.detail)}{cmd}</li>')
        pitfalls_html = ''.join(f'<li>{esc(item)}</li>' for item in bp.pitfalls)
        return (
            f'<div style="color:{tokens.INK}; font-size:{tokens.BODY}px; line-height:1.5;">'
            f'<p><b style="color:{tokens.GOLD_DEEP};">When to choose this:</b> {esc(bp.when_to_choose)}</p>'
            f'<h3 style="color:{tokens.GOLD_DEEP};">Prerequisites</h3><ul>{prereq_html}</ul>'
            f'<h3 style="color:{tokens.GOLD_DEEP};">Recommended starter stack</h3><ul>{stack_html}</ul>'
            f'<h3 style="color:{tokens.GOLD_DEEP};">Starter folder layout</h3>'
            f'<pre style="font-family:\'{tokens.MONO_FONT}\'; background-color:{tokens.WASH}; color:{tokens.INK}; padding:10px; border:1px solid {tokens.BORDER};">{esc(bp.structure)}</pre>'
            f'<h3 style="color:{tokens.GOLD_DEEP};">Step-by-step build guide</h3><ol style="padding-left:18px;">{"".join(steps_html)}</ol>'
            f'<h3 style="color:{tokens.GOLD_DEEP};">Common pitfalls to avoid</h3><ul>{pitfalls_html}</ul>'
            f'</div>'
        )

    def render_resources(self, bp, proj):
        custom = is_custom_project(proj)
        self.resource_list.clear()
        if not custom:
            for res in bp.resources:
                item = QListWidgetItem(f'{res.label}\n{res.url} — {res.note}')
                item.setData(USER_ROLE, res.url)
                self.resource_list.addItem(item)
            if self.resource_list.count():
                self.resource_list.setCurrentRow(0)

        has_project = proj is not None
        self.custom_resource_list.clear()
        for entry in (proj.get('resources', []) if proj else []):
            extra = f' — {entry["note"]}' if entry.get('note') else ''
            item = QListWidgetItem(f'{entry["label"]}\n{entry["url"]}{extra}')
            item.setData(USER_ROLE, entry['url'])
            self.custom_resource_list.addItem(item)
        for widget in (self.res_label, self.res_url, self.res_note, self.res_add_btn, self.open_custom_btn):
            widget.setEnabled(has_project)
        if custom:
            self.custom_resource_hint.setText(
                f'Saved links for custom project "{proj["name"]}". Only valid https:// links are allowed.'
            )
        else:
            self.custom_resource_hint.setText(
                f'Saved links for "{proj["name"]}". Only https:// links are allowed.' if has_project
                else 'Start or select a project to save custom repository, design, or doc links.'
            )

    def render_project_panel(self, bp, proj):
        self._loading_project = True
        try:
            self.checklist_widget.clear()
            has_project = proj is not None
            for widget in (self.checklist_widget, self.new_step_input, self.add_step_btn, self.remove_step_btn, self.project_notes):
                widget.setEnabled(has_project)
            if not has_project:
                self.project_banner.setText(
                    f'No active project selected. Click "Start project from guide" to create a local checklist and workspace for {bp.title}.'
                )
                self.project_notes.setPlainText('')
                return
            done, total = project_progress(proj)
            self.project_banner.setText(f'Active project: {proj["name"]} · {done} of {total} steps completed')
            for step in proj.get('checklist', []):
                item = QListWidgetItem(step['text'])
                item.setData(USER_ROLE, step['id'])
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked if step.get('done') else Qt.CheckState.Unchecked)
                self.checklist_widget.addItem(item)
            self.project_notes.setPlainText(proj.get('notes', ''))
        finally:
            self._loading_project = False

    def start_project_dialog(self):
        bp = self.current_blueprint()
        name, ok = QInputDialog.getText(
            self,
            'New engineering project',
            f'Project name (using "{bp.title}"):',
            text=f'My {bp.title}',
        )
        if not ok or not name.strip():
            return
        goal, ok_goal = QInputDialog.getText(
            self,
            'Project goal (optional)',
            'What are you building? (1 sentence, optional):',
        )
        if not ok_goal:
            goal = ''
        try:
            project = create_project(self.owner.workspace().data, bp.id, name, goal)
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.owner.save_workspace()
        self.current_project_id = project['id']
        self.refresh_projects()
        self.render_current()
        self.tabs.setCurrentIndex(2)
        self.status.setText(f'Created project "{project["name"]}" with {len(project["checklist"])} starter steps.')

    def delete_active_project(self):
        proj = self.active_project()
        if not proj:
            return
        answer = QMessageBox.question(
            self,
            'Delete project?',
            f'Delete "{proj["name"]}" and its checklist/notes from your local workspace?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        delete_project(self.owner.workspace().data, proj['id'])
        self.owner.save_workspace()
        self.current_project_id = None
        self.refresh_projects()
        self.render_current()
        self.status.setText('Project deleted.')

    def checklist_item_changed(self, item):
        if self._loading_project:
            return
        proj = self.active_project()
        if not proj:
            return
        step_id = item.data(USER_ROLE)
        want_done = item.checkState() == Qt.CheckState.Checked
        target = next((s for s in proj.get('checklist', []) if s.get('id') == step_id), None)
        if target and bool(target.get('done')) != want_done:
            toggle_step(proj, step_id)
            self.owner.save_workspace()
            done, total = project_progress(proj)
            self.project_banner.setText(f'Active project: {proj["name"]} · {done} of {total} steps completed')
            self.refresh_projects()

    def add_project_step(self):
        proj = self.active_project()
        if not proj:
            return
        try:
            add_step(proj, self.new_step_input.text())
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.new_step_input.clear()
        self.owner.save_workspace()
        self.refresh_projects()
        self.render_current()

    def remove_project_step(self):
        proj = self.active_project()
        item = self.checklist_widget.currentItem()
        if not proj or not item:
            return
        if remove_step(proj, item.data(USER_ROLE)):
            self.owner.save_workspace()
            self.refresh_projects()
            self.render_current()

    def _schedule_notes_save(self):
        if not self._loading_project and self.active_project() is not None:
            self._notes_timer.start()

    def save_notes(self):
        proj = self.active_project()
        if not proj:
            return
        try:
            update_project_notes(proj, self.project_notes.toPlainText())
            self.owner.save_workspace()
        except ValueError as error:
            self.status.setText(str(error))

    def add_project_resource(self):
        proj = self.active_project()
        if not proj:
            return
        try:
            add_custom_resource(proj, self.res_label.text(), self.res_url.text(), self.res_note.text())
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.res_label.clear()
        self.res_url.clear()
        self.res_note.clear()
        self.owner.save_workspace()
        self.render_current()
        self.status.setText('Saved project resource link.')

    def open_selected_resource(self, list_widget):
        item = list_widget.currentItem()
        if not item:
            self.status.setText('Select a resource link first.')
            return
        url = valid_https_url(item.data(USER_ROLE))
        if not url:
            self.status.setText('Only valid https:// URLs can be opened.')
            return
        QDesktopServices.openUrl(QUrl(url))
        self.status.setText(f'Opened in browser: {url}')

    def copy_selected_resource_url(self, list_widget):
        item = list_widget.currentItem()
        if not item:
            return
        url = valid_https_url(item.data(USER_ROLE))
        if url:
            QApplication.clipboard().setText(url)
            self.status.setText('Copied resource URL to clipboard.')

    def copy_guide(self):
        markdown = format_guide_markdown(self.current_blueprint(), self.active_project())
        QApplication.clipboard().setText(markdown)
        self.status.setText('Copied project guide as Markdown.')

    def export_guide(self):
        bp = self.current_blueprint()
        proj = self.active_project()
        suggested = f'{(proj["name"] if proj else bp.id).lower().replace(" ", "-")}-guide.md'
        path, _ = QFileDialog.getSaveFileName(self, 'Export engineering guide', suggested, 'Markdown (*.md)')
        if not path:
            return
        try:
            write_new(path, format_guide_markdown(bp, proj), {'.md'})
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.status.setText(f'Exported guide to {path}')

    def send_prompt_to_chat(self, focus='kickoff'):
        prompt = build_engineering_prompt(
            self.current_blueprint(),
            project=self.active_project(),
            focus=focus,
            custom_question=self.custom_question.text() if hasattr(self, 'custom_question') else '',
        )
        if hasattr(self.owner, 'open_engineering_chat'):
            self.owner.open_engineering_chat(prompt)
        else:
            study = self.owner.ensure_study()
            study.mode.setCurrentText('Engineering assistant')
            study.input.setPlainText(prompt)
            self.owner.open_study()
        self.status.setText('Prepared Engineering Assistant prompt in Chat. Review before sending.')

    def cancel_work(self):
        if self.transport.reply is not None:
            self.transport.cancel()
        else:
            self._active_token = None
            self.generate_ai_btn.setEnabled(True)
            self.stop_ai_btn.setEnabled(False)

    def generate_ai_guide(self):
        if self.transport.reply is not None:
            self.status.setText('Still generating the current engineering guide…')
            return
        idea = self.ai_idea.toPlainText().strip()
        discipline = self.ai_discipline.currentText()
        constraints = self.ai_constraints.text().strip()
        try:
            prompt = build_custom_project_prompt(idea, discipline, constraints)
        except ValueError as error:
            self.status.setText(str(error))
            return

        study = self._study()
        config = getattr(study, 'config', None) if study is not None else None
        if config is None:
            self.status.setText('Connect an LLM provider first to generate custom engineering guides.')
            self.configure_connection()
            study = self._study()
            config = getattr(study, 'config', None) if study is not None else None
            if config is None:
                return

        turn = Conversation().prepare(prompt, 'Engineering assistant', help_action=None)
        try:
            turn, redacted = protect_turn(config, turn, self)
        except ValueError as error:
            self.status.setText(str(error))
            return

        if getattr(config, 'kind', 'cloud') == 'cloud':
            from .study_window import RequestPreview
            if RequestPreview(config, turn, self).exec() != QDialog.DialogCode.Accepted:
                self.status.setText('Request cancelled. Nothing was sent.')
                return

        self._last_ai_request = {'idea': idea, 'discipline': discipline, 'constraints': constraints}
        self._last_ai_markdown = ''
        self._last_ai_checklist = []
        self.save_ai_project_btn.setEnabled(False)
        self.copy_ai_btn.setEnabled(False)
        self.export_ai_btn.setEnabled(False)
        self.generate_ai_btn.setEnabled(False)
        self.stop_ai_btn.setEnabled(True)
        self.ai_output.setHtml(
            f'<p style="color:{tokens.GOLD_DEEP};">Generating tailored {html.escape(discipline)} guide…</p>'
        )
        note = ' (redacted local details)' if redacted else ''
        provider_name = urlsplit(getattr(config, 'base_url', '')).netloc or getattr(config, 'kind', 'LLM')
        self.status.setText(f'Generating {discipline} guide using {provider_name}{note}…')
        self._active_token = self.transport.send(config, turn)

    def _ai_succeeded(self, token, answer):
        if self._active_token is not None and token != self._active_token:
            return
        self._active_token = None
        self.generate_ai_btn.setEnabled(True)
        self.stop_ai_btn.setEnabled(False)
        self._last_ai_markdown = answer.strip()
        self._last_ai_checklist = parse_ai_checklist(self._last_ai_markdown)
        self.ai_output.setHtml(response_html(self._last_ai_markdown))
        has_output = bool(self._last_ai_markdown)
        self.save_ai_project_btn.setEnabled(has_output)
        self.copy_ai_btn.setEnabled(has_output)
        self.export_ai_btn.setEnabled(has_output)
        step_msg = f' Extracted {len(self._last_ai_checklist)} checklist items.' if self._last_ai_checklist else ''
        self.status.setText(f'Custom engineering guide ready.{step_msg}')

    def _ai_failed(self, token, message):
        if self._active_token is not None and token != self._active_token:
            return
        self._active_token = None
        self.generate_ai_btn.setEnabled(True)
        self.stop_ai_btn.setEnabled(False)
        self.status.setText(message)

    def _ai_cancelled(self, token):
        if self._active_token is not None and token != self._active_token:
            return
        self._active_token = None
        self.generate_ai_btn.setEnabled(True)
        self.stop_ai_btn.setEnabled(False)
        self.status.setText('Generation stopped.')

    def save_ai_project(self):
        if not self._last_ai_markdown:
            self.status.setText('Generate a project guide first.')
            return
        req = self._last_ai_request or {}
        idea = req.get('idea') or self.ai_idea.toPlainText().strip() or 'Custom Engineering Project'
        discipline = req.get('discipline') or self.ai_discipline.currentText()
        default_name = idea.splitlines()[0].strip()[:60] or f'{discipline} Project'
        name, ok = QInputDialog.getText(
            self,
            'Save AI engineering project',
            'Project name:',
            text=default_name,
        )
        if not ok or not name.strip():
            return
        try:
            project = create_custom_project(
                self.owner.workspace().data,
                name,
                idea,
                self._last_ai_markdown,
                checklist_items=self._last_ai_checklist,
                discipline=discipline,
            )
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.owner.save_workspace()
        self.current_project_id = project['id']
        self.refresh_projects()
        self.render_current()
        self.tabs.setCurrentIndex(2)
        self.status.setText(f'Saved AI project "{project["name"]}" ({len(project["checklist"])} checklist steps).')

    def copy_ai_guide(self):
        if not self._last_ai_markdown:
            return
        QApplication.clipboard().setText(self._last_ai_markdown)
        self.status.setText('Copied generated AI guide as Markdown.')

    def export_ai_guide(self):
        if not self._last_ai_markdown:
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Export AI engineering guide', 'custom-engineering-guide.md', 'Markdown (*.md)')
        if not path:
            return
        try:
            write_new(path, self._last_ai_markdown + '\n', {'.md'})
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.status.setText(f'Exported AI guide to {path}')

    def send_ai_builder_to_chat(self):
        try:
            prompt = build_custom_project_prompt(
                self.ai_idea.toPlainText(),
                self.ai_discipline.currentText(),
                self.ai_constraints.text(),
            )
        except ValueError as error:
            self.status.setText(str(error))
            return
        if hasattr(self.owner, 'open_engineering_chat'):
            self.owner.open_engineering_chat(prompt)
        else:
            study = self.owner.ensure_study()
            study.mode.setCurrentText('Engineering assistant')
            study.input.setPlainText(prompt)
            self.owner.open_study()
        self.status.setText('Prepared custom engineering prompt in Chat. Review before sending.')
