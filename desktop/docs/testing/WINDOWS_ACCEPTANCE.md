# Windows 11 acceptance — pending

Manual Windows 11 acceptance below remains pending. Automated Windows Server 2022 checks passed for the actual frozen portable app, native/student/synthetic-voice modes, silent per-user installation, an actual 0.7.0 → 0.7.1 in-place upgrade, installed-app package checks and uninstall with an untracked note preserved. See WINDOWS_PACKAGING.md and qa/windows-package-verified/ and qa/windows-updater-verified/ for provenance. These checks do not establish real desktop perching, DPI, tray, hardware audio or live-provider quality.

- [ ] Setup creates the local Python 3.12 environment; launch works from a folder containing spaces.
- [ ] The avatar appears with the approved drawn style and a transparent background; no white rectangle or invisible renderer.
- [ ] Initial show does not interrupt typing in another app. Avatar dragging works.
- [ ] Every Settings preview works; rapid sit/hop/dance interruption stays coherent. Pause freezes pose and blink, then resumes.
- [ ] Sound starts off. Opt-in chirps work; mute immediately stops scheduled/current notes.
- [ ] Tray icon appears. Hide/show works. Relaunch shows the existing companion rather than starting a duplicate.
- [ ] Reset position recovers the window. Check taskbar positions, screen edges and secondary monitors with negative origins.
- [ ] Check 100%, 150%, 200% DPI, mixed-DPI monitor moves, display removal and sleep/resume.
- [ ] Quit via × and tray fully exits, including QtWebEngineProcess. GPU failure still leaves retry and quit usable.
- [ ] `scripts/windows/smoke-test-windows.cmd` passes and produces qa/windows-native-smoke.json.
- [ ] `scripts/windows/build-windows.cmd` succeeds; the complete dist/Seneca folder runs on a separate Windows user account.

The selected-window perch is an implementation preview, not Windows-certified. Taskbar attachment and per-pixel click-through are not implemented. The real tutor requires an explicitly configured provider and has not been evaluated with a real model here.

Student prototype additions (also pending on Windows):

- [ ] Study opens beside the companion without covering its controls; close/reopen works.
- [ ] Local provider configuration uses the installed model's exact ID; no network request occurs on Save.
- [ ] A real configured model answers a study question; manually assess correctness and mode behavior.
- [ ] Stop remains responsive while a slow model is running; failed/cancelled turns do not enter later context.
- [ ] Every cloud Send shows exact context/destination and Cancel sends nothing.
- [ ] API keys stay out of preview, avatar bridge and saved files.
- [ ] Focus counts down, pauses/resumes/resets and completes across a normal study session.
- [ ] scripts/windows/test-prototype-windows.cmd passes; its local fixtures are not reported as real AI evaluation.

Standalone/cel/teleport/perch update (pending Windows):

- [ ] Seneca has no visible header/footer/buttons. Right-click and double-click open Settings; closing it leaves him visible. Relaunch opens Settings for recovery.
- [ ] All Settings toggles stay synchronized; sound starts off. Quit remains available after rendering failure.
- [ ] Cel tones/outlines preserve the approved head/eyes/sun emblem, two legs/two feet and zero arms through all poses. Head squash/stretch and follow-through remain restrained.
- [ ] Teleport now visibly disappears, moves and reappears; free roaming reaches safe positions on all screens and never steals focus. Check mixed DPI and negative origins.
- [ ] Pause freezes a teleport; Resume continues. Drag/Home/Retry cancel without leaving Seneca invisible. Turning roaming off prevents future automatic relocations.
- [ ] Settings/Study/focus/thinking/perching/hiding suppress automatic relocations. Check a full study session.
- [ ] Perch selection waits up to 15 seconds for an external application. Own windows/desktop/taskbar are not accepted. Timeout gives a visible reason in Settings.
- [ ] The reported window-unavailable failure no longer occurs merely from differing display aliases. Verify actual Qt names and DWM bounds on the affected machine.
- [ ] Selected-window move/resize keeps hip contact at the top edge; the sitting transition does not prematurely detach using old standing geometry.
- [ ] Brief resize/DPI query failures recover; persistently minimized/closed/cloaked targets return home after one second. Messages explain the cause.
- [ ] Window spanning monitors uses the visible segment on the matched display. Check maximum/minimum windows and 100/150/200% DPI, monitor changes and sleep/resume.
- [ ] Edges too close to the screen top/bottom are refused with an actionable room message. Drag/manual preview/Home/Retry leave the perch safely.

The native smoke's perch sequence uses synthetic geometry on every OS. Passing it does not replace these real-window checks. Taskbar anchoring and per-pixel click-through remain unimplemented.

Voice 0.5 (pending actual Windows device/service validation):

