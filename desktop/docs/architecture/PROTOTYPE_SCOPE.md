# Seneca student prototype 0.6

The user requested fresh Seneca code after static analysis of Capri Desktop and CaprICE. Those projects are analysis-only references. No code, translations, artwork, voices, hooks, installers or dependencies from them are included. Seneca's own approved model/avatar renderer and previous native shell are retained; new student-facing components are original work.

## First functional prototype

- Windows 11 first, Python/PySide6 with the approved illustrated 3D avatar.
- Avatar-only desktop window; all controls live in separate Settings; Study opens on demand.
- Safe automatic/on-demand teleporting with pause/cancel and study suppression.
- Flatter cel shading and cartoony motion with the same GLB/identity, informed by the uploaded motion reference.
- Real text tutoring through a user-configured local or cloud OpenAI-compatible endpoint. No connection on launch; no canned AI replies.
- Explain / Guide me / Check my work modes, cancellation and truthful provider errors.
- Cloud requests show their exact text context and destination before sending. API keys stay in native-process memory and never enter the renderer or saved logs.
- Windows-protected local connections, keys, active chat/drafts and preferences persist across launches and updates. New chat clears active history. Restoring does not send requests.
- Opt-in hold-to-talk, reviewed native transcription, editable draft, installed-system-voice replies and explicit interruption; starts off.
- User-operated selected-text read/import, reviewed new-note creation and fixed Windows Calculator launch request, with one-use approvals, cancellation and session-only activity.
- A local focus timer with actual pause/resume/reset/completion.
- Automatic restrained expressions: attention/glance/rest/wake, focus quiet, thinking/success/error; no manual selection required. Pause/reduced-motion startup and support poses are preserved.
- Original read-only selected-window perch implementation for Windows, explicitly pending Windows validation. Geometry/bridge recovery is tested with a labeled fixture.
- Avatar signals remain separate from model credentials and request contents.

## Deferred, with no claims of implementation

Windows certification of the selected-window perch, taskbar anchors and per-pixel click-through; continuous hands-free voice; screen capture; additional app/file tools or model-driven tool invocation; model-managed long-term memory; physical robot; gamers expansion; production animation export. Windows-native acceptance remains required. Earlier HTML/motion and native-shell baselines stay preserved in their separate folders.

## Evidence gate

Exercise domain behavior, HTTP transport against an explicit local protocol fixture, cancellation/error handling, and native Qt UI. A protocol fixture does not prove real-model response quality. Do not report a connected AI or a Windows-tested build until those checks actually occur.

## Authorized 0.8.0 student update

The owner explicitly authorized the combined student workspace and existing polish release: native avatar quick text/held mic/reply bubbles, named conversations, reviewed selected PDF/PPTX/text snapshots and citations, assignments/daily plans/reminders, reviewed quizzes/flashcards/revisit misses, and optional per-topic activity/XP. Keep effort, confidence and answer-key matches separate. Also authorized: separate reviewed Fish Audio speech, speaker selection, fixed read-only local security status/connections/file hashes, current-user installed Windows startup, onboarding/connection controls and clearer updater status. Schema 2 reads schema 1; preserve encrypted user data across updates and never load real profiles in QA. Publishing tested binaries to the public downloads-only repo is authorized; source remains private.

## Next-update course videos

Free, user-triggered public YouTube search and actual link checks are authorized. No mandatory API key, AI inference or paid search provider is needed for this path. YouTube sees the query/link and may block automated requests or change page structure; fail visibly with ordinary browser search as a fallback. Optional explicitly configured Data API search stays separate. Saved links are user-selected resources, not an accuracy certification. Manual links can be saved without metadata lookup and are not labeled verified. Mark watched / Mark unwatched are user-reported completion only, saved with local study data and included in backups. No screen capture or automatic browser monitoring is introduced.

## Authorized 0.9.0 daily workflow

