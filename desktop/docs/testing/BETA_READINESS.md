# Beta-readiness support — 0.7

Seneca remains a prototype. User testing is deferred; the following support features are ready for later evaluation.

## Local recovery

- F1: native Help and diagnostics. Ctrl+comma: Settings. Ctrl+Shift+P: pause/resume. Ctrl+Shift+H: home. These require a focused Seneca window; they are not global OS shortcuts.
- Renderer load failure, termination or a 25-second startup deadline exposes a native Retry / Safe mode / Help / Quit window. Retry reloads the view; it does not promise GPU-driver recovery.
- `scripts/windows/safe-mode-windows.cmd` starts software rendering with paused, muted, stationary motion. Existing v0.7 sessions receive quiet recovery instead; quit first to change the graphics backend. Older prototypes use a different instance namespace and must be closed manually.
- Safe mode cancels pending chat, voice and tool work. Cancellation cannot retract already transmitted text/audio or undo a completed approved save/launch. Drafts and history stay in memory. Safe mode is not an isolation sandbox or automatic process restart.

## Diagnostics and performance

Reports are constructed from a fixed allowlist. They contain versions, generic OS, booleans, failure categories, display count/scales and timing/process metrics. They exclude chats, drafts, keys, endpoint/model values, paths, raw errors, titles and microphone identifiers. Reports stay local; Copy report explicitly changes the clipboard. No telemetry or automatic upload exists.

Startup timing begins at Python main entry and ends at the first avatar handshake; it excludes interpreter/OS startup. CPU and RSS refer only to Seneca's Python process. They exclude WebEngine children, GPU memory, total system load and battery drain. FPS is a sampled renderer counter, not a guarantee. Battery saver targets 30 FPS versus 60 normally. Hidden/paused motion has no time catch-up on resume.

A later avatar-only run can use:

```sh
python -m seneca_desktop --soak-smoke qa/my-soak.json --soak-seconds 3600
```

Supported duration is 10–3600 seconds. This changes poses and records bounded own-process samples. It does not exercise real perching, voice, AI, tools or long-session human use. Reports name the actual elapsed duration. Run normal, software and battery cases separately on the target machine; compare idle/active resource use with an OS profiler including WebEngine/GPU processes. No hardware performance thresholds are claimed by this release.

## Source package checks

`scripts/windows/check-release-windows.cmd`, or `python -m seneca_desktop --verify-package`, checks `RELEASE_MANIFEST.json`: file sizes/SHA-256, required assets and legal notices. `--diagnostics` prints a small headless report. These modes start no renderer, audio capture or provider connection.

The manifest is unsigned and shipped alongside the files. It detects accidental edits or incomplete extraction; an attacker can replace both manifest and files. It is not publisher authentication, a signature or an installer check. Frozen EXE verification is not provided. Source development edits require rebuilding the bundle/manifest with `python tools/build_bundle.py`.

## Acceptance still pending

Use WINDOWS_ACCEPTANCE.md for real Windows 11 checks. Real-model tutoring, real microphone/recognizer/system speech, Windows file/Calculator behavior, focus/mixed DPI/perch, long-session stability, total CPU/GPU/memory/battery, frozen packaging and signing remain unverified. Nothing is published by these scripts.