- [ ] Voice starts with capture/speech disabled; no device is opened or request made on launch/configuration.
- [ ] Input selection and refresh reflect actual microphones. Denied permission, missing/unplugged device and incompatible formats give an actionable error.
- [ ] Hold records only while explicitly held, with visible red elapsed indicator; release captures the final syllable. OS permission prompts cannot start late capture after release/cancel.
- [ ] Capture stops at 20 seconds. Focus loss, Stop, Voice/Study close and Quit stop it and discard unsent audio; no audio file is written.
- [ ] Review Listen plays only the recorded clip; Cancel makes no upload. Cloud review shows actual endpoint/model/duration/size and keys remain excluded.
- [ ] A real compatible transcription service returns accurate text into the existing draft; no tutor request is sent automatically. Bad/slow service, TLS/HTTP errors, redirects and Stop are disclosed; no stale results enter the draft.
- [ ] Configure and evaluate a real tutor separately; voice does not change the cloud exact-text preview.
- [ ] Installed system voice selection, spoken reply, Read last reply, mute checkbox and Stop work on the actual output. New recording interrupts speech. Closing Voice switches speech off.
- [ ] Check listening/speaking/thinking transitions, pause behavior and suppression of roaming during voice activity; no raw audio/text/keys reach the renderer.
- [ ] Run scripts/windows/test-prototype-windows.cmd; its voice test uses synthetic data/adapters, not a real microphone or recognizer.
- [ ] Build with PyInstaller on Windows and confirm Qt Multimedia/TextToSpeech plugins and installed voices work on a separate user account.

Reviewed study tools 0.6 (pending real Windows path/API validation):

- [ ] Study → Tools opens separately without touching a file/app or configuring an AI provider.
- [ ] Choosing .txt/.md reads metadata only until Read approval. Cancel causes no submitted read; approved UTF-8 text appears only in preview. Changed/oversized/binary inputs are refused.
- [ ] Add imports exactly the visible snapshot into the existing draft without replacing typed text, truncating it, sending a request or executing text. Cloud preview includes only the context selected for Send.
- [ ] New-note review shows exact path and contents. Cancel creates nothing; approval creates exact UTF-8 bytes. Existing/raced destinations, Windows device names and alternate data streams are refused without overwrite.
- [ ] Check Unicode filenames, local drives, junctions/symlinks, cloud placeholders, UNC/mapped network paths, protected directories, file/folder changes and Windows directory-handle cleanup.
- [ ] Cancel an action and close Tools/Study during a review/worker. Read snapshots are discarded; a committed save or accepted launch remains reported accurately. Quit remains recoverable.
- [ ] Calculator approval resolves the real system calc.exe with no arguments/shell. Cancel launches nothing; accepted start is logged as Launch requested rather than a guaranteed visible app. Verify actual Calculator window on this machine.
- [ ] Activity keeps the last 200 metadata-only events in memory. No notes, source contents, audio or keys enter it or the renderer. Unsaved note editor and activity clear on app exit.
- [ ] scripts/windows/test-prototype-windows.cmd passes; its Calculator backend is a synthetic launcher fixture, not a real app launch.

## v0.7 beta-support checks (pending)

- Check application-local F1/Ctrl+comma/Ctrl+Shift+P/Ctrl+Shift+H with avatar, Settings and Study focused; verify ordinary typing in another app is unaffected.
- Check scrollable Settings, visible keyboard focus and Help at small work areas and 125–200% DPI.
- Exercise genuine renderer termination/load failure and Retry; ensure native recovery remains usable, without stealing focus during ordinary typing. Test startup timeout and Quit.
- Start safe mode both fresh and against an existing v0.7 session; verify work cancellation, preserved drafts, muted/paused stationary state and the fresh-process graphics limitation.
- Run scripts/windows/check-release-windows.cmd on an untouched source extraction, then a disposable modified copy. Verify missing/modified files fail truthfully. Verify packaged license/notice files.
- Measure normal/battery/hidden/paused behavior, startup, long sessions and total Python/WebEngine/GPU resource use using a Windows profiler. The short Linux harness does not validate battery or hardware performance.
- Build and run the Windows EXE separately; validate dependencies and legal files. Signing/installer/update behavior is not implemented or certified.

## Ivory/gold cyberpunk interface

Pending Windows 11 validation: Roguepunk headings/buttons and Oxanium body rendering; 100/125/150/200 percent DPI; keyboard focus and checkbox visibility; Settings scrolling to Retry/Quit/Back; provider/request/action/audio review text; dark transcript selection and placeholder contrast. Linux offscreen renders do not certify Windows display behavior.

## Cyberpunk avatar and Minecraft font

Pending on Windows: Minecraft body text at 100/125/150/200 percent DPI, long equations/Unicode fallback, readable font sizes and review text; new surface accents during head turns, blinking, dance, seated support and teleport; resource/performance measurements with eight additional batched detail meshes. No Windows verification or performance guarantee is claimed.