The owner accepted all five proposed features: Today dashboard, spaced repetition, reviewed syllabus-to-plan, a Windows global quick-help shortcut and explicit clipboard Paste, and portable backup/restore excluding keys. Preserve cloud review and held-mic rules; never monitor clipboard/keyboard contents. Only a fixed Windows RegisterHotKey binding is authorized, with Settings disable/conflict handling. Backup files contain reviewed plaintext study data, always omit connection/credential/device/startup/update metadata, never overwrite exports, and merge validated study copies only after a successful protected write. Retain source-private/public-downloads release distribution and the avatar's identity.

## Authorized 0.10.0 combined update

The owner explicitly said “add it all and do the update”: finish all approved course/study, privacy, support, accessibility and avatar features, build/test and publish installers to the public downloads repo. Password-protected portable backups supersede plaintext-by-default; plaintext compatibility and key exclusion remain. Companion sounds default on for new profiles, preserve existing mute, and temporarily mute in Quiet Study; microphone/cloud audio remain separate explicit opt-ins. New native conveniences are local search, Ctrl+K action palette, user-selected document drop/review, weekly dated activity, editable/deletable subjects/topics with Undo, course notes/preferences/glossary/pins/checkpoints, exam/rubric planning, text/vector scratchpad, revision/shared packs, short practice, saved scale and reminder quiet hours. The 20% smaller avatar retains exactly two legs/two feet/zero arms and the GLB; ethereal shading and solar teleport polish are authorized. Read-only bottom-taskbar attachment uses only known taskbar handles. Crash reports are bounded local allowlisted metadata; public issue drafts require explicit review and browser submission. Local text redaction precedes cloud previews and transport guards; strict local-only AI blocks cloud AI. No screen/browser/clipboard monitoring, real-account QA profiles, copied external code/assets or hidden provider calls.

## Authorized 0.10.1 navigation cleanup

The owner accepted the four-action main menu: Continue studying, My courses, Ask Seneca and Settings. Preferences are grouped into Companion, AI & Voice and Privacy & Data. Backups live under Privacy & Data; support, updates and diagnostics under Help & About; course imports/exports under course actions; weekly summary remains in Today. Movement/perch controls are collapsed by default, Ctrl+K preserves access and Ctrl+Comma opens actual Settings. Preserve existing actions, data, privacy boundaries, avatar and updater. Four further student-appeal ideas were requested as suggestions only; do not implement them without subsequent authorization. Publish the tested navigation patch through the established private-source/public-download workflow.

## Authorized 0.11.0 second brain and school day

The owner said “add them” for all six researched knowledge features and explicitly added the “Seneca fits your school day” update: linked notes/backlinks, assignment checklist/board/calendar views, visual study boards, topic/prerequisite maps, portable JSON Canvas boards and a dated learning timeline; plus manual/calendar-file timetables, after-class capture, reviewed catch-up planning and personal accents/resting poses/optional effort rewards. This supersedes the earlier suggestions-only restriction for those features. Use original native Seneca implementations and the openly licensed JSON Canvas format, not copied proprietary/AGPL application code. Keep original student notes/versions separate from attached AI interpretations. Note-specific tutor conversations preserve other drafts; only explicit reviewed sends can use selected note/source context. No global notebook upload, calendar-account access, file-link execution or background AI. Unsupported calendar cases must be visible; planners never alter actual deadlines. Preserve the four-action main menu, existing schema-2 protected data and app/updater identity, backups with all new references remapped, unchanged GLB/icon/license/owner notice, and private-source/public-download release distribution. Signing remains deferred.

## Authorized 0.11.1 macOS support

The owner explicitly requested macOS support, platform-specific updates and distribution in both the original private source repo and the public downloads repo. Keep Windows updater matching only the exact Windows x64 Setup.exe and Mac matching only its arm64/x86_64 ZIP. Mac checks/downloads verify hashes; app replacement is manual for this first release. Preserve all 0.11 student features, cloud review, artwork and licenses. Use macOS Keychain for a local AES-GCM profile key with no plaintext fallback, stable Application Support storage and optional per-user login startup. No Accessibility/screen permissions or copied external code. Native Mac fixtures use disposable profiles and keys; signing/notarization and physical hardware acceptance must be stated accurately. Publishing verified Windows/Mac binaries to public downloads is authorized; source remains private.
