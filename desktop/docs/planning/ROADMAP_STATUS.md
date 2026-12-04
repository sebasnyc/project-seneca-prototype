# Seneca roadmap

## Study roadmap for 0.12.0

Seneca already has linked notes, reviewed document imports, quizzes, a timetable, a catch-up planner, avatar chat, protected local storage, and Windows and Mac builds. Connect those features around one student workflow. A student can open Today, see which class needs attention, spend the time they have on one goal, and leave with a saved checkpoint for next time.

### 0.12 implementation

All 11 features below have an initial app workflow. Today, Second Brain, Course actions and Mainframe provide entry points. Search and connections use local terminology matching. Writing studio and learning-gap feedback are evidence-based aids, and Teach Seneca can optionally request one AI follow-up. Group study rooms use the same local network and temporary one-time invites. See [the student experience review](PRODUCT_REVIEW.md) for the checked student flows and remaining acceptance work.

### The 11 student features

| Feature | What the student can do | What to build on |
| --- | --- | --- |
| **1. Ask your second brain** | Ask a question across notes, slides and readings they select. Click a citation to see the exact passage in context. See when their sources cannot answer the question. | Extend the existing selected-document retrieval, source snapshots and note links with a local search index and stable passage references. |
| **2. Teach Seneca** | Explain a concept in their own words. Get one follow-up at a time, see which claims need clarification and revise the explanation. | Use text first, optional held dictation later, and rubrics tied to reviewed course sources. Save the original and revised explanations separately. |
| **3. Learning-gap coach** | See which mistakes recur, practice a targeted question and revisit the idea later. | Collect scored attempts and explanation revisions by topic. Show the evidence behind each recommendation and distinguish it from XP and self-rated confidence. |
| **4. Study with me** | Pick 15, 30 or 60 minutes. Get a goal, a focused activity, a short check and a saved next step. | Join Today, the course checkpoint, the focus timer, class availability and the due review queue. Support a useful offline session. |
| **5. Quick-capture inbox** | Save a selected quote or idea with a source, then file it under a course later. | Add an explicit capture action for pasted text and selected materials. Reuse source snapshots and linked notes. |
| **6. Writing studio** | Outline an argument, attach evidence to a claim and see where a citation is missing or weak. Compare revisions. | Use the existing notes, source references and revision history. Offer evidence suggestions and editorial feedback that the student can accept or dismiss. |
| **7. Memory you control** | View, correct, export or delete saved goals, explanation preferences and recurring difficulties. Choose which memories a tutoring session can use. | Add an editable memory view with provenance, per-course scope and per-item sharing choices. Store it locally under the same account protection. |
| **8. Adaptive course path** | Follow a learning sequence based on reviewed course materials, available time and demonstrated understanding. Inspect and reorder the recommendation. | Combine the prerequisite map, school timetable, attempt history and due reviews. Keep assignments and instructor deadlines authoritative. |
| **9. Interactive concept lab** | Predict an outcome, adjust the inputs and compare the result to the prediction. Save the setup as a course note. | Start with authored simulations for functions, probability and introductory mechanics. Use deterministic calculations and validate against known examples. |
| **10. Connections across classes** | Find a relationship between ideas from two courses, inspect both sources, then save or dismiss the suggestion. | Extend the local index and topic map. Label suggested relationships and show the source passages before creating a link. |
| **11. Group study rooms** | Invite classmates to share selected materials, solve practice questions and leave with an individual review plan. | Start with reviewed study-pack sharing. Build live rooms once invite expiry, removal, ownership, school privacy and moderation behavior have been designed. Give shared rooms their own content scope. |

### Improvements across the app

