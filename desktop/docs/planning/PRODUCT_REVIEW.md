# Seneca 0.12 student experience review

I walked through the app as a student with a deadline, a few saved readings and an unfinished explanation. I used disposable courses and source text so the checks could be repeated offline. The table records where I lost momentum and what changed.

| Moment | Where the flow broke | Changes in 0.12 |
| --- | --- | --- |
| Open the companion between classes | Settings, chat and course tools competed for attention. It took several steps to find an unfinished task. | Today puts resume, the next class, deadlines and due reviews together. Its lower row links to study sessions, capture and group study. Native work windows minimize and restore with the same draft. |
| Go from a lecture slide to a question | Chat provenance was easier to miss than the answer itself. | Mainframe has a source pane. Ask your notes searches selected passages locally, gives each passage a stable reference and reports empty matches. A saved AI interpretation can reopen the exact supplied excerpts. |
| Turn a weak answer into a practice attempt | Quiz generation could save plausible-looking wrong keys. Going from a note to a question meant finding the same source again. | Practice starts with a source picker and editable answer-key review. Learning gaps identifies repeated reviewed-key misses and opens that question directly. Teach Seneca keeps the original explanation and revisions. |
| Pick useful work in a short break | The planner could show a task without helping a student practice the prerequisite or resume the session. | Study with me gives a focused activity, quick check and saved next step. The course path explains its sequence using availability, prerequisites, upcoming deadlines and reviewed attempts. Existing deadlines stay authoritative. |
| Collect evidence for a paper | Pasted quotes lost their sources. Links were difficult to follow in a busy graph. | The capture inbox stores the reference and files it later. Writing studio attaches exact excerpts to claims and compares revisions. Second Brain has a focused graph and cross-course suggestions grounded in two visible excerpts. |
| Revisit an idea privately or with classmates | Students had no single place to check their saved preferences. Study packs were asynchronous. | Memory entries are editable, exportable and selectable per request. The concept lab works offline. Local-network rooms allow temporary discussion and explicitly selected materials. Practice results stay with the person who answered. |
| Work from material outside the app | Browser excerpts and screen text were cumbersome to bring into a study flow. | Paste a cited excerpt, load structured exercises from a selected OpenStax page, or take one screen snapshot, crop it and review text from optional local OCR. Reviewed speech can request a small set of system app actions with an additional confirmation. |

## What to track after students start using it

- Try a first run on a small laptop, then repeat with keyboard-only input. Time how long it takes to open a course, find a note, and start a session. Course content still spans Today, Courses, School Day and Second Brain. These routes share records, but students can still lose context when switching windows.
- Test real course materials at high school, undergraduate and graduate levels. Local passage search uses terms from the question, so paraphrases and math-only passages can be missed. A valid citation ID identifies a supplied excerpt. It cannot verify the model's interpretation.
- Check handoff and save behavior after sleep, restart and an update with larger notes and source libraries. The protected profile and portable backup still have a 16 MiB study-data limit. Older machines and long-running sessions need measured performance checks.
- Try screen permissions, microphone and speech with a real Mac and Windows laptop. Local screen OCR uses Tesseract if installed. Mac close commands can need system Automation permission. Neither path needs ongoing screen or microphone capture.
- Test study rooms across two student laptops on an allowed Wi-Fi network. Guest isolation on school Wi-Fi can prevent peer connections. Hosts should use a trusted network and send each one-time code privately. Remote internet rooms and moderation beyond host removal are future work.
- Keep packet distribution and student data separate. Windows and Mac use different assets and existing protected storage. macOS installs verified updates by replacing the app. Publisher signing, notarization and interactive taskbar, Dock and permission checks still need real-device verification.


## 0.13 recheck from a student's seat

A student who has to hunt for Today, loses a note link after a rename, or opens a view that they cannot read has a reason to stop using the app. I used one workflow to judge this pass. Open Today from the avatar, locate a course, write and link two notes, open the linked note from the graph, review a question, then quit and return to the same work.

| Friction | Correction and verification |
| --- | --- |
| Today was inside other windows. Quick chat showed unrelated settings next to Send. | Today has its own right-click entry. Quick chat has a compact composer and a More menu. The native launcher check opens Today and confirms the launcher closes. |
| Renaming notes could strand links. An invalid title could trap the editor when switching notes. | Old titles resolve to renamed notes, an explicit Link note button makes a stable relationship, and each unfinished draft stays with its note. The native check renames a linked note, switches between two drafts, and opens a note through the map. |
| The graph reset its framing and offered little context for a line or node. | The map has a calmer surface, clear note/course/source labels, pan and zoom, an explicit Fit, and a list of the selected item's connections. Selecting a node retains framing in overview. The test clicks a rendered node in the native view. Reopening the map from a note focuses the note being edited. |
| Mixed native palettes and text styles made some views low-contrast. | The shell uses a consistent light palette for native widgets. The intentionally dark chat view has an explicit foreground and equation color. Note interpretations use their own light rendering. |
| Too much study work still required setup. | Opening an existing note, taking local practice, saving a checkpoint and navigating the graph are offline. A live model remains required for generated tutoring and practice. Zotero import, OCR and encrypted sync are explicit tools under their relevant menus. |

The release checks use disposable accounts and notes. They establish navigation, saved-data behavior and use of the rendered controls. A small student pilot should put the actual paths under realistic deadlines, course material and device settings. The remaining weak points are first-run setup for AI and OCR, the amount of context visible on a narrow laptop, exact search recall for paraphrases, and the effort of getting classmates onto a reachable local network. Actual microphone, school Wi-Fi and real-model tutoring quality still need student sessions.