## OpenRouter text tutoring

Pending Windows/live-account checks: real OpenRouter key acceptance, free-model capacity/quota handling, response quality, text/font layout and visible cloud approval flow. Development used dummy-key native transport adapters, a loopback HTTP fixture and offscreen dialogs; it did not call a live AI model.

## Response formatting

Pending target checks: Minecraft body text and system math-glyph fallback at mixed DPI; fractions/powers/Greek symbols in the formatted conversation; long tables/code scrolling and selection/copy; real installed system voice with cleaned replies. Native Linux fixtures do not establish speech pronunciation or Windows display acceptance.

## Typeset math and idle eyes

Pending Windows checks: equation sharpness and baseline/line spacing at 100–200 percent DPI, copy/paste and screen-reader image alternative text, cached-resource memory release across New chat, Matplotlib Agg/fonts in a frozen build, and long idle appearance with normal brief blinking. The Linux native idle check and actual-GLB simulation are separate from Windows certification.

## Windows build candidate checks

Automated packaged-app checks are run on Windows Server 2022, not a Windows 11 desktop. Before treating a build as accepted: install/launch/uninstall on Windows 11; inspect the taskbar/Start menu icon and optional shortcuts; check native UI, perching, multi-monitor/high-DPI recovery and long-session behavior; reconnect OpenRouter with your own key; separately check real microphone/transcription/system speech. Code signing remains absent. See WINDOWS_PACKAGING.md for artifact provenance and automated QA scope.

## 0.7.2 persistence, taskbar and public updates

Automated Windows Server 2022 checks passed for the actual normal qwindows HWND and AppUserModelID, real current-user DPAPI profile protection, separate-process restoration, installer replacement and profile retention after uninstall. The frozen updater successfully downloaded and hash-verified the actual public 0.7.2 installer using an explicitly older-version comparison fixture, without installing. See TEST_STATUS.md for exact runs and reports.

- [ ] On Windows 11, confirm the avatar taskbar button appears, minimizes/restores correctly and can be pinned using the new shortcut identity. Check ordinary and elevated app focus without unwanted activation.
- [ ] Enter a real provider key once, quit/relaunch and verify the connection restores without a request. Check restored chat, draft, note editor, preferences and paused focus time.
- [ ] With a genuinely newer release, observe the complete automatic idle install/restart on Windows 11 and confirm saved data is retained. Test the disabled toggle, busy timer/voice/tool gates and a failed save.
- [ ] Check no-network, GitHub rate limits, interrupted downloads and Windows reputation/security dialogs on the target account. Portable installs retain manual update behavior.

## 0.8.0 manual follow-up

Check single click versus double click/drag; quick controls and reply placement across mixed-DPI monitors; real held microphone/transcription; selected physical speakers and system voice compatibility; Fish key/model/voice quality; installed sign-in startup toggle and uninstall; Defender/interface permissions on the student's device; real scanned/text PDF and class slides; full interactive idle update/restart while preserving chats, source snapshots, keys and workspace data. CI fixtures do not certify these interactions.

## 0.9.0 follow-up

Check Ctrl+Alt+S from other applications, conflict handling and disabling/re-enabling, tray-hidden recovery, and cleanup on Quit. Verify Today on a smaller/mixed-DPI display; syllabus dates against real class calendars; review queues across local midnight/timezone changes; backup transfer to another Windows account/device with connections excluded. CI scheduling/backup fixtures do not evaluate real model syllabus accuracy or physical keypress delivery.

## 0.10.0 hands-on checks

- Windows 11 taskbar perch on bottom, auto-hidden, secondary-display and mixed-DPI taskbars; verify click access and recovery after taskbar changes. Side/top taskbars are not supported.
- Readable Oxanium buttons, text scaling, scrolling, new smaller avatar and solar teleport with reduced motion.
- Groq free-tier live transcription, device playback and Fish Audio quality after explicit privacy/voice opt-ins.
- Live YouTube search/page compatibility and official embedded playback; browser/manual fallback when blocked or embedding unavailable. Link availability and educational accuracy remain separate.
- Cross-app physical hotkey delivery and automatic idle updater restart; frozen/installer fixtures do not replace these physical checks.

## 0.11.0 school-day hands-on checks

- Physical dragging on assignment columns and visual study cards, keyboard navigation and scrolling at 100–150% scaling.
- Real school/provider calendar exports, supported recurrence and device-timezone/DST transitions; review visible unsupported-event warnings before importing.
- Favorite-pose/accent appearance, optional milestone notices and class quiet boundaries alongside manual quiet/reduced-motion settings.
- Ordinary student note/edit/reopen/backup use over longer sessions. Native fixtures use synthetic records and do not certify every third-party calendar dialect.