**Interface.** Make Today the quickest route back to work. Keep the avatar menu compact. Give the main Study window a consistent course navigator, a central workspace and an optional source panel. On smaller screens, open sources as a drawer. Use Roguepunk for titles, Oxanium for controls and a readable body font setting for long notes and answers, with Minecraft available as a style choice. Keep ivory and gold as the default palette and cyan for focus and state. Add visible keyboard focus, readable math and charts, remembered layout, and native minimize and restore for regular work windows. Keep review prompts modal where the student needs to finish a choice.

**Avatar and animation.** Keep the approved silhouette, two legs, two feet, no arms and recognizable face. Give the existing shell more depth through softly lit ivory, antique-gold seams and restrained light around the optics. Use eye direction, head tilt, a short settling motion and a small change in light to signal listening, thinking, waiting and success. Improve movement through contact-aware landing, stable foot plants and better interruption blends. Refine teleporting into a brief glow, a fully hidden relocation and a grounded reappearance. Offer calmer reduced-motion variants and make each state legible even with sound muted.

**AI and learning quality.** Build scoped, offline search first. Improve ranking with full-text search and compare optional local semantic retrieval against it on a known set of course questions. Extend today's page-level source labels into stable passage links and verify any quoted text against the referenced excerpt. Keep source coverage and unsupported claims visible. Preserve exact cloud request review and provider choice, including the existing cost limits for the free preset. Use validated response schemas for proposed quizzes, study plans and note edits, with a readable change preview and explicit Apply.

**Scripting and runtime.** Move course, session, persistence and companion commands out of the large window controller as each feature needs them. Let Qt panels read and update shared application state through the same commands so they agree after edits, undo and restore. Separate the JS renderer's input, animation and drawing responsibilities. Coalesce high-rate pointer messages, send detailed joint telemetry only when a feature needs it, and render less often while idle. Measure total application process usage, including WebEngine, before choosing a new renderer or increasing graphical effects.

**Storage and migrations.** The current protected JSON profile rewrites a bounded snapshot. As new materials and histories grow, measure save and search performance on realistic libraries. Design versioned records and incremental writes with the same protection on Windows and Mac. Treat derived search indexes as private study content. Verify that old profiles migrate, IDs and links survive export and restore, and a failed or interrupted migration leaves the original readable.

**Reliability and distribution.** Add acceptance flows for the real student journey from capture to session resume, plus offline use, interrupted saves, keyboard-only navigation, small screens, mixed DPI and sleep/wake. Check Windows and both Mac architectures. Use framebuffer or compositor evidence for avatar rendering and physical machines for Dock, taskbar, input and audio behavior. Test update asset selection, interrupted downloads and saved-data retention. Carry publisher signing and Mac notarization as distribution milestones once signing access is available.

### Delivery order

1. **Window and navigation polish.** Finish minimize and restore for work windows, streamline Today and improve keyboard access and reading comfort. Verify that re-opening a minimized window returns to the same draft, scroll position and focus session where applicable.
2. **Study from your own materials.** Ship Ask your second brain, Teach Seneca and the learning-gap coach as one connected flow. Use a small reference set covering exact citations, insufficient evidence, incorrect student claims and reopened sessions. Track evidence accuracy, first useful action and successful resume.
3. **Make it useful every day.** Connect Study with me, the capture inbox, writing studio and editable memory to the same course context. Check the core workflow offline and with free-model quota failures. Run realistic library and update migration checks before expanding storage.
4. **Add deeper learning.** Build the adaptive course path, concept lab and cross-course connections on the evidence, practice and scheduling foundations. Measure whether students can answer new questions on the topic after using them.
5. **Add collaboration.** Validate small group workflows with controlled sharing before introducing live rooms. Test invitation and removal, what each participant can see, and return from a shared session to private study.

## Earlier roadmap milestones

### Prototype 0.7 baseline

The uploaded project plan is a milestone sequence with acceptance gates. Later user direction selected a full 3D avatar in an illustrated 2D art style, Windows 11 first, and original implementation rather than copied reference-repository code.

