import "./notebook.css";
import "katex/dist/katex.css";
import katex from "katex";
import {EditorState, StateEffect, StateField, Transaction} from "@codemirror/state";
import {EditorView, Decoration, WidgetType, ViewPlugin, drawSelection, keymap, placeholder} from "@codemirror/view";
import {HighlightStyle, syntaxHighlighting, syntaxTree} from "@codemirror/language";
import {markdown, markdownLanguage} from "@codemirror/lang-markdown";
import {GFM} from "@lezer/markdown";
import {tags} from "@lezer/highlight";
import {javascriptLanguage} from "@codemirror/lang-javascript";
import {pythonLanguage} from "@codemirror/lang-python";
import {history, historyKeymap, defaultKeymap} from "@codemirror/commands";
import {autocompletion, completionKeymap} from "@codemirror/autocomplete";

const refreshView = StateEffect.define();
const insertFromHost = Transaction.userEvent.of("notebook.host");
let host;
let view;
let generation = 0;
let live = true;
let editable = false;
let catalog = [];
let attachments = {};

const colors = HighlightStyle.define([
  {tag: tags.strong, fontWeight: "bold"},
  {tag: tags.emphasis, fontStyle: "italic"},
  {tag: tags.strikethrough, textDecoration: "line-through"},
  {tag: tags.comment, color: "var(--muted)"},
  {tag: [tags.keyword, tags.operatorKeyword, tags.bool], color: "#d4acff"},
  {tag: [tags.string, tags.special(tags.string)], color: "#a0dfb6"},
  {tag: [tags.number, tags.atom], color: "#f0be8e"},
  {tag: [tags.monospace, tags.processingInstruction], color: "var(--accent)", fontFamily: "monospace"},
]);

class NoteWidget extends WidgetType {
  constructor(kind, value, label = "") {
    super();
    this.kind = kind;
    this.value = value;
    this.label = label;
  }
  eq(other) {
    return this.kind === other.kind && this.value === other.value && this.label === other.label;
  }
  toDOM() {
    if (this.kind === "link") {
      const link = document.createElement("button");
      link.type = "button";
      link.className = "cm-note-wikilink";
      link.textContent = this.label;
      link.title = `Open ${this.value}`;
      link.addEventListener("click", () => host?.follow(generation, this.value));
      return link;
    }
    if (this.kind === "image") {
      const image = document.createElement("img");
      image.className = "cm-note-image";
      image.src = this.value;
      image.alt = this.label || "Pasted image";
      return image;
    }
    const el = document.createElement(this.kind === "equation" ? "div" : "span");
    el.className = this.kind === "equation" ? "cm-note-math cm-note-equation" : "cm-note-math";
    try {
      katex.render(this.value, el, {displayMode: this.kind === "equation", throwOnError: true,
                                  strict: "ignore", trust: false, maxExpand: 200, maxSize: 10});
    } catch {
      el.textContent = this.label;
    }
    return el;
  }
}

function active(state, from, to) {
  return state.selection.ranges.some(range => range.to >= from && range.from <= to);
}

function inCode(tree, at) {
  for (let node = tree.resolveInner(at, 1); node; node = node.parent) {
    if (["FencedCode", "CodeBlock", "InlineCode", "CodeText"].includes(node.name)) return true;
  }
  return false;
}

