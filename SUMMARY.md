# Seneca 0.15.0-beta.1 review summary

| PR | Delivered |
| --- | --- |
| [A · First-run fixes](https://github.com/sebasnyc/project-seneca/pull/5) | Motion defaults, saved placement, class name prompt, progress text, Calendar opening hour, and first-run Today. |
| [B · Home](https://github.com/sebasnyc/project-seneca/pull/6) | Today, Classes, Chat, Calendar, linked notes, file attachment, inline topic editing, and a Settings section list. |
| [C · Companion](https://github.com/sebasnyc/project-seneca/pull/7) | One companion bubble, synced draft, local nudge priorities, daily cap, quiet hours, snooze, and expressions. |
| [D · Capture and review](https://github.com/sebasnyc/project-seneca/pull/8) | Capture strip, source filing, saved images, optional local OCR, Undo and Move, and mixed night review. |
| [E · Beta experience](https://github.com/sebasnyc/project-seneca/pull/9) | Five-step setup, local recaps, forgiving streaks, opt-in counters, feedback drafts, What’s new, keyboard focus, and separate source QA entry point. |

## Decisions I made

- Preserve recorded movement preferences because 0.14.1 has no record of whether a stored setting was chosen manually. Use a forward revision inside the existing profile envelope.
- Keep provider presets, transport, request building, keys, and the existing cloud approval flow. Show formatted replies as received from the complete-response endpoint.
- Keep student-owned records from earlier screens. Preserve prior due dates and use the beta review schedule for new grades.
- Register one configurable hotkey preset on each supported OS. Keep screenshots local. OCR runs after the image is saved and uses a locally installed Tesseract.
- Write opted-in aggregate counts locally when no build endpoint is configured. The payload omits student content and identifiers. GitHub feedback screenshots are reviewed and attached by the student in the browser.
- Open stacked draft PRs for review. The stable update channel stays on the stable release.

## Verification

There were 167 Python tests with two platform-specific skips and thirteen passing avatar tests. Ten local Linux smoke suites passed. Native profile checks and exact frozen package checks run on the release matrix.

- Text contrast spot checks were 13.34:1 for ink on ivory, 4.76:1 for ink on gold, and 4.59:1 for teal on paper.
- The 0.14.1 fixture includes three classes, ten notes, two assignments, one chat and five practice items. Open, migrate and resave are covered at every step.
- The nudge fixture covers five class days, priorities, silent class time, focus time, quiet hours, snoozing, and daily limits.
- A native typed capture was saved and verified in a reopened protected fixture in under two seconds. A separate image fixture saved in 0.018 s, was recognized by local Tesseract, and retained its screenshot and text after reopening. Tests also cover class routing, review intervals and backup restore.
- The scripted new-profile interaction took 0.54 s at 100% and 0.55 s at 150% after the renderer was ready. It entered a name, added two classes, skipped AI, saved, and displayed a real next suggestion.
- Xvfb screenshots use a 1920 × 1080 display with synthetic student data. Before and after sets are in the phase directories.

## Windows and bundle size

The four primary application windows are the companion, bubble, Home and Settings. The capture strip is a fifth temporary tool window. Existing supporting dialogs, including AI, voice, import, practice and recovery, can also open.

The web bundle grew from 1,376,681 to 1,377,285 bytes. The 0.14.1 Windows portable baseline is 227,018,444 bytes. The beta Windows portable is 214,011,499 bytes (214.0 MB). The ZIP exceeds the 150 MB target. All three frozen packages passed the release archive check with zero development modules.

## Left broken

- Some older controllers and development entry points remain. The four main Home routes share a window, but the strict app-wide window cap and complete legacy module removal are unfinished.
- Some legacy screens still contain old vocabulary, long forms and embedded copy. The strict central string file, every empty-state treatment and complete accessibility audit are unfinished.
- The tutor transport returns complete replies. Live token streaming would require a transport change.
- Physical cross-app hotkeys, Mac screen recording permissions and assistive-technology testing are pending. Linux cannot verify system keychain or Windows-only updater behavior.


## Screenshots

| Home | Companion and setup |
| --- | --- |
| [Today](docs/beta/e/after/100/today.jpg) | [Companion bubble](docs/beta/e/after/100/bubble.jpg) |
| [Classes](docs/beta/e/after/100/classes.jpg) | [Onboarding · name](docs/beta/e/after/100/onboarding-name.jpg) |
| [Chat](docs/beta/e/after/100/chat.jpg) | [Onboarding · classes](docs/beta/e/after/100/onboarding-classes.jpg) |
| [Calendar](docs/beta/e/after/100/calendar.jpg) | [Onboarding · nudge preferences](docs/beta/e/after/100/onboarding-nudges.jpg) |
| [Capture and filing](docs/beta/d/after/100/capture-saved.jpg) | [First suggestion](docs/beta/e/after/100/onboarding-first-suggestion.jpg) |

[Night review](docs/beta/e/after/100/night-review.jpg) · [100% comparisons](docs/beta/e/after/100/) · [150% comparisons](docs/beta/e/after/150/) · [Before](docs/beta/e/before/)

## Release result

[Download the pre-release](https://github.com/sebasnyc/project-seneca-downloads/releases/tag/v0.15.0-beta.1). Windows x64, Apple Silicon and Intel Mac all came from `9037a3be7c7d3974f9e64c21b9924e4d5d88fcac`. SHA-256 checksums and per-platform build information match all four downloadable binaries. The beta uses a manual install. The stable updater still points to 0.14.1.

[Platform build and QA records](https://github.com/sebasnyc/project-seneca/actions/runs/44476733597)
