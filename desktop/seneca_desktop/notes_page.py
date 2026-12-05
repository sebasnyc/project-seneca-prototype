"""Local second-brain notebook, native graph and student-owned chronology."""
from datetime import datetime
from pathlib import Path
from string import Template
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import (QCheckBox,QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QLineEdit,QPlainTextEdit,QListWidget,QListWidgetItem,QSplitter,QWidget,QTabWidget,QInputDialog,QMessageBox,QFormLayout,QDialogButtonBox,QFileDialog,QToolButton,QMenu)
from .theme import PanelHeader, role, WORK_WINDOW
from .ui import themes
from .workspace_core import key
from .brain_core import new_note,update_note,note_links,resolve_link,backlinks,graph_nodes,graph_edges,add_relationship,timeline,stamp,drafts,link_index
from .constellation import Constellation
from .notebook_core import NoteIndex, add_vault, insert_asset, markdown_archive, note_path, read_vault
from .notebook_editor import NotebookEditor
from .profile import MAX_BYTES, ProfileError

WORKSPACE_STYLE = Template("""
QWidget#notebookPane { background: $surface; color: $ink; }
QWidget#notebookPane QLabel, QWidget#notebookPane QCheckBox { color: $muted; }
QWidget#notebookPane QLabel#notebookHeader { color: $accent; font-size: 19px; font-weight: 680; }
QWidget#notebookPane QLineEdit, QWidget#notebookPane QComboBox,
QWidget#notebookPane QListWidget, QWidget#notebookPane QPlainTextEdit,
QWidget#notebookPane QTextBrowser#conversation {
    background: $paper; color: $ink; border: 1px solid $border;
    selection-background-color: $selection; selection-color: $ink;
}
QWidget#notebookPane QComboBox QAbstractItemView {
    background: $raised; color: $ink; selection-background-color: $selection;
    selection-color: $ink; border: 1px solid $border;
}
QWidget#notebookPane QLineEdit, QWidget#notebookPane QPlainTextEdit { placeholder-text-color: $muted; }
QWidget#notebookPane QLineEdit#notebookTitle {
    border: 0; border-bottom: 1px solid $border; border-radius: 0;
    font-size: 22px; font-weight: 630; color: $accent;
}
QWidget#notebookPane QListWidget::item { padding: 6px 5px; color: $ink; }
QWidget#notebookPane QListWidget::item:hover, QWidget#notebookPane QListWidget::item:selected {
    background: $selection; color: $ink;
}
QWidget#notebookPane QLabel[role="status"] {
    color: $muted; background: $raised; border-left: 2px solid $accent; padding: 5px 8px;
}
QWidget#notebookPane QTabBar::base { border: 0; background: transparent; }
QWidget#notebookPane QTabWidget::pane { border: 0; background: $surface; }
QWidget#notebookPane QTabBar::tab {
    color: $muted; background: $surface; border-bottom: 2px solid transparent; padding: 7px 13px;
}
QWidget#notebookPane QTabBar::tab:selected {
    background: $raised; color: $accent; border-bottom: 2px solid $accent;
}
QWidget#notebookPane QPushButton, QWidget#notebookPane QToolButton {
    background: $raised; color: $ink; border: 1px solid $border; border-radius: 3px; padding: 5px 9px;
}
QWidget#notebookPane QPushButton[role="primary"] { border-color: $accent; color: $accent; }
QWidget#notebookPane QPushButton:hover, QWidget#notebookPane QToolButton:hover { background: $selection; }
QWidget#notebookPane QPushButton:disabled { color: $muted; border-color: $border; background: $surface; }
QWidget#notebookPane QPushButton:focus, QWidget#notebookPane QLineEdit:focus,
QWidget#notebookPane QComboBox:focus, QWidget#notebookPane QListWidget:focus { border-color: $link; }
""")