- **Approved visual/motion baseline:** retained. Exactly two legs, two feet and zero arms. Original model, base rig and illustration shader stay unchanged.
- **Production animation workflow (Phase 3):** the prototype retains the subsequently approved illustrated 3D renderer. It does not claim an editable Spine project or production asset certification.
- **Native shell (Phase 4):** transparency, dragging, recoverable placement, pause/mute, conditional tray recovery and single-instance restore exist. Version 0.4 improves a read-only selected-window perch implementation with projected seated contact and safe fallback. Its real Windows gate is **pending**, as are taskbar attachment, click-through and Windows packaging validation.
- **Student conversation (Phase 5):** explicit provider configuration, real asynchronous text client, tutoring modes, cancellation and cloud request preview exist. Version 0.4 retains automatic restrained activity/focus expressions without manual pose selection. Protocol fixtures pass; real-model educational quality remains unevaluated.
- **Next acceptance work:** run WINDOWS_ACCEPTANCE.md on Windows 11, exercise real window perching/DPI/focus/recovery, connect a chosen real model and review tutoring quality. These gates precede calling the shell/student alpha validated.
- **Voice/tools (Phase 6):** the user authorized proceeding with opt-in voice before their deferred real-model check. Version 0.5 adds push-to-talk/reviewed transcription/system speech/interruption. Hardware and real-recognizer acceptance remain pending. Version 0.6 adds a small user-operated file/Calculator allowlist with exact-action reviews, cancellation and session activity; real Windows checks remain pending.

## Inspiration review

Capri Desktop's `cross/Pet.cs` was reviewed statically (main blob `941fec65bf07e26da8fd663769b2ad06780876c3`), particularly the tick/settling and idle/wake behavior around lines 1259, 1693–1732 and 3000–3055. Reference: https://github.com/lachydotmcg/capri-desktop/blob/main/cross/Pet.cs

The conceptual takeaway was to react to activity, settle when unattended, and wake on interaction. Seneca uses a fresh animation-time expression scheduler, bounded blended gaze/lid/illumination cues, and explicit study flags. It does not reproduce the reference state machine, platform hooks, source, assets, sleep effects or installers. No Capri/CaprICE dependency was added. Windows perching is separately implemented using standard read-only Win32 geometry calls and Seneca's own projected support contract.

## Latest user-directed iteration

Settings were moved off the avatar into a separate window. Original teleporting now allows free desktop relocation within work areas. Perch selection, display matching, transient recovery and stale-pose rejection were corrected. The uploaded motion reference informed a flatter cel-rendering and cartoon follow-through pass. The approved GLB remains unchanged. Windows acceptance and real-model educational review remain pending.

## Voice iteration 0.5

The user reports v0.4 works on Windows. Optional voice is now implemented behind an off-by-default panel with explicit capture/upload and draft review. The prior real-model gate remains pending, rather than being presented as passed. That voice iteration added no app/file tools or background listening.

## Study tools iteration 0.6

The user again deferred testing and authorized the next step. Selected local text/Markdown reads, reviewed new-note creation and a fixed Calculator launch request now implement the small allowlisted-tool slice of Phase 6. No model/voice command execution or general computer control was introduced. The next roadmap phase is beta reliability/performance/packaging work; prior hardware/model/Windows gates are still pending rather than silently passed.

## Beta-readiness iteration 0.7 (Phase 7)

The user authorized the next step with testing later. Native Help/diagnostics, renderer-independent recovery, quiet software safe launch, application-local keyboard shortcuts, scrollable Settings, battery-aware frame/report scheduling, own-process metrics, a timed avatar-only harness and source manifest packaging are implemented. This advances beta support; it does not complete the beta acceptance gate.

Real Windows 11 recovery/perch/DPI/tray/file/Calculator/EXE checks, real models, microphone/transcription/speech and long-session CPU/memory/GPU/battery measurements remain pending. No executable was built, signed or published. Physical-product and other audience expansions remain future work.

## Private update downloads — 0.7.1