function inlinePreviews(editor) {
  const state = editor.state;
  if (!live) return Decoration.none;
  const found = [];
  const tree = syntaxTree(state);
  for (const {from, to} of editor.visibleRanges) {
    tree.iterate({from, to, enter(node) {
      const heading = node.name.match(/^ATXHeading([1-6])$/);
      if (heading) {
        found.push(Decoration.line({class: `cm-note-heading cm-note-heading-${heading[1]}`}).range(state.doc.lineAt(node.from).from));
      }
      if (["HeaderMark", "EmphasisMark", "StrikethroughMark", "CodeMark"].includes(node.name) &&
          node.to > node.from && node.node.parent &&
          !["FencedCode", "CodeBlock"].includes(node.node.parent.name) &&
          !active(state, node.node.parent.from, node.node.parent.to)) {
        found.push(Decoration.replace({}).range(node.from, node.to));
      }
    }});
    const content = state.sliceDoc(from, to);
    const tokens = /(?<![!\\])\[\[([^\]\n]{1,640})\]\]|!\[([^\]\n]*)\]\(seneca-image:([0-9a-f]{64})\)|(?<![\\$])\$(?![\s$])([^$\n]{1,500})\$(?![\w$])|(?<![\w/#])#[\p{L}\p{N}_/-]+/gu;
    for (const match of content.matchAll(tokens)) {
      const start = from + match.index, end = start + match[0].length;
      if (inCode(tree, start)) continue;
      if (match[0].startsWith("#")) {
        found.push(Decoration.mark({class: "cm-note-tag"}).range(start, end));
      } else if (!active(state, start, end) || match[1] ||
                 (match[3] && !state.selection.ranges.some(r => r.from < end && r.to > start))) {
        const [target, label] = (match[1] || "").split("|", 2);
        const asset = attachments[match[3]];
        const widget = target && !active(state, start, end)
          ? new NoteWidget("link", target, label || target)
          : asset ? new NoteWidget("image", asset, match[2])
          : match[4] ? new NoteWidget("math", match[4], match[0]) : null;
        if (widget) found.push(Decoration.replace({widget}).range(start, end));
      }
    }
  }
  return Decoration.set(found, true);
}

const previews = ViewPlugin.fromClass(class {
  constructor(editor) { this.decorations = inlinePreviews(editor); }
  update(update) {
    if (update.docChanged || update.selectionSet || update.viewportChanged ||
        syntaxTree(update.startState) !== syntaxTree(update.state) ||
        update.transactions.some(tr => tr.effects.some(effect => effect.is(refreshView)))) {
      this.decorations = inlinePreviews(update.view);
    }
  }
}, {decorations: plugin => plugin.decorations});

function equations(doc, tree) {
  return [...doc.toString().matchAll(/^\$\$\s*([^\n]*?)\s*\$\$[ \t]*$|^\$\$[ \t]*\n([\s\S]{1,3000}?)\n\$\$[ \t]*$/gm)]
    .filter(match => !inCode(tree, match.index))
    .map(match => ({from: match.index, to: match.index + match[0].length,
                   widget: new NoteWidget("equation", match[1] || match[2], match[0])}));
}

function blocks(rows, state) {
  return live ? Decoration.set(rows.filter(({from, to}) => !active(state, from, to))
    .map(({from, to, widget}) => Decoration.replace({widget, block: true}).range(from, to))) : Decoration.none;
}
const display = StateField.define({
  create(state) {
    const rows = equations(state.doc, syntaxTree(state));
    return {rows, decorations: blocks(rows, state)};
  },
  update(old, tr) {
    const changed = tr.docChanged || syntaxTree(tr.startState) !== syntaxTree(tr.state);
    const rows = changed ? equations(tr.newDoc, syntaxTree(tr.state)) : old.rows;
    if (!changed && !tr.selection && !tr.effects.some(effect => effect.is(refreshView))) return old;
    return {rows, decorations: blocks(rows, tr.state)};
  },
  provide: field => EditorView.decorations.from(field, value => value.decorations)
});

