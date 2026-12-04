# Project Seneca — Student Prototype 0.16.0

An original student-first desktop companion.

I’m building Seneca to make studying feel a little less solitary: a small animated droid who keeps you company, helps work through questions, and stays out of the way when you need to focus.

His design combines an ancient-futuristic feel with restrained cyberpunk details: ivory armor, antique gold, amber optics, a sun emblem, and subtle cyan circuitry. He has two articulated legs, two feet, and no arms.

**Seneca is a work in progress for Windows 11 and macOS.** Automated checks cover Linux, frozen Windows Server 2022 executables and native Mac app bundles on macOS runners. Physical Windows 11/Mac desktop acceptance remains separate. The repository contains runnable Python source and a Windows packaging workflow for portable and installer candidates.

The ivory-and-gold interface uses Oxanium for titles and Atkinson Hyperlegible Next for buttons, chat and reading. Both fonts load offline. Their licenses are in `THIRD_PARTY_LICENSES`.

**Single-click Seneca** for a quick question or hold-to-talk. Right-click to open **Today**, **Classes**, **Chat**, **Calendar**, or **Settings**. The four study destinations share one Home window and one focus timer. Home keeps its size and position and opens directly to the section I choose.

<p><img src="docs/images/seneca-avatar.png" alt="Seneca ivory-and-gold cyberpunk avatar" width="250"> <img src="docs/images/mainframe.png" alt="Seneca mainframe" width="420"></p>

## Desktop app builds