Adds a user-opened Updates panel in Settings and the companion menu, showing the installed version and opening the private GitHub latest-release page through browser login. Download/install remain explicit, with a confirmed quit warning for session-only chats and drafts. No background polling or GitHub credentials are added. The actual frozen Windows build, in-place upgrade from 0.7.0 to 0.7.1 and uninstall passed on Windows Server 2022; an untracked note survived upgrade and uninstall. Manual Windows 11/hardware/live-model acceptance remains separate.

## Saved Windows profile and public automatic updates — 0.7.2

The owner authorized saved keys/connections/chat/drafts/preferences, normal taskbar presence and automatic newest-release updates, and selected a public downloads-only repo with private source. Implemented a current-user DPAPI profile outside the install directory, fixed process/shortcut taskbar identity, and fixed-channel public release scanning/hash-verified idle installation. Both private and public v0.7.2 downloads are published with identical assets. Automated Windows build, real DPAPI, separate-process restore, installer replacement/uninstall and the actual frozen public metadata/download path passed. Full interactive Windows 11 auto-install/restart and the existing hardware/model/perching gates remain pending. The owner is credited as Seneca’s artist and art rights holder, with required project credit and the unchanged standard PolyForm Noncommercial terms.

## Research tutoring proposals

These proposals are outside the current implementation and need the owner's approval. [Research and baseline audit](RESEARCH_BASIS.md)

| Proposal | Student benefit | Scope and privacy |
| --- | --- | --- |
| Answer-leak checker · [Pisan](https://arxiv.org/abs/2608.12292) | Earlier rungs can avoid prematurely revealing work the student wants to do. | Compare conservative local rules against a second model call on scripted examples. Score both misses and false positives. A second call needs a separately visible request preview that lists its text, destination and purpose, with explicit approval before it is sent. |
| Tutor-quality fixtures · [MathDial](https://arxiv.org/abs/2305.14536) and [Jurenka](https://arxiv.org/abs/2407.12687) | Check correctness, scaffolding, source use and respectful bilingual explanations consistently. | Write original scripted personas and label every result as fixture or live model. Use synthetic topics and no real accounts or work. |
| Peer tutor and learning-center mode · [Tutor CoPilot](https://arxiv.org/abs/2410.03017) and [Eedi](https://arxiv.org/abs/2512.23633) | Hand off one question, one attempted step and a chosen excerpt to a human tutor. | Start with a local student-reviewed export and links to official campus support. Design consent and retention before any shared service. |
| Wider voice-requested local shortcuts · [UFO](https://arxiv.org/abs/2402.07939) | Help students who prefer voice reach built-in study tools. | Consider a small native allowlist and confirmation for consequential actions. No screen or clipboard observation, shell execution, model-driven actions or background listening. |

### Ideas for a later approval

| Idea and paper | Student benefit | Effort | Privacy impact |
| --- | --- | --- | --- |
| One-sentence teach-back after a hint · [Asher et al.](https://www.semanticscholar.org/paper/eeff9f26a5c269ba103b7aa17cfc5a43fce55e80) | Recall why a step works and keep a short checkpoint for the next review. | Small | Save only the student's deliberate entry on-device. |
| Bilingual concept glossary · [Villegas Molina et al.](https://arxiv.org/abs/2411.02725) | Keep course vocabulary in the language used in class and the language the student prefers. | Small | Let the student select and edit each term locally. |
| Compare conflicting note passages · [Yu et al.](https://dl.acm.org/doi/10.1145/3641554.3701844) | See two explanations side by side before taking a tutor answer as authoritative. | Medium | Use only selected local excerpts. Any cloud comparison would require its own preview and Send. |
| Retry a transfer question after a delay · [Ruitenburg et al.](https://link.springer.com/article/10.1007/s10648-026-10225-5) | Check the same idea in a different problem after returning to it later. | Medium | Reuse local reviewed decks and topic IDs. |
