# Seneca 0.18.0

- Added **offline textbook packs**: install any of 59 free OpenStax books (64 titles, from Calculus and Chemistry to Psychology and U.S. History) from **Settings → Textbooks**, and Seneca adds the most relevant passages to tutor answers with citations like `[T1 p.42]` and each book's license. Search runs fully offline with no GPU or AI model needed.
- Seneca now sizes textbook context to your computer and suggests a local model size (cloud, 3B, 7B or 14B) from its memory and CPU cores.

# Seneca 0.17.0

- Clear **STEM notation rendering** across math, chemistry (`\ce{2H2 + O2 -> 2H2O}`, `\pu{9.8 m/s^2}`, ionic charges, equilibrium arrows), and physics (`\ket{\psi}`, `\bra`, `\braket`, `\hbar`, `\dv`, `\pdv`, `\vec`, `\nabla`, vectors, isotopes, stacked fractions) on desktop Chat, desktop Quizzes, mobile KaTeX, and web `/study`.
- Fixed **Start study block** so triggering a block opens **Today** when needed, reveals the live **Active study block** banner, and keeps timer controls visible.
- Wired **Quizzes** (FSRS queue, citation-grounded Edge Function quiz generator, Weak Topics drill, and offline sync) into Home, **Import BibTeX / RIS citations…** into Second Brain notes, and **Sync with Phone (E2EE Vault)** into **Settings → Account**.
- Updated official release staging to attach the built Android `.apk` alongside Windows and macOS installers.

# Seneca 0.16.9

- Added the **Quiz Engine & FSRS** workflow across web and mobile (Supabase Edge Function generation, chunk-cited questions in `mcq`, `short`, `cloze`, and `true_false` formats, Weak Topics view, and full offline review sync).
- Added the desktop **E2EE `phone_sync` client**, **Python FSRS scheduler**, and **BibTeX/RIS citation importer**.

# Seneca 0.16.8

- Use **Type** and **Hold mic** below the avatar to open quick chat or start push-to-talk. Click Seneca to see his dance.
- Seneca greets you the first time the device comes online and can show occasional study check-ins. Change check-ins under **Settings → Notifications**.
- **Settings → AI** lets you turn off the preview for regular cloud chat. Requests with selected sources, memory, or detected private text still show a preview. Audio still has its own review.

# Seneca 0.16.7

- Added **Engineering Assistant** mode (**Projects** in Home, **Engineering** in Chat, and **Engineering assistant** in the companion menu & `Ctrl+K` palette) with 13 curated offline starter blueprints covering software, websites, APIs, embedded/IoT, PCB/hardware, robotics/mechatronics, CAD/mechanical, and civil/environmental projects.
- Added the **AI Project Builder** tab connected directly to Seneca's active LLM connection (local or cloud with privacy redaction and send preview), allowing users to describe any project across engineering disciplines, generate a tailored Markdown guide, extract a build checklist, save it locally, or hand off to Chat.
- Includes prerequisites, starter stacks, folder/system layouts, step-by-step build guides, pitfalls, curated official docs links, theme-aware guide rendering across all Appearance themes, and Markdown export.

# Seneca 0.16.6

- Desktop update checks and installer downloads now use the prototype repository. Install this version once to move an older copy to the new feed.
- Published stable desktop releases use the existing Windows and macOS package formats and GitHub SHA-256 verification.

# Seneca 0.16.5

- Open **Opportunities** in Home to track internships, jobs, research projects and scholarships, each with a deadline, status, notes and a seven-step application checklist.
- **Add deadline to Calendar** adds one assignment due at 9:00 AM on the deadline day. **Find** shows the exact search address before opening your browser.
- **Ask Seneca for help** opens an unsent Chat draft in the **Opportunity guide** mode. The guide works only from the posting details you paste.
- Cloud Study and local tutor training are included in the same app.

# Seneca 0.16.4

- Open **Settings → AI → Local tutor training** to review saved question-and-answer pairs, remove personal details and export a password-protected training file.
- The optional Python trainer fine-tunes a local model on your device. Connect it through the existing **Local** AI connection.

# Seneca 0.16.3

- Cloud Study syncs notes and assignments you create or copy into your Seneca account.
- Open **Settings → Account → Cloud Study** to use the encrypted offline library. Open **Study** on the website to edit the same items.
- Competing edits are saved as conflict copies. Review them alongside the current version.

# Seneca 0.16.1

- Sign in from desktop Settings → Account. Open the website from the same panel to manage your account.
- Text size syncs between signed-in devices. You can change it offline and let Seneca sync on reconnect.
- The website provides downloads, account access, data export and cloud account deletion.

# Seneca 0.16.0

## Second Brain

- Write Markdown offline in **Classes → Notes** with live math, code highlighting, image paste, folders, tags and searchable text.
- Type `[[` to link a note. Follow backlinks or explore the constellation graph. The graph keeps its selection and zoom when you switch themes.
- Import Obsidian vaults and Markdown files. Export notes, drafts and images together in a Markdown ZIP.
- Use **Ask your notes** to find passages locally. You can review the excerpts before asking Seneca to cite them.
- Encrypted shared-folder sync merges edits to different notes. When two devices edit the same note, you get both versions, including a copy labeled **Title (conflict)**.

## Guided Tutor and practice

- Prepare a hint, step check, explanation or full solution in Chat or through the companion. You review the draft before sending.
- Select the reply language and choose whether to retain English technical terms.
- Course practice can mix topics. Review generated questions, answer keys and Bloom tags before saving. After a missed answer, Seneca asks a guiding question before showing the explanation.
- See the reviewed quiz attempts behind a topic mastery estimate. Existing review dates carry forward.
- Follow source citations and compare quoted text against the selected passages. Study with me adds quiet focus presence and check-ins.

## Appearance and everyday study

- **Settings → Appearance** has six themes. The editor and graph follow your window colors. Seneca can match or use a separate theme, and Seneca Ivory keeps his original look.
- Setup has five full-page steps. Add classes from setup or Calendar and select all meeting days.
- Captured today shows text or image previews, with actions to undo, move or open a saved note.
- Seneca’s reply bubble points toward him. Morning suggestions stay in the morning, and new profiles keep him quiet during classes.

## Downloads

- Windows x64 can use the installer or a portable archive. The installer is unsigned.
- On Mac, choose Apple Silicon or Intel. The app is ad hoc signed and requires manual replacement.
- Usage counts are opt-in and stay on your device unless an intake URL is configured.
