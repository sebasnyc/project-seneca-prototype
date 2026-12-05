# Project Seneca

**Second CUNY AI Innovation Challenge · AI Software track · Accessible & Inclusive Education**

Seneca is a desktop study companion that helps students turn their own class material into a plan, a question, and a short review session. A student can organize work offline, ask for one step of help at a time, choose a reply language, and inspect the passages behind a tutor answer.

![Seneca Home showing the next study action, deadlines, and a review queue](downloads/images/home.jpg)

[Challenge guide](docs/challenge/README.md) · [Demo and pitch](docs/challenge/DEMO.md) · [Install Seneca](https://github.com/sebasnyc/project-seneca-prototype/releases) · [Architecture](desktop/docs/architecture/ARCHITECTURE.md)

## Try the student flow

1. Open **Classes → Notes**. Create a Markdown note, link another note by typing `[[`, and inspect the connections in **Graph**.
2. Open **Ask your notes**, find a passage, and inspect the exact text. An AI connection is optional and configured by the student. Cloud requests show the outgoing text and require approval.
3. In **Chat**, choose a reply language and prepare a hint or step check. Try short topic practice and inspect the reviewed attempts behind the mastery estimate.

The [desktop releases](https://github.com/sebasnyc/project-seneca-prototype/releases) include the draggable Second Brain graph, local graphs and the note switcher alongside Guided Tutor and the six Appearance themes for Windows x64, Apple Silicon, and Intel Mac. See [installer links and checksums](downloads/README.md). The [0.16.5 preview](https://github.com/sebasnyc/project-seneca-prototype/releases/tag/desktop-preview-0.16.5) adds **Opportunities** and Cloud Study, and `0.16.7` adds **Engineering Assistant** (`Projects` in Home, starter guides across 13 disciplines, and a connected LLM **AI Project Builder**). This challenge source also includes the **Accounts** prototype. Account features require a configured Supabase project. The study workflow works without an account.

## Repository map

| Path | Contents |
| --- | --- |
| [`desktop/`](desktop/) | Desktop app, avatar and notebook renderer, tests, and platform scripts |
| [`web/`](web/) | Website for downloads and account settings |
| [`supabase/`](supabase/) | Database migrations and account isolation tests |
| `downloads/` | Release notes, checksums workflow and download history |
| `docs/challenge/` | Project plan, rubric mapping, demo script and submission checklist |

Build the desktop from `desktop/` with Python 3.12 and Node.js 22 or newer. See the [Windows scripts](desktop/scripts/windows/), [macOS scripts](desktop/scripts/macos/), and [technical docs](desktop/docs/README.md).

```sh
cd desktop
python -m venv .venv
# Activate .venv for your platform before running these commands.
python -m pip install -r requirements.txt
npm ci
npm run build
python -m seneca_desktop
```

The supported desktop packages target Windows x64 and macOS 14 or newer. See the [full desktop guide](desktop/docs/guides/DESKTOP.md) for platform instructions and [the optional cloud setup](supabase/README.md) for a disposable Supabase project.

The desktop code and original artwork are credited to the Seneca project and its contributors. Sebastian Canales is Seneca’s original artist and holds the rights to his artwork. [License](LICENSE.md) · [Required notice](NOTICE.txt) · [Third-party licenses](desktop/THIRD_PARTY_LICENSES)

The organizers’ [challenge guide](https://docs.google.com/document/d/11mOES3e17k2OvIL-Hd8VJm7bvZW8QnIZNfax83LeNpw/edit?tab=t.2tf1jzk1z5gq) gives the official schedule and submission rules.