function wikiCompletion(context) {
  const query = context.matchBefore(/(?<![!\\])\[\[[^\]\n]{0,500}/);
  if (!query || inCode(syntaxTree(context.state), query.from)) return null;
  const search = query.text.slice(2).toLowerCase();
  const options = catalog.filter(row => row.label.toLowerCase().includes(search) || row.path.toLowerCase().includes(search)).slice(0, 40);
  return {
    from: query.from + 2,
    filter: false,
    options: options.map(row => ({
      label: row.label, detail: row.folder,
      apply(editor, _option, from, to) {
        if (editor.state.sliceDoc(to, to + 2) === "]]") to += 2;
        const insert = row.path + "]]";
        editor.dispatch({changes: {from, to, insert}, selection: {anchor: from + insert.length},
                         annotations: Transaction.userEvent.of("input.complete")});
      }
    }))
  };
}

function onPaste(event, editor) {
  const image = Array.from(event.clipboardData?.files || []).find(file => /^image\/(png|jpeg|gif|webp)$/.test(file.type));
  if (!image || !host || !editable) return false;
  const origin = generation, selection = editor.state.selection.main;
  if (image.size > 2097152) {
    host.image(generation, "", selection.from, selection.to);
    return true;
  }
  const reader = new FileReader();
  reader.addEventListener("load", () => {
    if (origin !== generation || selection !== editor.state.selection.main) return;
    host.image(origin, reader.result.split(",")[1], selection.from, selection.to);
  });
  reader.readAsDataURL(image);
  return true;
}

function stateFor(body) {
  return EditorState.create({doc: body, extensions: [
    history(), keymap.of([...completionKeymap, ...defaultKeymap, ...historyKeymap]), drawSelection(),
    markdown({base: markdownLanguage, extensions: [GFM], codeLanguages(info) {
      if (/^(js|javascript|jsx|ts|typescript)$/i.test(info)) return javascriptLanguage;
      if (/^(py|python)$/i.test(info)) return pythonLanguage;
      return null;
    }}),
    syntaxHighlighting(colors), autocompletion({override: [wikiCompletion], maxRenderedOptions: 12}),
    EditorView.lineWrapping, placeholder("Write in Markdown. Type [[ to link a note."),
    EditorView.contentAttributes.of({"aria-label": "Note text", spellcheck: "true"}),
    EditorView.theme({"&": {color: "var(--ink)"}, ".cm-cursor": {borderLeftColor: "var(--accent)"},
                      ".cm-selectionBackground": {backgroundColor: "var(--selection) !important"}}, {dark: true}),
    display, previews,
    EditorView.editable.of(editable),
    EditorView.domEventHandlers({paste: onPaste, drop: event => { event.preventDefault(); return true; }}),
    EditorState.changeFilter.of(tr => tr.newDoc.length <= 500000 || tr.newDoc.length < tr.startState.doc.length),
    EditorView.updateListener.of(update => {
      if (host && (update.docChanged || update.selectionSet) && !update.transactions.some(tr => tr.annotation(Transaction.userEvent) === "notebook.host")) {
        const {from, to} = update.state.selection.main;
        const body = update.docChanged ? update.state.doc.toString() : null;
        if (body === null) host.selection(generation, from, to);
        else host.changed(generation, body, from, to);
      }
    })
  ]});
}

view = new EditorView({state: stateFor(""), parent: document.querySelector("#editor")});

function load(payload) {
  generation = payload.generation;
  live = payload.live;
  editable = payload.editable;
  catalog = payload.catalog;
  attachments = payload.attachments;
  view.setState(stateFor(payload.body));
}

if (window.qt && window.QWebChannel) {
  new QWebChannel(window.qt.webChannelTransport, channel => {
    host = channel.objects.notebook;
    host.load.connect(raw => load(JSON.parse(raw)));
    host.catalog.connect(raw => { catalog = JSON.parse(raw); });
    host.palette.connect(raw => {
      const colors = JSON.parse(raw);
      for (const key of ["ink", "paper", "muted", "accent", "border", "raised", "selection", "link"]) {
        if (/^#[a-f0-9]{6}$/i.test(colors[key])) document.documentElement.style.setProperty(`--${key}`, colors[key]);
      }
    });
    host.preview.connect(enabled => { live = enabled; view.dispatch({effects: refreshView.of(null)}); });
    host.insert.connect((epoch, from, to, text, assetID, asset) => {
      if (epoch !== generation || from < 0 || to > view.state.doc.length || from > to) return;
      if (assetID) attachments[assetID] = asset;
      view.dispatch({changes: {from, to, insert: text}, selection: {anchor: from + text.length},
                     annotations: insertFromHost, effects: refreshView.of(null)});
      view.focus();
    });
    host.ready();
  });
}
