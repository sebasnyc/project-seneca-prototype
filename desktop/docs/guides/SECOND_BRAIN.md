# Second Brain

Open **Classes → Notes**. Create a note, give it a folder path such as `Calculus/Series`, and write Markdown. Type `[[` to pick a note. You can also enter `[[Calculus/Series/Fourier Series|Fourier series]]` directly. The Links panel shows both outgoing and incoming relationships. Search finds terms in titles, body text, tags and saved drafts. Enter `#exam-review` for an exact tag, or use **All folders** to narrow the list.

The live editor formats headings, emphasis, links and KaTeX math as you write. Use `$x^2$` inline and delimit a display equation with lines containing `$$`. Fenced Python and JavaScript blocks highlight in place. Paste a supported image from your clipboard. **Live preview** switches to the raw Markdown when you want to edit markup directly.

**Open note** (Ctrl+O on Windows or Cmd+O on Mac) searches note titles, folders and classes. The arrows by the note title return to earlier notes or move forward through the current session's history. **Local graph** opens the selected note's direct links.

Change the window colors under **Settings → Appearance**. The notebook's reading surface stays dark and picks up the active theme. The graph keeps distinct colors for clusters while the backdrop and selected links follow the window theme. Seneca's avatar colors can be set separately.

## Storage and privacy

Seneca uses SQLite rows and FTS5 for the active search index. The database lives in memory and is rebuilt from the Markdown records in the encrypted profile. Keeping the protected profile as the durable copy preserves existing notes, course references, backups and cross-device sync. A persistent plaintext SQLite database or live Markdown vault would leave a second readable copy to protect and synchronize. The editor and graph run offline. The Markdown ZIP is an ordinary readable archive when you choose to export it.

The library supports up to 5,000 notes and 40,000 saved characters per note. Individual images can be up to 2 MiB. The existing protected profile and backup still have a 16 MiB capacity. Import and sync validate the result before replacing saved data. Oversized combinations remain available as separate copies on the originating devices and in published revisions.

## Graph and vaults

**Graph** shows links among notes and related class material in color-coded clusters. Drag a star to reposition it and its links. Drag empty space, drag with the middle button, or slide two fingers on a supported trackpad to pan. Scroll the mouse wheel or pinch on a supported trackpad to zoom around the pointer. **Fit map** brings the current view back into frame.

Select a star to inspect connections or double-click to open it. The idea selector offers keyboard access. With the map focused, use arrow keys to pan, **+** and **−** to zoom, **Home** to fit, and **Enter** to open the selection. **Direct links** and **Two links out** narrow the graph around one item. **Class links** includes course and topic assignments.

The overview remembers your layout per class on this device. Positions in a focused graph are temporary. Right-click a moved star to restore it, or use **View → Restore star positions** to reset the current layout. Moving stars leaves the notes and their links intact.

Under **Library actions**, import Markdown files or select an Obsidian vault folder. Seneca reads the selected Markdown, keeps folder paths and handles common relative Markdown links, wikilinks, frontmatter tags and supported local image embeds. Obsidian settings and plugins stay in the source vault. Imports leave existing notes and the source files intact. **Export Markdown ZIP** includes all current notes, unfinished drafts and image attachments with relative paths. Course settings, conversation history and note revision history are included in Seneca’s encrypted study backups.

## Two-device sync

On both devices, open **Library actions → Encrypted sync**, choose the same shared folder, and use the same revision password. On the first device, publish. On the second, review and pull that revision. Both can then edit notes offline. Publish from one device and review the incoming revision on the other. Publish the combined result so the first device can pull it.

Seneca compares changes with a common encrypted revision when one is available. Independent edits keep their existing note IDs. If both devices changed the same note, the local version stays visible and the incoming version appears as **Title (conflict)**. A deletion racing an edit keeps the edited note and a conflict copy of the common version when available. Conflict copies have their own note IDs, drafts and versions. Incoming revisions remain in the shared folder. A merge that cannot fit or validate leaves the local profile and incoming revision intact. Use the existing review flow for multiple published heads. Provider keys stay on each device.

## Answers from notes

Open **Ask your notes** and search for a question. Search runs locally, and you can inspect the exact matching passages. Check particular notes or documents to narrow the search. If you choose to use the tutor, it receives only the selected excerpts through Seneca’s existing send and cloud preview flow. Notes appear as `[[Title]]` alongside their supplied source IDs. The tutor displays matched quotes beside its answer and links back to the source note where available.