**[Download the latest Seneca release](https://github.com/sebasnyc/project-seneca-prototype/releases).** Choose the Windows x64 Setup/portable ZIP, Apple Silicon `macOS-arm64.zip`, or Intel `macOS-x86_64.zip`. Windows and Mac select separate update assets; Mac never receives a Windows installer. Both Mac downloads passed their individual frozen-app checks and require macOS 14 or newer. See [Mac setup and acceptance](../packaging/MACOS_PACKAGING.md) for the declared OS minimum and first-launch instructions.

For Windows packaging details, see [WINDOWS_PACKAGING.md](../packaging/WINDOWS_PACKAGING.md). The **Windows package** workflow creates a portable ZIP and per-user installer, then checks the actual standalone and installed executables. Builds remain unsigned prototype candidates, with real Windows 11 acceptance tracked separately.

The app icon uses the friendly tilted-head mark in ivory, gold and charcoal.

## Updating Seneca

Stable Windows and Mac installers are published in [project-seneca-prototype](https://github.com/sebasnyc/project-seneca-prototype/releases). The repository is public, so installers are available without a GitHub account.

Installed Windows copies check for updates shortly after launch and every six hours. They download a newer stable release, verify its GitHub SHA-256 digest, and install after at least two minutes of inactivity, once tutoring, focus, voice and file operations have finished. Seneca saves your data before installation and restarts afterward. **Help & About → Updates** lets you check immediately, install a verified download, or switch automatic updates off. Portable copies use the manual download path.

## Home

Today shows my next step and today's classes, study blocks, and deadlines. Classes puts the overview, notes, files, assignments, and practice together. Linked notebook notes appear inside their class. Chat keeps the full conversation, class picker, and attached sources together. Calendar shows the week and lets me click an empty slot to schedule class or study time.

I can use Ctrl+K to find local actions and Ctrl+Comma to open Settings. Settings groups companion, AI and voice, and privacy and backup. Help & About contains updates and diagnostics.

## Opportunities (proposed, pending owner review)

Opportunities is a fifth Home destination for internships, jobs, research projects and scholarships. **My applications** keeps each one with its organization, link, deadline, status, notes, and a seven-step checklist written for its kind. **Add deadline to Calendar** creates one assignment due at 9:00 AM on the deadline day. **Ask Seneca for help** opens a separate, unsent Chat draft in the Opportunity guide mode; I paste the posting's requirements and Send through the usual reviewed flow. The saved link is never added to that draft.

**Find** builds a search for a fixed list of sites (DuckDuckGo, Indeed, USAJOBS, NSF REU, Pathways to Science, CareerOneStop, Federal Student Aid), shows the exact address, and opens it in my browser only when I click **Search in browser**. Seneca does not fetch, read or rank results, and the guide is instructed never to invent a listing, deadline, eligibility rule, pay figure or link. The sites are US-focused. Opportunities are saved in the protected workspace and included in backups.

## macOS

My Mac builds use the same second-brain, school-day, course and companion features. Expand the matching ZIP and move **Seneca.app** to **Applications**. Each ZIP's README and build-info file state the minimum macOS required by its bundled native libraries. No Python or Node is needed.

Mac profiles stay encrypted under `~/Library/Application Support/Seneca`, with their encryption key in the current user's **Keychain**. Quit and replace only the app when updating; keep the data folder and Keychain item. A new unsigned build may ask for Keychain access again. Password backups are the explicit way to transfer study data between devices and exclude provider keys.

**Help & About → Updates** checks for this Mac's processor-specific ZIP, verifies its size/hash and lets me save it. App replacement is manual in this first Mac release. Windows retains its separate automatic idle installer flow. Login startup can be toggled after moving the app into `/Applications` or `~/Applications`. Windows window/taskbar perching, its global quick-help shortcut and Defender/connection queries are unavailable on Mac; local file hashes remain available.

Mac prototypes are ad-hoc signed, without Developer ID or notarization. If blocked, review **System Settings → Privacy & Security → Open Anyway**; never disable Gatekeeper. No screen-recording or Accessibility permission is required. Live microphone/speech and physical Mac checks remain in [MACOS_PACKAGING.md](../packaging/MACOS_PACKAGING.md).

## Saved connections and data

On Windows, Seneca saves AI/transcription connections, API keys, named chats, drafts, subjects, topics, study documents, assignments, practice decks, note-editor text, study mode/focus duration and companion preferences under `%LOCALAPPDATA%\Seneca`. Windows DPAPI encrypts the complete profile for your Windows account. A previous-save recovery copy is kept. The installer and uninstaller leave this folder alone, so replacing or updating the app retains your data. Restoring a connection never sends a request; voice starts off and interrupted questions return as unsent drafts. Focus time restores paused.

Version 0.7.1 and earlier did not save session data, so enter your connection once after installing 0.7.2. This cannot recover data that was already discarded by an older version. The avatar has a normal taskbar entry and stable Windows app identity; use its icon to restore it or pin it.

## Run from source on Windows

1. Install **Python 3.12, 64-bit**, including the Python launcher.
2. Clone this repository, or download and extract the entire ZIP into a writable folder.
3. Double-click **scripts/windows/setup-windows.cmd** once.
4. Double-click **scripts/windows/launch-windows.cmd**.
5. Seneca appears alone. **Right-click or double-click him** to open the **menu**, then choose **Ask Seneca**. Closing Settings leaves him on the desktop. Running the launcher again restores him and opens Settings.

Node.js is not needed merely to run this build. If rendering fails, use `scripts/windows/diagnose-windows.cmd` to see the error. `scripts/windows/diagnose-windows.cmd --software-rendering` enables software rendering for GPU or virtual-machine troubleshooting.

## Recovery and support

Press **F1** for a separate native Help/diagnostics window, **Ctrl+,** for Settings, **Ctrl+Shift+P** to pause/resume, or **Ctrl+Shift+H** to return home. Shortcuts work while a Seneca window has focus. Settings scrolls on smaller displays. **Battery saver** targets 30 FPS; normal motion targets 60 FPS. Paused or hidden animation does not accumulate catch-up time.

If the renderer fails, a native recovery window offers Retry, Safe mode/Settings, Help and Quit. **scripts/windows/safe-mode-windows.cmd** starts a quiet software-rendered session. It pauses/mutes the avatar and disables automatic movement; pending study, voice and tool work is cancelled. Drafts are retained in the Windows-protected profile. A running session can enter quiet mode, but changing graphics requires quitting and launching again.

**scripts/windows/check-release-windows.cmd** checks the unsigned source-package manifest and prints basic diagnostics without starting the GUI. Diagnostics are allowlisted and stay local; copying a report is an explicit action. See **BETA_READINESS.md** for metrics, limitations and later acceptance work. Unsigned executable packaging is verified on Windows Server 2022; manual Windows 11 acceptance remains in progress.

## Connect an AI tutor

Seneca starts **disconnected**. The avatar and focus timer work without an AI service. Optional voice transcription uses a separate, explicitly configured service. Tutoring uses the provider you configure; Seneca does not generate placeholder answers or connect automatically.

### Guided tutoring and practice

I start with a guiding question. In Chat or the companion reply, I can prepare a hint, step check, worked step, or full solution, then press **Send**. Cloud requests still show the exact text for approval. The local reveal count records completed full-solution requests. **Settings → AI** lets me choose a reply language and keep English technical terms alongside it.

In **Study with me**, Seneca keeps a quiet pose and shows a short check-in when I start and when the timer ends. The companion’s motion-pause setting still works. In **Classes → Practice**, I can mix topics or practice a single deck, think through a guiding question after a miss, and edit generated Bloom levels and answer keys before saving. **Topic actions → View mastery evidence** opens a local estimate based on reviewed quiz attempts. When a reply cites my materials, Seneca shows the passage alongside the claim and flags quotes it cannot match.

The [research basis](../planning/RESEARCH_BASIS.md) explains the design and the scheduler decision. The [test status](../testing/TEST_STATUS.md) records what this candidate has been checked against.

Seneca keeps his original character design with subtle ink contours and shaded ivory panels. Drag him around the desktop, left-click for quick chat, and right-click for the menu. Automatic teleporting is available in Companion settings.

Today, Mainframe and the weekly timetable now have clearer navigation. Regular work windows can minimize and reopen to the same draft.

- **Today** opens Study with me with 15-, 30- or 60-minute sessions, the capture inbox, and live study rooms for classmates on the same local network. Rooms use one-time invites and keep individual practice local.
- **Second Brain** searches checked notes and documents for exact passages, keeps Teach Seneca revisions, and lets me follow or create links on the map after inspecting evidence. **Across classes** suggests connections between two source passages.
- **Course actions** opens the adaptive course path, learning-gap coach, writing studio and interactive concept lab. **Mainframe → Tutor memory** lets me review and select individually saved goals and preferences.
- **Practice** accepts checked notes and documents, pasted passages and exercises from a selected public OpenStax page. I can edit the questions and answer key before saving. **Screen text** takes one reviewed snapshot. Extracting text from it requires local Tesseract, and I can type or paste corrections.
- A reviewed microphone transcript can request Calculator or Notepad on Windows, and Calculator or TextEdit on macOS. Seneca asks before opening or closing an app. On macOS the system may request Automation permission for closing. Voice capture and AI provider sends still use their own review steps.

[Student experience review and remaining acceptance checks](../planning/PRODUCT_REVIEW.md)

### Daily workspace and notes

I can open **Today** directly from the right-click menu. Quick chat keeps **Send** and **Hold to talk** visible and groups setup and navigation under **More**. **Link note** creates a connection I can follow from either note. Typed links keep working when I rename an existing note. Unfinished drafts can stay with separate notes while I switch between them. The map has a connection inspector and native pan, zoom and fit controls.

### Exam and research tools

- **Course actions → Mock exam** prioritizes questions I have not attempted, uses reviewed quiz keys, and keeps the timer and responses when I reopen the window.
- **Course actions → Research library** imports Zotero’s CSL JSON export. I can pick a saved source page, select the exact words and save the quote and reference as a Second Brain note.
- **Course actions → Deadline inbox** compares an iCalendar export against previous deadlines from the same label. New, changed and explicitly cancelled events need individual review.
- **Import a document → Use local OCR** reads selected scanned PDF pages and PNG/JPEG images embedded on PowerPoint slides. It uses my local Tesseract installation and labels text read from images.
- **Settings → Privacy & Data → Encrypted sync** publishes a password-encrypted study revision to a folder I can access on both computers. I review each incoming revision. Independent note edits merge, and competing note edits keep separate conflict copies. Provider keys stay in the protected profile for each device.

### Free cloud tutoring with OpenRouter

1. Create an [OpenRouter account and API key](https://openrouter.ai/settings/keys).
2. Open **Settings → Open Mainframe · Study → AI connection**.
3. Choose **OpenRouter · free models**. Seneca fills in the endpoint and `openrouter/free`.
4. Paste your key and Save. Saving makes no request.
5. Type a question, press Send, review the outgoing context, and approve **Send to cloud**.

The default router chooses an available free model. You can instead enter a currently listed `provider/model:free` ID. This preset rejects paid model IDs and requests zero prompt/completion/request prices without a paid fallback. Free capacity and usage quotas are controlled by OpenRouter; requests can be limited or unavailable. The generic Custom Cloud option remains separate and may use paid models.

Your questions go to OpenRouter and its selected provider after approval. Seneca saves your connection and key in your Windows-protected profile. OpenRouter does not configure voice transcription. See [OPENROUTER_GUIDE.md](OPENROUTER_GUIDE.md) for setup, limits, privacy and troubleshooting.

**Settings → AI → Local tutor training** lets you review saved tutor exchanges and export an encrypted training set. The optional trainer fits a local model adapter using examples you approve. [Local tutor guide](LOCAL_TUTOR.md)

### Local Ollama or compatible server

- Install/start your local model server separately and make an appropriate model available there. Model installation and selection are handled outside Seneca.
- In **Study → AI connection**, choose **Local**.
- For Ollama, leave the base URL as **http://127.0.0.1:11434/v1**.
- Enter the exact installed model name. Save, then write a question and press **Send**.

Other OpenAI-compatible local servers can be configured with their own loopback base URL, port and model ID. `localhost` is normalized to `127.0.0.1`; LAN and external destinations are rejected in Local mode. Local describes the endpoint address, not a guarantee about what an independently installed server does with the text.

### Cloud provider

- Choose **Cloud**, enter the provider's HTTPS OpenAI-compatible base URL, model ID and API key if required.
- Save only configures the client; it makes no connection.
- Each **Send** opens a native preview of the exact text request, model and destination. **Send to cloud** submits it; **Cancel** submits nothing.
- Your API key is placed in the native authorization header, not in the preview, chat payload, renderer or a saved settings file. Provider usage may be billed by your provider.

The endpoint must support POST `<base URL>/chat/completions` with a non-streaming OpenAI-compatible response. Redirects are not followed. TLS validation remains enabled. Connections and keys are saved using Windows protection. The connection panel provides Test, Disconnect, Reconnect and Forget key controls. Testing sends only a short reviewed test prompt; it does not include your chat or documents.

## Student features

### Course videos

**Menu → My courses → Videos → Find topic videos · free** looks for real video metadata on YouTube's public search page using the visible course/topic query. This path needs no API key, paid search service or AI credits. I check a selected result through YouTube before saving it. Search ranking and working links do not establish educational accuracy; I still review the source and explanation. YouTube can block requests or change its pages, so **Search YouTube in browser** and pasting a chosen link remain available. Seneca does not invent replacement links or bypass access challenges. Optional Data API search is separate, under advanced connection controls.

Saved videos open through the official embedded player or my browser. **Mark watched** records my completion locally; **Mark unwatched** reverses it. Opening a video does not mark it completed, and Seneca does not watch my screen or browser history. Status and completion dates stay with my protected workspace and study backups. A manually named link saved without lookup is not described as verified. Live YouTube page compatibility can change; blocked or unsupported responses fail visibly.

- **Clear mathematical notation:** equations display with raised powers, stacked fractions, radicals and mathematical symbols. Plain expressions such as `x^2` are recognized in replies too. Code examples and prices keep their literal characters. Equations render offline; unsupported notation keeps a readable text fallback. Copying and spoken replies use readable text, while the original provider response stays intact in conversation history.
- **Explain:** a clear explanation with a worked example.
- **Guide me:** focused hints/questions that develop your reasoning.
- **Check my work:** inspect your argument or calculation and find unsupported steps.
- **Stop:** abort an in-flight request. Cancellation cannot undo text already delivered to the selected provider.
- **Named conversations:** keep separate chats by subject or project, rename them, switch between them, or delete a conversation. New chat keeps previous conversations in history. Failed/cancelled requests never become completed context for later sends.
- **Focus:** a real monotonic-clock countdown with Start/Pause/Resume/Reset and a completion indication. It can continue while the study panel is closed. It does not control other applications.

Responses are generated by your configured provider and can be wrong. Live-model tutoring quality still needs evaluation. Automated checks use labeled protocol fixtures to verify request handling; they do not evaluate an AI model.

## Today, reviews and keeping my work

**My courses → Today** brings together nearby deadlines, my next study block, a resume-chat button, topics to revisit and a daily review queue. The Today button is also in quick chat. I can set a daily goal of 1–50 distinct review items; it is saved locally. Matches/recall are scheduled for 1, 3, 7, 14, 30 and 60 days. Misses/Again return after 10 minutes and can reappear within the same day. Scheduling uses local practice records, not an AI assessment of mastery. Older practice attempts receive a schedule when I first open the queue.

**Syllabus to plan** uses the reviewed document snapshots I select. It previews the full selected syllabus text before a cloud request, then lets me edit and approve the suggested course, topics, assignment dates and workload estimates. It refuses an oversized selection instead of silently skipping pages. Uncertain dates remain unscheduled; I can set them under **Workspace → Daily plan → Unscheduled assignments**. Import creates a new course and does not overwrite an existing one. I still check dates against the syllabus.

On Windows, **Ctrl+Alt+S** opens quick help from another app while Seneca is running. Settings can switch this shortcut off. If another app owns the shortcut, Seneca reports the conflict and leaves it alone. It uses Windows hotkey registration, with no keyboard hook or background clipboard monitoring. **Paste clipboard** explicitly adds text to the editable draft; it never sends it automatically.

**Backup and restore** exports a reviewed `.seneca-backup` file containing study data, source snapshots, conversations, practice schedules and note drafts. Password protection is on by default using scrypt and authenticated AES-256-GCM encryption. I keep my password separately; it cannot be recovered. I can explicitly export plaintext instead, and older plaintext backups still import. Saved tutor, transcription and Fish keys, connection metadata, devices, startup and updater settings are always excluded. Text I typed or imported may still contain personal information, so I can review it before saving. Export never overwrites another file. Restore validates the file, adds separate copies with new IDs/source labels, preserves original conversation text and per-reply source quotes, keeps my existing work and connections, and saves with Windows protection before changing the active workspace. Restored note drafts appear as separate conversations. Plain study data and the protected merged profile are limited to 16 MiB; the encrypted portable envelope is limited to 24 MiB. Duplicate copies are intentional when importing the same backup twice.

## Second brain and a school day that fits

**Classes → Notes** opens Second Brain. I can write Markdown with live math, paste images, link notes with `[[Title]]`, filter by folder or tag, and search my notebook offline. The constellation graph opens real note links. I can import an Obsidian vault and export a Markdown ZIP. Encrypted sync keeps separate conflict copies when two devices edit the same note. [Second Brain guide](SECOND_BRAIN.md)

My original note and up to 19 recent saved versions stay separate from explicitly attached tutor interpretations. AI interpretations display through Seneca's existing offline math formatting. **Ask tutor** opens/resumes a note-specific conversation with my chosen note excerpt and attached sources. Other chats and drafts stay saved. Sending to cloud AI still requires the existing exact privacy review; the entire notebook is never automatically supplied. Unfinished note drafts are retained locally, including temporarily empty/duplicate titles. Notes support 40,000 characters, with larger unfinished drafts supported up to 500,000 characters for splitting into notes.

**Boards** provides native movable text cards/groups, directional labeled connections and Undo. It imports/exports a bounded subset of the open JSON Canvas 1.0 format: up to 100 cards and 300 connections per board, with a 512 KiB exchange-file limit. Imported file/link cards remain inert references; Seneca never opens or fetches their targets. Markdown exports include the chosen note rather than AI interpretations. Canvas exports show exact contents before saving and never overwrite existing files. These boards/maps are original Seneca implementations; no Notion, Obsidian, AppFlowy, Excalidraw or Cytoscape application code is bundled.

**Timeline** shows the latest 300 dated note/import/edit, check-in, attached-interpretation, focus and assignment records. Underlying records remain saved; older undated data is not given invented dates. Student notes and AI interpretations are labeled separately.

**My courses → Plan → School day**, or **Today → School day**, brings together a timetable, after-class check-in, assignment views and a catch-up planner. I can add dated weekly classes manually or review a selected `.ics` file. File imports cover the next 16 weeks; common daily/weekly recurrence, weekday/week-start rules, exclusions and IANA timezones are supported. All-day events, unsupported recurrence and changed individual occurrences are reported for manual review rather than guessed. No calendar-account access or background synchronization is involved. I can associate imported class series with courses and edit individual meetings. Seneca stays quiet during scheduled classes by default. Change this in Settings → Notifications.

An after-class check-in saves what clicked, what is unclear and my next step as my own dated connected note. The unfinished form is saved too. Assignments share one underlying list across checklist, draggable status board and calendar views; due days are highlighted. Manual changes to status/dates remain under my control.

The catch-up planner uses the available hours and daily time budget I set. It avoids classes with a ten-minute buffer and includes short breaks. It previews replacement unfinished blocks, leaves completed blocks and actual assignment deadlines intact, labels overdue work as late, and reports work that cannot fit. Nothing is applied until I approve. Starting a planned block uses the existing focus timer; completion updates the linked block. Manually reported completion is distinct from measured focus time. Approving a rebuilt plan resets any paused assigned focus block, as shown in the preview.

In **Settings → Appearance**, choose **Match windows** under **Seneca’s colors** to recolor his shell, trim and lights with the window theme. You can also give him a separate theme, such as **Seneca Ivory**, and keep it while switching window themes.

**Settings → Companion → Personal touches** offers gold, cyan and pearl optic accents, a saved favorite resting pose and optional effort milestones. Milestones reflect saved activity and respect quiet and reduced-motion controls.

All new notes, links, boards, classes, captures and blocks are saved in the existing Windows-protected profile and validated password backups. Restore remaps identifiers and retains the current workspace/drafts, importing unfinished drafts as separate note copies when needed. Shared course packs still exclude personal second-brain/school-day data by default. Local organization/planning requires no paid API; optional tutor use follows my existing provider settings and review.

## My course home and a quieter companion

**My courses** keeps topic notes, an editable glossary, pinned tutor answers, learning preferences and a “continue here” checkpoint together. Practice includes unsent study templates and short sets. I can plan exam study blocks, check my own rubric criteria, and work in a local text/drawing scratchpad. Revision packs export as Markdown; shared study packs exclude chats, personal progress, notes, drawings, assignments and source snapshots by default, and are reviewed before saving. Topic activity and XP remain separate from mastery.

The workspace can rename or delete subjects/topics. Deletion previews what is removed, retains linked study material unfiled, and offers Undo until the next deletion or exit. **Weekly study summary** totals dated practice, completed focus minutes and assignment completions; it does not invent dates for old records. **Search my study material** searches local notes, conversations and document snapshots without a network request. **Ctrl+K** opens searchable actions. Dropping one supported study document onto Seneca opens the existing import review; it never uploads automatically.

Seneca is 20% smaller and can perch on a bottom Windows taskbar through Settings. Softer ivory/gold shading and a solar teleport ring preserve his two-legged, armless design. Gentle companion sounds default on for new profiles, with a remembered mute; microphone and speech remain separate opt-ins. **Quiet Study** temporarily mutes the companion, suppresses reminders and stops roaming/pointer tracking. Reading controls offer 100–150% text sizing, reduced motion and saved reminder quiet hours.

## Privacy and problem reports

Recognizable sensitive text is redacted locally before the exact cloud AI preview; original history stays in the protected profile. Detection includes known saved keys, common identifiers and my additional private phrases, but cannot recognize every private name or context. **Local-only AI** blocks cloud tutoring, speech and transcription when I need a strict boundary. Cloud recordings default off because audio cannot be redacted before transcription; I must enable reviewed cloud uploads separately under Privacy.

**Voice → Set up transcription** suggests Groq's free tier, `https://api.groq.com/openai/v1` and `whisper-large-v3-turbo`, with a separate Groq key. Provider quotas apply. Reusing a compatible tutor connection is explicit; OpenRouter transcription is a separate, potentially paid model and is not the free default. Saving never records or sends audio.

**Report a problem** keeps bounded, sanitized error metadata locally. I can review it, add protected reproduction notes, delete it, or explicitly open a public GitHub issue draft. Opening the browser does not submit the report. No raw exception values, local paths, chat, documents, API keys or recordings are automatically collected or uploaded.

## My daily study workspace

Open **Settings → Student workspace** (also available from quick chat). I can create subjects and individual topics, keep a named conversation for each topic, and use four connected tabs:

- **Subjects / progress:** track Review, Practice and Explain activities per topic and across each subject. Confidence is my own rating. Optional XP and milestones reward distinct activities without repeated awards for toggling a checkbox. These measures do not claim academic mastery.
- **Documents / citations:** choose a local text PDF, PowerPoint `.pptx`, Markdown or text file, review extracted text, then explicitly attach its snapshot to a chat. Each reply’s Sources view retains the actual excerpts supplied to the tutor, with stable source/page labels and warnings for missing or unsupported citations. Retrieval uses bounded text matching; a citation is a reference to inspect, not proof the answer is correct.
- **Daily plan:** add assignments and deadlines, choose a time budget, and turn the plan into focus blocks. Completing a timer records time spent; marking an assignment done is my decision. Optional deadline reminders work while Seneca is running.
- **Practice:** create or import quizzes and flashcards, review and edit generated items before adding them, and revisit misses. Answer-key matches, whether the key was reviewed, and self-reported flashcard recall stay separate from topic activity progress.

Document reads are local and limited to a chosen range of at most 50 pages, slides or 80-line text sections. Files are limited to 32 MiB and extracted text to 500,000 characters. Scanned PDFs, images, slide graphics, embedded objects and OCR are not supported. No entire file is automatically uploaded: a tutor request shows the actual selected excerpts in the cloud preview. Removing a snapshot does not erase excerpts already retained in conversations. The protected profile has a 16 MiB limit; failed saves are reported and block update installation.

Version 0.8 reads the 0.7.2 protected profile and migrates its chat into named history. Keys, drafts and preferences remain outside the application folder through installation. Older app versions cannot read the new schema; avoid opening an older version after migrating. Forgetting the tutor key also refreshes the recovery copy.

## Voice, startup and local security

Quick chat’s **Hold to talk** uses the same explicit recording and transcription review as the full Voice panel. Select **System default** or an available speaker in **Voice & speakers**. Speech starts off at launch. Native system voices are available offline; routing them to a selected output uses Windows System.Speech, so some installed voices may require another voice or the default output.

Optional **Fish Audio** speech uses a separate saved Fish key, a documented model and an optional voice/reference ID. Review the exact speech text before each cloud request. This does not enable voice cloning. Provider charges, free quotas and availability depend on Fish Audio; the app does not guarantee free service. Tutor, transcription and Fish connections are independent. No microphone, voice or speaker data enters the avatar renderer.

Installed Windows copies can **start at sign-in**, with a toggle in Settings and the first-run guide. Source and portable copies do not register startup. The setting uses only the current user’s Windows Run entry; uninstall removes Seneca’s entry and preserves saved data.

The original **Local security terminal** supports only `help`, `hash`, `security`, `connections`, `clear` and `stop`. It reviews a selected file before computing SHA-256, reads Windows Defender/firewall status, or displays bounded local interface and established-connection information. These actions stay local and are read-only. The terminal is not a general shell and is never controlled by tutor responses.

## Seneca on his own

No header, footer or settings buttons surround the character. Right-click or double-click Seneca to open a separate **Settings** window. It contains Study, motion/sound toggles, movement previews, teleporting, perching, home/reset, retry and Quit. Drag the avatar to move him. The tray menu also provides recovery when a usable tray is available; launching again opens Settings. Closing Settings does not close Seneca.

I want Seneca to feel expressive without losing his mechanical character. His cel shading uses flat shadow bands and outlined forms, while springy head/body motion and small follow-through movements give him a more illustrated feel. His binocular head, sun emblem and two-legged silhouette remain central to the design.

## Teleporting and expressions

**Teleport around the desktop** starts on. Seneca can relocate to safe positions across connected displays about every 25–50 seconds, with a stretch/pinch, disappearance and eased reappearance. The initial wait is 30 seconds. **Teleport now** works on demand. He stays fully inside each monitor's available work area.

Automatic teleporting is suppressed while paused/hidden, perched/selecting a perch, thinking, in a focus session, or while Study/Settings/the tray menu is open. Dragging postpones the next move. Pause freezes an in-flight teleport; Resume continues it. Return home, dragging and Retry cancel the effect safely. Turn off teleporting in Settings to keep him in one place.

Expressions continue automatically: occasional glances, a quiet idle posture after 75 seconds without pointer attention, and renewed attention on pointer movement or Study typing. Seneca keeps his eyes open between normal brief blinks, including when the pointer is still. Focus stays quiet; actual thinking/success/error events drive expression cues without exposing prompts or keys to WebEngine. No system-wide keyboard tracking is used. Sound starts off; automatic expressions and teleports make no unsolicited chirps. Avatar pause does not cancel an AI request—use Study's Stop button.

## Perching on Windows

Choose **Settings → Perch on a window…**, then click the target application's title bar within 15 seconds. Seneca waits for your selection and resumes motion for the seated transition. Place that window low enough to leave room for Seneca above its top edge.

Seneca follows the selected window as it moves or resizes. Windows spanning monitors use the visible portion of the top edge on the selected monitor. Brief geometry interruptions have a recovery period, and status messages distinguish unavailable geometry, hidden/minimized windows and insufficient headroom. Dragging Seneca, previewing a movement, or choosing Return home detaches him. A persistently lost or minimized target returns him home.

Only the selected window's read-only geometry/visibility/process identity is queried; no titles, enumeration, hooks or control of other applications. **The Windows API path still needs verification on Windows 11.** Linux native tests use a labeled geometry fixture, not a real foreign-window perch. The selection button is disabled on Linux. Taskbar anchors and per-pixel click-through remain unimplemented; transparent avatar margins can receive clicks.

## Opt-in voice

Open **Settings → Open Mainframe · Study → Voice…**. Configure a separate compatible transcription service, enable push-to-talk and choose a microphone. Hold to record (maximum 20 seconds), release, then review/listen before uploading. The transcript becomes an editable draft; you still press Send to ask the tutor. Cloud text requests retain their exact-text preview.

Spoken replies start off. Enable **Read new tutor replies aloud** to use an installed system voice. Stop voice interrupts playback/capture/transcription; starting push-to-talk also interrupts speech. Closing Voice switches voice off. No background listening or automatic voice commands are included. See **VOICE_GUIDE.md** for setup, privacy and hardware requirements. Ollama chat alone does not provide transcription.

## Reviewed study tools

Open **Settings → Open Mainframe · Study → Tools…** to read one chosen local UTF-8 text/Markdown file into a preview, add its reviewed snapshot to the draft, create a new note from edited text, or review a Windows Calculator launch. Every file/app action requires a fresh exact-action approval; existing files are never overwritten. Cancel and a session-only activity log are included.

Tools do not invoke AI, upload files, execute model instructions, run shell commands or control other apps. Reading/adding text never sends it to a tutor automatically; cloud text requests still show their exact outgoing context. See **TOOLS_GUIDE.md** for limits and **TOOLS_POLICY.md** for the permission boundary. Calculator is Windows-only; its actual Windows launch remains pending validation.

## Privacy and scope

Chat, settings, keys and note-editor drafts are saved in a Windows-protected local profile; the tool activity log and audio remain session-only. Approved note exports are explicit file writes. No telemetry, automatic tutoring request, background microphone capture, screen capture, unrestricted file/app access or computer control is included. File tools and the fixed local security commands are explicitly scoped and reviewed. Microphone capture and speech are available only through the explicit Voice opt-in controls. Audio stays in memory and is sent for transcription only after recording review; no audio or keys enter the avatar renderer. The renderer loads only packaged assets through a restricted local Qt scheme. Chat/transcription requests still require their respective Send/review action. The native updater separately checks the fixed public release channel and downloads verified installers. Closing an active study request cancels it; quitting closes the whole app.

## Verification and development

```sh
cd desktop
python -m venv .venv
# Activate it, then:
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m seneca_desktop
```

Optional web development requires Node 20+:

```sh
npm ci
npm run check
npm run test:avatar
npm run build
```

Run **scripts/windows/test-prototype-windows.cmd** for the Python and native integration checks. The student smoke uses a clearly labeled temporary loopback HTTP fixture and never a live cloud account. The voice smoke uses synthetic audio/microphone/speech fixtures and never opens a real microphone. The tools smoke uses disposable files and a labeled launcher fixture, not user files or a real Calculator launch. `--software-rendering` can be passed to the test script for troubleshooting.

See **TEST_STATUS.md** for exact results, **PROTOTYPE_SCOPE.md** for scope, **ARCHITECTURE.md** for boundaries, and **WINDOWS_ACCEPTANCE.md** for unverified Windows checks. `scripts/windows/build-windows.cmd` is a recipe to run on Windows; portable/installer build instructions are in **WINDOWS_PACKAGING.md**.

## License

I created Seneca’s original art and hold the rights to it. Original Seneca project content is licensed under the [PolyForm Noncommercial License 1.0.0](../../../LICENSE.md). The required copyright, project-credit and artist notices are in [NOTICE.txt](../../../NOTICE.txt).

Third-party components retain their own licenses; see `THIRD_PARTY_LICENSES`. Separately installed dependencies also retain their respective license terms.

### Native development checks

Use `python -m seneca_desktop.dev_main --help` for the source-only smoke suites. The packaged beta keeps the normal launch, recovery, and diagnostics options.