class NotesPane(QWidget):
    def __init__(self, owner, *, embedded=True):
        super().__init__();self.owner=owner;self.embedded=embedded;self.loading=False;self.current=None;self.resume_note=(owner.profile.data.get('last_brain_note') if owner.profile else None) or owner.workspace().data.get('brain_editor_draft',{}).get('note');self.trash=None;self.board_window=None
        self.setObjectName('notebookPane')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.index = NoteIndex()
        self.open_epochs = {}
        self.note_history = []
        self.history_cursor = -1
        self.replaying_history = False
        self.graph_positions = {}
        self.map_geometry = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 8)
        layout.setSpacing(8)
        row = QHBoxLayout()
        heading = QLabel('Second Brain')
        heading.setObjectName('notebookHeader')
        row.addWidget(heading)
        row.addStretch(1)
        switcher = self.button(row, 'Open note…', self.quick_switch)
        switcher.setToolTip('Find a note by title or path (' + QKeySequence(QKeySequence.StandardKey.Open).toString(QKeySequence.SequenceFormat.NativeText) + ')')
        self.scope = QComboBox()
        self.scope.setAccessibleName('Filter notes and graph by class')
        self.scope.addItem('All classes', None)
        for subject in owner.workspace().data['subjects']:
            self.scope.addItem(subject['name'], subject['id'])
        self.scope.currentIndexChanged.connect(self.change_scope)
        row.addWidget(self.scope)
        layout.addLayout(row)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.tabBar().setDrawBase(False)
        layout.addWidget(self.tabs, 1)
        self.build_notes()
        self.build_boards()
        self.build_map()
        self.build_timeline()
        self.apply_theme()
        self.status = role(QLabel('Create a note or import a Markdown vault.'), 'status')
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(600)
        self.timer.timeout.connect(self.save)
        self.search_timer = QTimer(self)
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(120)
        self.search_timer.timeout.connect(self.refresh_list)
        self.search.textChanged.connect(lambda: self.search_timer.start())
        if self.owner.profile:
            self.owner.profile.changed.connect(self.profile_saved)
        self.tabs.currentChanged.connect(self.tab_changed)
        for shortcut, action in ((QKeySequence.StandardKey.Save, self.save),
                                 (QKeySequence.StandardKey.Open, self.quick_switch),
                                 (QKeySequence('Alt+Left'), lambda: self.step_history(-1)),
                                 (QKeySequence('Alt+Right'), lambda: self.step_history(1))):
            QShortcut(shortcut, self, activated=action, context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.refresh_list(select_id=self.resume_note, save_current=False)
        for label in self.findChildren(QLabel):
            label.setWordWrap(True)

    def apply_theme(self, name=None):
        colors = themes.notebook_colors(name)
        self.setStyleSheet(WORKSPACE_STYLE.substitute(colors))
        self.body.apply_theme(colors)
        self.map.apply_theme(colors)

    def tab_changed(self, index):
        self.save()
        self.refresh_views(focus_note=self.current if self.tabs.tabText(index)=='Graph' else None)

    @property
    def data(self):return self.owner.workspace().data
    def button(self,row,name,action):
        b=QPushButton(name);b.clicked.connect(action);row.addWidget(b);return b
    def page(self,name):
        w=QWidget();layout=QVBoxLayout(w);self.tabs.addTab(w,name);return layout
    def menu_button(self,layout,name,actions):
        control=QToolButton()
        control.setText(name)
        control.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu=QMenu(control)
        for label,action in actions:
            menu.addAction(label,action)
        control.setMenu(menu)
        layout.addWidget(control)
        return control

    def build_notes(self):
        layout=self.page('Notes')
        split=QSplitter()
        layout.addWidget(split,1)
        library=QWidget()
        ll=QVBoxLayout(library)
        ll.setContentsMargins(0,0,6,0)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Search notes or #tags')
        self.search.setAccessibleName('Search Markdown notes')
        ll.addWidget(self.search)
        self.folder_filter = QComboBox()
        self.folder_filter.setAccessibleName('Filter by folder')
        self.folder_filter.currentIndexChanged.connect(self.refresh_list)
        ll.addWidget(self.folder_filter)
        self.library_count = QLabel()
        self.library_count.setObjectName('notebookCount')
        ll.addWidget(self.library_count)
        self.list = QListWidget()
        self.list.setAccessibleName('Notes in the selected folder')
        self.list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.currentItemChanged.connect(self.pick_note)
        ll.addWidget(self.list, 1)
        role(self.button(ll, 'New note', self.create_note), 'primary')
        self.button(ll, 'Ask your notes', lambda: self.owner.open_learning('ask', self.scope.currentData()))
        self.menu_button(ll, 'Library actions', [
            ('Import Markdown files…', self.import_markdown),
            ('Import Obsidian vault…', self.import_vault),
            ('Import BibTeX / RIS citations…', self.import_citations),
            ('Export Markdown ZIP…', self.export_vault),
            ('Encrypted sync…', lambda: self.owner.open_pilot(page=3)),
            ('Capture inbox', lambda: self.owner.open_learning('inbox', self.scope.currentData())),
            ('Copy course notes', self.bring_course),
        ])
        split.addWidget(library)
        editor = QWidget()
        rr = QVBoxLayout(editor)
        rr.setContentsMargins(6, 0, 2, 0)
        header = QHBoxLayout()
        self.note_back = self.button(header, '←', lambda: self.step_history(-1))
        self.note_back.setAccessibleName('Previous note (Alt+Left)')
        self.note_back.setToolTip('Previous note (Alt+Left)')
        self.note_forward = self.button(header, '→', lambda: self.step_history(1))
        self.note_forward.setAccessibleName('Next note (Alt+Right)')
        self.note_forward.setToolTip('Next note (Alt+Right)')
        self.title = QLineEdit()
        self.title.setObjectName('notebookTitle')
        self.title.setPlaceholderText('Note title')
        self.title.setAccessibleName('Note title')
        self.title.setMaxLength(120)
        header.addWidget(self.title, 1)
        local_graph = self.button(header, 'Local graph', self.open_note_graph)
        local_graph.setToolTip('Show the notes directly connected to this one')
        rr.addLayout(header)
        metadata = QHBoxLayout()
        self.folder = QLineEdit()
        self.folder.setPlaceholderText('Folder path')
        self.folder.setAccessibleName('Note folder path')
        self.folder.setMaxLength(480)
        metadata.addWidget(self.folder, 1)
        self.tags = QLineEdit()
        self.tags.setAccessibleName('Tags')
        self.tags.setPlaceholderText('Tags, separated by commas')
        self.tags.setMaxLength(1000)
        metadata.addWidget(self.tags, 1)
        self.preview_toggle = self.button(metadata, 'Live preview', self.toggle_preview)
        self.preview_toggle.setToolTip('Switch between formatted Markdown and raw Markdown')
        rr.addLayout(metadata)
        self.body = NotebookEditor()
        self.body.followLink.connect(self.follow_wiki)
        self.body.imagePaste.connect(self.paste_image)
        self.body.status.connect(lambda value: self.status.setText(value))
        self.body.lateEdit.connect(self.save_late_edit)
        rr.addWidget(self.body, 1)
        self.image_preview = QLabel()
        self.image_preview.setAccessibleName('Saved capture image')
        self.image_preview.setMaximumHeight(150)
        self.image_preview.hide()
        rr.addWidget(self.image_preview)
        self.open_image = QPushButton('View full image')
        self.open_image.clicked.connect(self.view_image)
        self.open_image.hide()
        rr.addWidget(self.open_image)
        for widget in (self.title, self.folder, self.tags):
            widget.textEdited.connect(self.schedule_save)
        self.body.textChanged.connect(self.schedule_save)
        actions=QHBoxLayout()
        self.note_buttons=[
            self.button(actions,'Link note…',self.link_note),self.button(actions,'Ask tutor',self.ask),
            self.button(actions,'Practice…',self.practice_note), local_graph,
        ]
        self.note_menu=self.menu_button(actions,'Note actions',[
            ('Save now',self.save),('Capture selected text',self.capture_selection),
            ('Keep AI interpretation',self.attach_ai),('Evidence passages',self.interpretation_sources),
            ('Original and saved versions',self.history),('Export Markdown',self.export_markdown),
            ('Delete note',self.delete_note),('Undo deletion',self.undo_delete),
        ])
        rr.addLayout(actions)
        split.addWidget(editor)
        self.details = QTabWidget()
        self.details.setDocumentMode(True)
        self.details.tabBar().setDrawBase(False)
        self.details.setMinimumWidth(172)
        self.links = QListWidget()
        self.links.setAccessibleName('Links and backlinks for this note')
        self.links.itemActivated.connect(self.follow_link)
        self.details.addTab(self.links, 'Links')
        self.sources = QListWidget()
        self.sources.itemChanged.connect(self.sources_changed)
        self.details.addTab(self.sources, 'Sources')
        from .conversation_view import ConversationView
        self.ai = ConversationView(dark=True)
        self.details.addTab(self.ai, 'AI')
        split.addWidget(self.details)
        split.setStretchFactor(1, 1)
        split.setSizes([205, 600, 215])
        split.setCollapsible(1, False)

    def profile_saved(self, message):
        if self.status.text() == 'Saving locally…':
            self.status.setText('Saved locally' if message.startswith('Saved on this') else message)

    def toggle_preview(self):
        self.preview_toggle.setText('Live preview' if self.body.toggle_preview() else 'Markdown')

    def import_citations(self):
        note = self.active_note()
        if not note:
            self.status.setText('Open or create a note first before importing citations.')
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            'Import BibTeX or RIS Citations',
            '',
            'Citation files (*.bib *.ris *.txt);;All files (*)',
        )
        if not path:
            raw, ok = QInputDialog.getMultiLineText(
                self,
                'Paste BibTeX or RIS',
                'Paste one or more BibTeX (@article{...}) or RIS (TY  - ...) entries:',
            )
            if not ok or not raw.strip():
                return
            source = raw
        else:
            source = Path(path).read_text(encoding='utf-8', errors='replace')
        from .citations_bib import format_citation_ref, parse_bibtex, parse_ris
        entries = parse_bibtex(source)
        if not entries:
            entries = parse_ris(source)
        if not entries:
            self.status.setText('No valid BibTeX or RIS citations found.')
            return
        refs = '\n'.join(format_citation_ref(e) for e in entries)
        inline = ' '.join(format_citation_ref(e, style='inline') for e in entries)
        current = self.body.toPlainText().rstrip()
        addition = f'{inline}\n\n## References\n{refs}' if '## References' not in current else f'{inline}\n{refs}'
        updated = (current + '\n\n' + addition).lstrip()
        if len(updated) > 500000:
            self.status.setText('Note is too large to append citations.')
            return
        self.body.setPlainText(updated)
        self.save()
        self.status.setText(f'Imported {len(entries)} citation(s).')

    def follow_wiki(self, title):
        note = self.active_note()
        notes = self.data.get('brain_notes', [])
        result = resolve_link(notes, title, note.get('subject'), folder=note.get('folder', '')) if note else None
        if result:
            self.open_note(result['id'])
        else:
            self.status.setText('No unique note matches ' + title + '.')

    def paste_image(self, raw, start, end):
        note = self.active_note()
        if not note:
            return
        assets = dict(self.data.get('brain_assets', {}))
        try:
            reference = insert_asset(assets, raw)
            identity = reference.partition(':')[2]
            markup = f'![Pasted image]({reference})'
            if len(self.body.toPlainText()) + len(markup) > 500000:
                raise ValueError('There is no room for this image in the note.')
            if len(assets) != len(self.data.get('brain_assets', {})):
                self.check_library_size(self.data.get('brain_notes', []), assets, len(markup)*3)
            if not self.body.insert_text(start, end, markup, identity, assets[identity]):
                raise ValueError('The selection moved. Paste the image again.')
            self.data['brain_assets'] = assets
            self.body.assets = assets
            self.save()
        except ValueError as error:
            self.status.setText(str(error))

    def save_late_edit(self, epoch, body):
        # A WebChannel update can arrive just after the user selects another note.
        old = self.open_epochs.get(epoch)
        if not old or old[1]['body'] == body:
            return
        if old[0] == self.current and self.body.toPlainText() in (old[1]['body'], body):
            if self.body.toPlainText() != body:
                self.body.setPlainText(body)
            return
        note = next((n for n in self.data.get('brain_notes', []) if n['id']==old[0]), None)
        if note and note['body'] != body:
            active = drafts(self.data).get(note['id'])
            if active and active['body'] not in (old[1]['body'], body):
                self.status.setText('A late edit arrived while another draft was open. Review both drafts before saving.')
                try:
                    title = note['title'][:99] + ' (draft ' + key()[:7] + ')'
                    recovered = new_note(self.data, title, subject=note.get('subject'), folder=note.get('folder', ''))
                    drafts(self.data)[recovered['id']] = {**old[1], 'title':title, 'body':body}
                except ValueError:
                    return
            else:
                drafts(self.data)[note['id']] = {**old[1], 'body':body}
            self.owner.save_workspace()

    def active_note(self):
        return next((n for n in self.data.get('brain_notes',[]) if n['id']==self.current),None)

    def schedule_save(self,*_):
        if self.loading or not self.current:
            return
        if len(self.body.toPlainText())>500000:
            self.body.undo()
            self.status.setText('This draft exceeded the 500,000-character limit.')
            return
        self.timer.start()

    def save(self):
        if self.loading or not self.current:
            return True
        self.timer.stop()
        note=self.active_note()
        if note is None:
            return True
        saved=drafts(self.data)
        fields={'title':self.title.text(),'body':self.body.toPlainText(),'tags':self.tags.text(),'folder':self.folder.text()}
        try:
            changed=update_note(self.data,note,fields['title'],fields['body'],
                                [v.strip() for v in fields['tags'].split(',') if v.strip()], folder=fields['folder'])
        except ValueError as error:
            if saved.get(note['id'])!=fields:
                saved[note['id']]=fields
                self.owner.save_workspace()
            self.status.setText(f'{error} Your unfinished draft is saved.')
            return False
        removed=saved.pop(note['id'],None)
        if changed or removed is not None:
            self.owner.save_workspace()
            self.status.setText('Saving locally…' if self.owner.profile else 'Saved for this session')
            self.refresh_folders()
            self.render_details(note)
            self.body.update_catalog(self.data.get('brain_notes', []), note.get('subject'), note['id'])
            for i in range(self.list.count()):
                item=self.list.item(i)
                if item.data(Qt.ItemDataRole.UserRole)==note['id']:
                    item.setText(note['title'] + ('  ·  ' + note['folder'] if note.get('folder') else ''))
                    break
        return True

    def refresh_list(self,*_,select_id=None,save_current=True):
        if save_current:
            self.save()
        previous=select_id or self.current
        subject=self.scope.currentData()
        self.loading = True
        self.list.clear()
        self.refresh_folders()
        self.index.refresh(self.data)
        results = self.index.search(self.search.text(), subject, self.folder_filter.currentData())
        for note in results:
            folder = note.get('folder', '')
            item = QListWidgetItem(note['title'] + ('  ·  ' + folder if folder else ''))
            item.setData(Qt.ItemDataRole.UserRole, note['id'])
            item.setToolTip(note['title'] + ('\n' + folder if folder else ''))
            self.list.addItem(item)
            if note['id'] == previous:
                self.list.setCurrentItem(item)
        count = len(results)
        self.library_count.setText(f'{count:,} ' + ('note' if count == 1 else 'notes'))
        if self.list.currentItem() is None and self.list.count():
            self.list.setCurrentRow(0)
        self.loading=False
        self.load_current()

    def refresh_folders(self):
        previous = self.folder_filter.currentData()
        folders = set()
        for note in self.data.get('brain_notes', []):
            if self.scope.currentData() not in (None, note.get('subject')):
                continue
            locations = note.get('folder', '').split('/')
            folders.update('/'.join(locations[:i]) for i in range(1, len(locations)+1) if locations[i-1])
        self.folder_filter.blockSignals(True)
        self.folder_filter.clear()
        self.folder_filter.addItem('All folders', None)
        for folder in sorted(folders, key=str.casefold):
            self.folder_filter.addItem('  ' * folder.count('/') + folder.split('/')[-1], folder)
        self.folder_filter.setCurrentIndex(max(0, self.folder_filter.findData(previous)))
        self.folder_filter.blockSignals(False)

    def pick_note(self,*_):
        if not self.loading:
            self.save()
            self.load_current()

    def load_current(self):
        self.timer.stop()
        item=self.list.currentItem()
        previous=self.current
        self.current=item.data(Qt.ItemDataRole.UserRole) if item else None
        note=self.active_note()
        self.loading=True
        draft=drafts(self.data).get(self.current,{}) if note else {}
        title=draft.get('title',note['title']) if note else ''
        body=draft.get('body',note['body']) if note else ''
        tags=draft.get('tags',', '.join(note.get('tags',[]))) if note else ''
        folder = draft.get('folder',note.get('folder','')) if note else ''
        assets = self.data.get('brain_assets', {})
        old_body = self.body.toPlainText()
        reload_editor = (previous != self.current or old_body != body
                         or self.body.assets != assets or self.body.isEnabled() != bool(note))
        if reload_editor and previous:
            self.open_epochs[self.body.epoch] = (previous, {
                'title':self.title.text(), 'body':old_body,
                'tags':self.tags.text(), 'folder':self.folder.text()})
            self.open_epochs = dict(list(self.open_epochs.items())[-12:])
        for field,value in ((self.title,title),(self.tags,tags),(self.folder,folder)):
            if field.text()!=value:
                field.setText(value)
        self.body.update_catalog(self.data.get('brain_notes', []), note.get('subject') if note else None, self.current)
        if reload_editor:
            self.body.load_note(body, assets, bool(note))
        from .capture_strip import decode_capture_image
        self.note_image = decode_capture_image(note['capture_image']) if note and note.get('capture_image') else None
        has_image = self.note_image is not None and not self.note_image.isNull()
        self.image_preview.clear()
        if has_image:
            thumbnail = self.note_image.scaled(540, 145, Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation)
            self.image_preview.setPixmap(thumbnail)
        self.image_preview.setVisible(has_image)
        self.open_image.setVisible(has_image)
        for widget in (self.title,self.body,self.tags,self.folder,self.preview_toggle,*self.note_buttons):
            widget.setEnabled(note is not None)
        self.sources.clear()
        for source in self.data['documents']:
            chosen=note and source['id'] in note.get('source_ids',[])
            if not chosen and note and note.get('subject') and source.get('subject') not in (None,note['subject']):
                continue
            row=QListWidgetItem(source['name'])
            row.setData(Qt.ItemDataRole.UserRole,source['id'])
            row.setCheckState(Qt.CheckState.Checked if chosen else Qt.CheckState.Unchecked)
            self.sources.addItem(row)
        self.render_details(note)
        if self.current!=previous and self.owner.profile and self.current:
            self.owner.profile.put('last_brain_note',self.current)
        if previous!=self.current:
            self.status.setText('Unfinished draft' if draft else 'Saved locally' if note else 'Create a note to start.')
        self.loading=False
        self.record_note_visit()

    def view_image(self):
        dialog = QDialog(self)
        dialog.setWindowTitle('Saved capture')
        from PySide6.QtWidgets import QScrollArea
        layout = QVBoxLayout(dialog)
        scroll = QScrollArea()
        view = QLabel()
        view.setPixmap(self.note_image)
        scroll.setWidget(view)
        layout.addWidget(scroll, 1)
        self.button(layout, 'Close', dialog.accept)
        dialog.resize(750, 570)
        dialog.exec()

    def add_note_link_item(self,label,target):
        item=QListWidgetItem(label)
        item.setData(Qt.ItemDataRole.UserRole,target)
        self.links.addItem(item)

    def render_details(self,note):
        self.links.clear()
        self.ai.clear()
        if not note:
            return
        notes=self.data.get('brain_notes',[])
        index=link_index(notes)
        listed=set()
        for title in note_links(note['body']):
            target=resolve_link(notes,title,note.get('subject'),index=index,folder=note.get('folder',''))
            if target and target['id']!=note['id']:
                listed.add(target['id'])
                self.add_note_link_item('→ '+target['title'],target['id'])
            elif not target:
                self.add_note_link_item('Unresolved · '+title,None)
        for other in backlinks(self.data,note['id'],index):
            self.add_note_link_item('← '+other['title'],other['id'])
            listed.add(other['id'])
        for edge in self.data.get('knowledge_links',[]):
            if note['id'] not in (edge['from_id'],edge['to_id']):
                continue
            identity=edge['to_id'] if edge['from_id']==note['id'] else edge['from_id']
            target=next((n for n in notes if n['id']==identity),None)
            if target and identity not in listed:
                listed.add(identity)
                self.add_note_link_item('Linked · '+target['title'],identity)
        for interpretation in note.get('interpretations',[]):
            self.ai.append_message('AI INTERPRETATION · '+interpretation['when'],interpretation['body'],formatted=True)

    def open_note(self,identity):
        self.save()
        note=next((n for n in self.data.get('brain_notes',[]) if n['id']==identity),None)
        if note is None:
            self.status.setText('This note is no longer available.')
            return
        self.refresh_scope(note.get('subject'))
        self.scope.blockSignals(True)
        self.scope.setCurrentIndex(max(0,self.scope.findData(note.get('subject'))))
        self.scope.blockSignals(False)
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.folder_filter.blockSignals(True)
        self.folder_filter.setCurrentIndex(0)
        self.folder_filter.blockSignals(False)
        self.refresh_list(select_id=identity,save_current=False)
        self.tabs.setCurrentIndex(0)

    def quick_switch(self):
        self.save()
        notes = sorted(self.data.get('brain_notes', []), key=lambda note: note['title'].casefold())
        courses = {course['id']: course['name'] for course in self.data['subjects']}
        rows = []
        for note in notes:
            title = note['title']
            folder = note.get('folder', '')
            course = courses.get(note.get('subject'), 'Unfiled')
            location = f'{folder} · {course}' if folder else course
            rows.append((note['id'], title, location, f'{title} {location} {note_path(note)}'.casefold()))

        dialog = QDialog(self)
        dialog.setWindowTitle('Open note')
        dialog.resize(570, 360)
        layout = QVBoxLayout(dialog)
        query = QLineEdit(placeholderText='Find a note by title, folder or class')
        query.setAccessibleName(query.placeholderText())
        layout.addWidget(query)
        results = QListWidget()
        results.setAccessibleName('Matching notes')
        results.setTextElideMode(Qt.TextElideMode.ElideRight)
        layout.addWidget(results, 1)
        empty = QLabel('No matching notes.')
        layout.addWidget(empty)
        open_button = self.button(layout, 'Open note', dialog.accept)

        def search(text):
            terms = text.casefold().split()
            results.clear()
            matches = (row for row in rows if all(term in row[3] for term in terms))
            for identity, title, location, _ in matches:
                item = QListWidgetItem(f'{title}  ·  {location}')
                item.setData(Qt.ItemDataRole.UserRole, identity)
                item.setToolTip(item.text())
                results.addItem(item)
                if results.count() == 100:
                    break
            results.setCurrentRow(0)
            empty.setVisible(not results.count())
            open_button.setEnabled(bool(results.count()))

        query.textChanged.connect(search)
        query.returnPressed.connect(open_button.click)
        results.itemActivated.connect(dialog.accept)
        QShortcut(QKeySequence('Down'), query, activated=results.setFocus, context=Qt.ShortcutContext.WidgetShortcut)
        search('')
        query.setFocus()
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        selected = results.currentItem()
        identity = selected.data(Qt.ItemDataRole.UserRole) if accepted and selected else None
        dialog.deleteLater()
        if identity:
            self.open_note(identity)

    def record_note_visit(self):
        if self.current and not self.replaying_history:
            last = self.note_history[self.history_cursor] if self.note_history else None
            if self.current != last:
                self.note_history = (self.note_history[:self.history_cursor + 1] + [self.current])[-100:]
                self.history_cursor = len(self.note_history) - 1
        self.note_back.setEnabled(self.history_cursor > 0)
        self.note_forward.setEnabled(self.history_cursor + 1 < len(self.note_history))

    def step_history(self, direction):
        available = {note['id'] for note in self.data.get('brain_notes', [])}
        cursor = self.history_cursor + direction
        while 0 <= cursor < len(self.note_history):
            identity = self.note_history[cursor]
            if identity in available:
                self.history_cursor = cursor
                self.replaying_history = True
                try:
                    self.open_note(identity)
                finally:
                    self.replaying_history = False
                return
            cursor += direction

    def open_note_graph(self):
        if not self.active_note():
            return
        self.tabs.setCurrentIndex(2)
        self.map_depth.setCurrentIndex(1)
        self.select_map_node(self.current)
        self.map.fit_nodes()
        self.map.setFocus()

    def follow_link(self,item):
        identity=item.data(Qt.ItemDataRole.UserRole)
        if identity:
            self.open_note(identity)
        else:
            self.status.setText('Choose an existing note with Link note, or create a note with the exact title.')

    def link_note(self):
        note=self.active_note()
        if not note or not self.save():
            return
        notes=[item for item in self.data.get('brain_notes',[]) if item['id']!=note['id']]
        if not notes:
            self.status.setText('Create another note before linking.')
            return
        courses={course['id']:course['name'] for course in self.data['subjects']}
        labels=[f"{i+1}. {item['title']} · {courses.get(item.get('subject'),'Unfiled')}" for i,item in enumerate(notes)]
        value,ok=QInputDialog.getItem(self,'Link notes','Choose the other note',labels,editable=False)
        if ok:
            other = notes[labels.index(value)]
            path = note_path(other)
            resolved = resolve_link(notes, path, note.get('subject'), folder=note.get('folder', ''))
            if not resolved or resolved['id'] != other['id'] or any(c in path for c in '[]|#'):
                self.status.setText('Give that note a unique title or folder before linking it.')
                return
            cursor = self.body.textCursor()
            offset = cursor.selectionEnd()
            earlier = self.body.toPlainText()
            leading = ' ' if earlier and offset else ''
            if self.body.insert_text(offset, offset, f'{leading}[[{path}]]') and self.save():
                self.details.setCurrentWidget(self.links)
                self.status.setText('Linked to ' + other['title'])

    def practice_note(self):
        if not self.save():
            return
        note=next((n for n in self.data.get('brain_notes',[]) if n['id']==self.current),None)
        if not note or not note['body'].strip():
            self.status.setText('Write a note before turning it into practice.')
            return
        self.owner.open_workspace()
        workspace=self.owner.workspace_view
        workspace.tabs.setCurrentIndex(3)
        workspace.generate_practice(note_id=note['id'],selection=(note.get('subject'),note.get('topic')))
    def change_scope(self,*_):self.refresh_list();self.refresh_views()
    def create_note(self):
        self.save()
        title,ok=QInputDialog.getText(self,'New connected note','Title · unique within this course')
        if not ok:return
        try:n=new_note(self.data,title,subject=self.scope.currentData(),folder=self.folder_filter.currentData() or '');self.owner.save_workspace();self.open_note(n['id'])
        except ValueError as e:self.status.setText(str(e))
    def bring_course(self):
        subject=self.scope.currentData()
        if not subject:self.status.setText('Choose a course first.');return
        s=self.owner.workspace().subject(subject);rows=[(s['name'],s.get('notes',''),None)]+[(t['name'],t.get('notes',''),t['id']) for t in s['topics'] if t.get('notes')]
        choices=[name for name,body,_ in rows if body.strip()];mapping=[r for r in rows if r[1].strip()]
        if not choices:self.status.setText('This course has no existing notes to copy.');return
        value,ok=QInputDialog.getItem(self,'Copy existing course notes','Original course notes are kept unchanged',choices,editable=False)
        if not ok:return
        title,body,topic=mapping[choices.index(value)]
        try:n=new_note(self.data,title+' notes',body,subject,topic,origin='import');self.owner.save_workspace();self.open_note(n['id'])
        except ValueError as e:self.status.setText(str(e))
    def import_markdown(self):
        files, _ = QFileDialog.getOpenFileNames(self, 'Choose Markdown notes', '', 'Markdown (*.md *.markdown *.txt)')
        if files:
            from collections import defaultdict
            by_folder = defaultdict(list)
            for name in files:
                path = Path(name)
                by_folder[path.parent].append(path)
            self.import_library(by_folder.items())

    def import_vault(self):
        path = QFileDialog.getExistingDirectory(self, 'Choose an Obsidian vault folder')
        if path:
            self.import_library([(Path(path), None)])

    def check_library_size(self, records, assets, overhead=0):
        import json
        workspace = {**self.data, 'brain_notes': records, 'brain_assets': assets}
        other = self.owner.profile.data if self.owner.profile else {}
        size = len(json.dumps({'schema':2, 'data':{**other,'workspace':workspace}}, ensure_ascii=False).encode())
        if size + overhead > MAX_BYTES:
            raise ValueError('This would exceed the protected profile size. Your existing notes were kept.')

    def import_library(self, selections):
        self.save()
        data = {**self.data, 'brain_notes':list(self.data.get('brain_notes', []))}
        original_count = len(data['brain_notes'])
        try:
            for root, paths in selections:
                entries, images = read_vault(root, paths)
                records, assets = add_vault(data, entries, images, self.scope.currentData())
                data['brain_notes'].extend(records)
                data['brain_assets'] = assets
            self.check_library_size(data['brain_notes'], data['brain_assets'])
            count = len(data['brain_notes']) - original_count
            if QMessageBox.question(self, 'Import Markdown', f'Add {count:,} notes with their folder paths and supported images? Existing notes will be kept.') != QMessageBox.StandardButton.Yes:
                return
            profile = self.owner.profile
            if profile:
                profile.file.save({**profile.data, 'workspace':data})
            self.data.update(brain_notes=data['brain_notes'], brain_assets=data['brain_assets'])
            self.owner.save_workspace()
            self.open_note(data['brain_notes'][original_count]['id'])
            self.status.setText(f'Imported {count:,} notes.')
        except (OSError, ValueError, ProfileError) as error:
            self.status.setText(str(error))

    def export_vault(self):
        self.save()
        path, _ = QFileDialog.getSaveFileName(self, 'Export notebook', 'Seneca-notes.zip', 'ZIP (*.zip)')
        if not path:
            return
        from .exchange_files import write_new_bytes
        try:
            write_new_bytes(path, markdown_archive(self.data), {'.zip'}, MAX_BYTES)
            self.status.setText('Saved the Markdown ZIP. It includes note text, folders, explicit tags, drafts and attachments.')
        except (OSError, ValueError) as error:
            self.status.setText(str(error))

    def sources_changed(self,changed):
        if self.loading or not self.current:return
        n=next(n for n in self.data['brain_notes'] if n['id']==self.current);ids=[self.sources.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.sources.count()) if self.sources.item(i).checkState()==Qt.CheckState.Checked and any(d['id']==self.sources.item(i).data(Qt.ItemDataRole.UserRole) for d in self.data['documents'])]
        if len(ids)>20:
            self.sources.blockSignals(True)
            changed.setCheckState(Qt.CheckState.Unchecked)
            self.sources.blockSignals(False)
            self.status.setText('Attach up to 20 sources.')
            return
        n['source_ids']=ids;self.owner.save_workspace()
    def ask(self):
        if not self.current or not self.save():return
        value=self.body.textCursor().selectedText().replace('\u2029','\n') or self.body.toPlainText();study=self.owner.ensure_study()
        if study.conversation.pending or study.focus.clock.started is not None:self.status.setText('Pause focus or stop the response before changing note context.');return
        if len(value)>7000:self.status.setText('Select up to 7,000 characters for a question. Nothing was sent.');return
        note=next(n for n in self.data['brain_notes'] if n['id']==self.current)
        from .document_core import note_source_draft
        addition = note_source_draft(note, value)
        if getattr(study,'brain_note_id',None)!=note['id']:
            previous=next((r for r in study.library.records if r['state'].get('brain_note_id')==note['id']),None)
            if previous:study.switch_chat(previous['id'])
            else:
                study.new_chat();study.brain_note_id=note['id'];study.subject_id=note.get('subject');study.topic_id=note.get('topic');study.library.rename(study.library.active,('Note · '+note['title'])[:80]);study.refresh_history()
        draft=study.input.toPlainText()
        if len(draft+'\n\n'+addition)>8000:self.status.setText('Shorten the existing note question first. Its draft is still saved.');return
        study.source_ids=[v for v in note.get('source_ids',[]) if any(d['id']==v for d in self.data['documents'])];study.input.setPlainText(draft+'\n\n'+addition if draft else addition);study.persist();(self.owner.open_study if self.embedded else self.owner.open_quick_chat)();self.status.setText('Opened this note’s unsent conversation. Other chats and drafts stay saved; cloud sends still require review.')
    def capture_selection(self):
        value=self.body.textCursor().selectedText().replace('\u2029','\n').strip()
        self.owner.open_learning('inbox')
        if value and not self.owner.learning.capture.toPlainText().strip():
            self.owner.learning.capture.setPlainText(value)
            self.owner.learning.capture_source.setText('Second Brain · '+self.title.text())

    def interpretation_sources(self):
        note=next((n for n in self.data.get('brain_notes',[]) if n['id']==self.current),None)
        if not note:return
        from .document_core import Excerpt
        from .document_window import SourceWindow
        rows=[(a.get('label','Tutor response'),[Excerpt(**e) for e in a['sources']],a['body'])
              for a in note.get('interpretations',[]) if a.get('sources')]
        if not rows:
            self.status.setText('This note has no interpretation with saved evidence passages.');return
        self.interpretation_view=SourceWindow(rows[-1][1],rows[-1][2],self,rows)
        self.interpretation_view.show()

    def attach_ai(self):
        if not self.current or not self.save():return
        study=self.owner.ensure_study();answer=next((m['content'] for m in reversed(study.conversation.messages) if m['role']=='assistant'),'')
        if not answer:self.status.setText('Choose a completed tutor response first.');return
        n=next(n for n in self.data['brain_notes'] if n['id']==self.current)
        if len(answer)>40000 or len(n.get('interpretations',[]))>=20:self.status.setText('This note supports up to 20 interpretations of 40,000 characters.');return
        dialog=QDialog(self);dialog.setWindowTitle('Keep tutor interpretation separately?');dialog.resize(650,500);layout=QVBoxLayout(dialog);view=QPlainTextEdit();view.setReadOnly(True);view.setPlainText(answer);layout.addWidget(view);buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addWidget(buttons)
        if dialog.exec()==QDialog.DialogCode.Accepted:n.setdefault('interpretations',[]).append({'id':key(),'body':answer,'when':stamp(),'chat':study.library.active,'label':'Tutor response · attached by you'});self.owner.save_workspace();self.render_details(n)
    def history(self):
        if not self.current:return
        n=next(n for n in self.data['brain_notes'] if n['id']==self.current);d=QDialog(self);d.setWindowTitle('Original and recent saved versions');d.resize(700,650);layout=QVBoxLayout(d);view=QPlainTextEdit();view.setReadOnly(True);view.setPlainText('\n\n'.join(v['when']+' · '+v['title']+'\n'+v['body'] for v in [n['original']]+n.get('revisions',[])));layout.addWidget(view);d.exec()
    def export_markdown(self):
        if not self.current or not self.save():return
        path,_=QFileDialog.getSaveFileName(self,'Save a new Markdown note','Seneca-note.md','Markdown (*.md)')
        if not path:return
        from .exchange_files import write_new
        try:write_new(path,'# '+self.title.text()+'\n\n'+self.body.toPlainText(),{'.md'});self.status.setText('New Markdown file saved. AI interpretations were excluded.')
        except (OSError,ValueError) as e:self.status.setText(str(e))
    def delete_note(self):
        if not self.current or not self.save():return
        if QMessageBox.question(self,'Delete this note?','Remove this note, its versions and attached interpretations? Other notes and sources remain. Undo is available until the next deletion or exit.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        from copy import deepcopy
        self.trash=(deepcopy(next(n for n in self.data['brain_notes'] if n['id']==self.current)),[e for e in self.data.get('knowledge_links',[]) if self.current in (e['from_id'],e['to_id'])]);self.data['brain_notes']=[n for n in self.data['brain_notes'] if n['id']!=self.current];self.data['knowledge_links']=[e for e in self.data.get('knowledge_links',[]) if self.current not in (e['from_id'],e['to_id'])];drafts(self.data).pop(self.current,None);self.current=None;self.owner.save_workspace();self.refresh_list()
    def undo_delete(self):
        if not self.trash:return
        note,edges=self.trash;self.data.setdefault('brain_notes',[]).append(note);self.data.setdefault('knowledge_links',[]).extend(edges);self.trash=None;self.owner.save_workspace();self.open_note(note['id'])
    def build_boards(self):
        layout=self.page('Boards');layout.addWidget(QLabel('Movable cards, arrows and open JSON Canvas files. Linked files/URLs are labels, never opened automatically.'));self.boards=QListWidget();layout.addWidget(self.boards,1);self.boards.itemDoubleClicked.connect(self.open_board)
        row=QHBoxLayout();self.button(row,'New board',self.new_board);self.button(row,'Open board',self.open_board);layout.addLayout(row)
    def new_board(self):
        title,ok=QInputDialog.getText(self,'New study board','Board name')
        if not ok:return
        from .workspace_core import text
        try:
            title=text(title,120)
            if len(self.data.get('brain_boards',[]))>=100:raise ValueError('Up to 100 boards are supported.')
            now=stamp();b={'id':key(),'title':title,'subject':self.scope.currentData(),'topic':None,'nodes':[],'edges':[],'created_at':now,'updated_at':now};self.data.setdefault('brain_boards',[]).append(b);self.owner.save_workspace();self.refresh_views();self.show_board(b)
        except ValueError as e:self.status.setText(str(e))
    def open_board(self,*_):
        item=self.boards.currentItem()
        if item:self.show_board(next(b for b in self.data['brain_boards'] if b['id']==item.data(Qt.ItemDataRole.UserRole)))
    def show_board(self,board):
        from .board_window import BoardWindow
        if self.board_window:self.board_window.close()
        self.board_window=BoardWindow(self.owner,board,self);self.board_window.show()
    def build_map(self):
        layout=self.page('Graph')
        self.map_focus=QComboBox()
        self.map_focus.setAccessibleName('Select a note, topic or source')
        self.map_focus.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.map_focus.setMinimumContentsLength(12)
        self.map_depth=QComboBox()
        self.map_depth.setAccessibleName('Graph depth')
        self.map_depth.addItem('Overview',None)
        self.map_depth.addItem('Direct links',1)
        self.map_depth.addItem('Two links out',2)
        toolbar=QHBoxLayout()
        toolbar.addWidget(self.map_focus,1)
        toolbar.addWidget(self.map_depth)
        self.class_links = QCheckBox('Class links')
        self.class_links.setAccessibleName('Show class and topic associations')
        self.class_links.toggled.connect(self.refresh_views)
        toolbar.addWidget(self.class_links)
        layout.addLayout(toolbar)

        self.map = Constellation()
        self.map.selected.connect(self.select_map_node)
        self.map.opened.connect(lambda identity: self.open_map_node(self.map_lookup[identity]))
        self.map.layout_changed.connect(self.save_graph_positions)
        panes=QSplitter(Qt.Orientation.Horizontal)
        panes.addWidget(self.map)
        inspector=QWidget()
        inspector.setMinimumWidth(168)
        side=QVBoxLayout(inspector)
        side.setContentsMargins(8,2,0,0)
        self.map_selection=role(QLabel(),'cardTitle')
        self.map_selection.setTextFormat(Qt.TextFormat.PlainText)
        self.map_selection.setWordWrap(True)
        side.addWidget(self.map_selection)
        self.map_hint=role(QLabel(),'muted')
        self.map_hint.setTextFormat(Qt.TextFormat.PlainText)
        self.map_hint.setWordWrap(True)
        side.addWidget(self.map_hint)
        self.map_open=self.button(side,'Open selected item',self.open_map_selection)
        side.addWidget(role(QLabel('Connections'),'section'))
        self.relations=QListWidget()
        self.relations.setAccessibleName('Connections for the selected item')
        self.relations.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.relations.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.relations.itemActivated.connect(self.open_link_in_map)
        side.addWidget(self.relations,1)
        self.map_remove=self.button(side,'Remove selected link',self.remove_relationship)
        self.relations.currentItemChanged.connect(
            lambda current,_:self.map_remove.setEnabled(bool(current and current.data(Qt.ItemDataRole.UserRole))))
        panes.addWidget(inspector)
        panes.setStretchFactor(0,1)
        panes.setSizes([740,210])
        panes.setChildrenCollapsible(False)
        layout.addWidget(panes,1)
        tools=QHBoxLayout()
        self.button(tools,'−',lambda:self.map.zoom(.83)).setAccessibleName('Zoom out')
        self.button(tools,'Fit map',self.map.fit_nodes)
        self.button(tools,'+',lambda:self.map.zoom(1.2)).setAccessibleName('Zoom in')
        self.menu_button(tools, 'View', [
            ('Center selected item', self.map.center_selection),
            ('Restore star positions', self.map.restore_positions),
        ])
        tools.addStretch(1)
        self.button(tools,'Add link',self.relationship)
        self.button(tools,'Across classes',lambda:self.owner.open_learning('connections'))
        layout.addLayout(tools)
        help_text = role(QLabel('Drag a star to move it. Drag empty space to pan. Scroll to zoom.'), 'muted')
        help_text.setWordWrap(True)
        layout.addWidget(help_text)
        self.map_focus.currentIndexChanged.connect(self.render_map)
        self.map_focus.activated.connect(lambda _: self.map.center_selection())
        self.map_depth.currentIndexChanged.connect(self.render_map)

    def open_link_in_map(self,item):
        self.select_map_node(item.data(Qt.ItemDataRole.UserRole+1))
        self.map.center_selection()

    def select_map_node(self,identity):
        index=self.map_focus.findData(identity)
        if index >= 0 and index != self.map_focus.currentIndex():
            self.map_focus.setCurrentIndex(max(0, index))

    def open_map_selection(self):
        identity=self.map_focus.currentData()
        node=next((n for n in self.map_records if n['id']==identity),None) if hasattr(self,'map_records') else None
        if node:
            self.open_map_node(node)

    def open_map_node(self,node):
        if node['kind']=='note':
            self.open_note(node['id'])
        elif node['kind'] in {'course','topic'}:
            self.owner.open_courses()
            courses=self.owner.course_view
            courses.courses.setCurrentIndex(courses.courses.findData(node['subject']))
            courses.topics.setCurrentIndex(max(0,courses.topics.findData(node['topic'])))
        else:
            doc=next((d for d in self.data['documents'] if d['id']==node['id']),None)
            if doc:
                dialog=QDialog(self)
                dialog.setWindowTitle(doc['name'])
                dialog.resize(650,600)
                layout=QVBoxLayout(dialog)
                view=QPlainTextEdit()
                view.setReadOnly(True)
                view.setPlainText('\n\n'.join(p['label']+'\n'+p['text'] for p in doc['pages']))
                layout.addWidget(view)
                dialog.exec()
    def relationship(self):
        nodes=graph_nodes(self.data,self.scope.currentData())
        if len(nodes)<2:self.status.setText('Create at least two notes or topics first.');return
        d=QDialog(self);d.setWindowTitle('Link two ideas');form=QFormLayout(d);source=QComboBox();target=QComboBox()
        for n in nodes:
            course=next((s['name'] for s in self.data['subjects'] if s['id']==n.get('subject')),'Unfiled');label=course+' · '+n['kind']+' · '+n['label'];source.addItem(label,n['id']);target.addItem(label,n['id'])
        target.setCurrentIndex(1);kind=QComboBox();kind.addItems(['related','prerequisite']);form.addRow('From',source);form.addRow('To',target);form.addRow('Relationship',kind);buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);form.addRow(buttons)
        if d.exec()!=QDialog.DialogCode.Accepted:return
        try:add_relationship(self.data,source.currentData(),target.currentData(),kind.currentText());self.owner.save_workspace();self.refresh_views()
        except ValueError as e:self.status.setText(str(e))
    def remove_relationship(self):
        item=self.relations.currentItem()
        if item:self.data['knowledge_links']=[e for e in self.data.get('knowledge_links',[]) if e['id']!=item.data(Qt.ItemDataRole.UserRole)];self.owner.save_workspace();self.refresh_views()
    def build_timeline(self):
        layout=self.page('Timeline');layout.addWidget(QLabel('Latest 300 dated records · your notes and attached AI interpretations stay separately labeled. Older underlying records are kept.'));self.events=QListWidget();self.events.itemActivated.connect(self.open_event);layout.addWidget(self.events,1);self.button(layout,'Refresh timeline',self.refresh_views)
    def open_event(self,item):
        identity=item.data(Qt.ItemDataRole.UserRole)
        if identity:self.open_note(identity)
    def refresh_views(self,*_,focus_note=None):
        if not hasattr(self,'events'):return
        self.boards.clear()
        for b in self.data.get('brain_boards',[]):
            if self.scope.currentData() is None or b.get('subject')==self.scope.currentData():item=QListWidgetItem(b['title']);item.setData(Qt.ItemDataRole.UserRole,b['id']);self.boards.addItem(item)
        self.events.clear()
        for when,kind,title,note in timeline(self.data):
            item=QListWidgetItem(datetime.fromisoformat(when).astimezone().strftime('%b %d %H:%M')+' · '+kind+' · '+title);item.setData(Qt.ItemDataRole.UserRole,note);self.events.addItem(item)
        if self.tabs.currentIndex() != 2:
            return
        records = graph_nodes(self.data, self.scope.currentData())
        selected = self.map_focus.currentData() or focus_note or self.current
        self.map_records = records
        self.map_lookup = {record['id']: record for record in records}
        self.map_edges = graph_edges(self.data, self.scope.currentData())
        self.map_neighbors = {node['id']: set() for node in records}
        for node in records if self.class_links.isChecked() else ():
            parent = node.get('topic') if node['kind'] in {'note','source'} else None
            parent = parent or (node.get('subject') if node['kind']!='course' else None)
            if parent in self.map_lookup and parent != node['id']:
                self.map_edges.append({'from_id':parent,'to_id':node['id'],'kind':'course association'})
        self.map_incident = {identity:[] for identity in self.map_lookup}
        for edge in self.map_edges:
            a,b = edge['from_id'],edge['to_id']
            self.map_neighbors[a].add(b)
            self.map_neighbors[b].add(a)
            self.map_incident[a].append(edge)
            self.map_incident[b].append(edge)
        self.map_focus.blockSignals(True)
        self.map_focus.clear()
        self.map_focus.addItem('All ideas', None)
        for node in sorted(records, key=lambda r:(r['kind'],r['label'].casefold())):
            folder = node.get('folder')
            self.map_focus.addItem(node['label'] + ('  ·  ' + folder if folder else ''), node['id'])
        self.map_focus.setCurrentIndex(max(0, self.map_focus.findData(selected)))
        self.map_focus.blockSignals(False)
        self.render_map(rebuild=True)

    def graph_scope(self):
        return self.scope.currentData() or 'all'

    def save_graph_positions(self):
        if self.map_geometry is None or self.map_geometry[1]:
            return
        profile = self.owner.profile
        saved = profile.data.get('notebook_graph_positions', {}) if profile else self.graph_positions
        saved = dict(saved) if isinstance(saved, dict) else {}
        scope = self.graph_scope()
        if self.map.manual_positions:
            saved[scope] = self.map.manual_positions.copy()
        else:
            saved.pop(scope, None)
        self.graph_positions = saved
        if profile:
            profile.put('notebook_graph_positions', saved)

    def render_map(self, *_, rebuild=False):
        records = getattr(self, 'map_records', [])
        lookup = getattr(self, 'map_lookup', {})
        edges = getattr(self, 'map_edges', [])
        active = self.map_focus.currentData()
        depth = self.map_depth.currentData()
        visible = set(lookup)
        subset = depth if active and depth else None
        if subset:
            visible = {active}
            frontier = {active}
            for _ in range(subset):
                frontier = {other for node in frontier for other in self.map_neighbors[node]} - visible
                visible.update(frontier)
        layout = (self.graph_scope(), subset, active if subset else None)
        same_layout = layout == getattr(self, 'map_geometry', None)
        if rebuild or not same_layout:
            shown = [node for node in records if node['id'] in visible]
            positions = self.map.manual_positions if same_layout else {}
            if not subset:
                profile = self.owner.profile
                layouts = profile.data.get('notebook_graph_positions', {}) if profile else self.graph_positions
                positions = layouts.get(layout[0], {}) if isinstance(layouts, dict) else {}
            self.map.set_graph(shown, edges, active, refit=not same_layout, positions=positions)
            self.map_geometry = layout
        else:
            self.map.set_selection(active)
        self.relations.clear()
        self.map_remove.setEnabled(False)
        self.map_open.setEnabled(active in lookup)
        selected = lookup.get(active)
        self.map_selection.setText(selected['label'] if selected else 'Knowledge graph')
        labels = {'prerequisite':'Prerequisite','source':'Source used','note link':'Wikilink',
                  'related':'Related','course association':'Course / topic'}
        seen = set()
        for edge in getattr(self, 'map_incident', {}).get(active, ()):
            other = edge['to_id'] if edge['from_id'] == active else edge['from_id']
            kind = edge['kind']
            if (other, kind) in seen:
                continue
            seen.add((other, kind))
            item = QListWidgetItem(f'{lookup[other]["label"]} · {labels[kind]}')
            item.setToolTip(item.text())
            item.setData(Qt.ItemDataRole.UserRole, edge.get('id'))
            item.setData(Qt.ItemDataRole.UserRole+1, other)
            self.relations.addItem(item)
        detail = f'{len(seen):,} connections' if selected else f'{len(visible):,} items · {len(edges):,} links'
        self.map_hint.setText(detail)
        if not seen:
            self.relations.addItem('No linked ideas yet.' if selected else 'Select a star to inspect its links.')

    def refresh_scope(self,subject=None, *, exact=False):
        if subject is None and not exact:subject=self.scope.currentData()
        self.scope.blockSignals(True);self.scope.clear();self.scope.addItem('All classes',None)
        for s in self.data['subjects']:self.scope.addItem(s['name'],s['id'])
        self.scope.setCurrentIndex(max(0,self.scope.findData(subject)));self.scope.blockSignals(False)
    def showEvent(self,event):super().showEvent(event);self.refresh_scope();self.refresh_list();self.refresh_views()
    def closeEvent(self,event):
        self.save()
        if self.board_window:self.board_window.close()
        event.accept()
