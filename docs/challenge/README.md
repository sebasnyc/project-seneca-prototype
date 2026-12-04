# Challenge project plan

- **Project** · Project Seneca
- **Track** · AI Software
- **Social good theme** · CUNY Accessible & Inclusive Education

## Problem and audience

A CUNY student may be balancing a commute, a job, classes and limited time for office hours. A missed step in a lecture can cost another hour because the student first has to find the right note and figure out how to ask for help. Students who learn in more than one language also need to keep course terminology recognizable while getting an explanation they can read comfortably.

Seneca keeps the ask, the evidence and the next practice task in one desktop workspace. The core workflow is to find the student’s own material locally, inspect a passage, then request a hint or a step check. The student can return directly to the source note and decide whether to ask for more help.

## Build and verify

| Part | What reviewers can check |
| --- | --- |
| Accessible study flow | Use zoom, keyboard navigation, quiet focus, selectable contrast-tested themes and flexible reply languages. Open the same study workspace from the companion or Home. |
| AI design | Compare a guiding question with a requested hint, step check or full solution. The help action is scoped to a single request. Inspect cloud text before sending. |
| Source grounding | Search Markdown with SQLite FTS5, select an exact passage and follow a citation back to the note. Quote checks compare text and show unsupported excerpts for review. |
| Correctness | Use the [test record](../../desktop/docs/testing/TEST_STATUS.md) and run the tests below. Profile and sync tests use disposable data. |
| Privacy | Markdown and the local search index stay on the device. Optional cloud AI uses an explicit approval step. Encrypted shared-folder sync retains separately named copies when note edits conflict. |
| Clear feedback | A missed practice item offers a prompt before its stored explanation. A topic estimate shows which reviewed quiz attempts it used. The timer and effort history are separate from correctness. |

```sh
cd desktop
python -m unittest discover -s tests -q
npm run check
npm run test:avatar
python -m seneca_desktop --verify-package
```

## What to evaluate next

In a consented student pilot, compare time to find relevant material, ability to explain the next step, and how often students can verify a citation. Then repeat the same tasks with keyboard-only input, large text and a language the participant chooses. Record where students stop or need guidance. The current QA verifies software behavior with fixtures. A learning or accessibility outcome needs student evidence.

## Submission checklist

- Project design document and PowerPoint deck
- Public GitHub repository and the Google Sites link in its README
- Challenge GitHub reviewer account `aiinnovationhub2026` invited as required by the official guide
- One public YouTube video under five minutes with the app workflow
- Team sign-off with the track lead and submission on the Challenge Website

The event brief gives **Friday, December 4 at 7:00 p.m. ET** for the day-one deliverables and **Saturday, December 5 at 4:30 p.m. ET** for final submission. The final pitch can include up to two minutes of questions. See the [official event brief](https://docs.google.com/document/d/11mOES3e17k2OvIL-Hd8VJm7bvZW8QnIZNfax83LeNpw/edit?tab=t.2tf1jzk1z5gq).
