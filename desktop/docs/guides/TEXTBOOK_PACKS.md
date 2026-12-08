# Textbook packs

Textbook packs give Seneca offline knowledge from openly licensed books. A pack is a prebuilt SQLite FTS5 index. Seneca searches it with BM25 and adds the best passages to a tutor request after the student's own selected sources. Replies cite them as `[T1 p.42]`.

Retrieval doesn't use an embedding model, a GPU or the network, so it runs on any school laptop. The work happens once, on the machine that builds the pack.

## Build a pack

Create a folder with your sources and a `pack.json`:

```json
{
  "id": "chem-2",
  "title": "Chemistry 2",
  "subject": "Chemistry",
  "sources": [
    {
      "file": "chemistry-2e.pdf",
      "title": "Chemistry 2e",
      "author": "OpenStax",
      "license": "CC BY 4.0",
      "url": "https://openstax.org/details/books/chemistry-2e",
      "attribution": "Chemistry 2e by Flowers, Theopold, Langley and Robinson, OpenStax, CC BY 4.0"
    }
  ]
}
```

Then, from `desktop/`:

```sh
python tools/build_pack.py build path/to/folder chem-2.senecapack
python tools/build_pack.py install chem-2.senecapack
python tools/build_pack.py search "half-life of a first-order reaction"
```

- **Sources:** `.md`, `.txt` or `.pdf`. PDFs cite real page numbers. Markdown is split under its headings into passages of about 1,100 characters, and those cite passage numbers.
- **Licenses accepted:** CC BY, CC BY-SA, CC BY-NC, CC BY-NC-SA (4.0), CC0 and public domain. Anything else is refused. CC BY variants need an `attribution` line, and Seneca shows the license next to every cited passage.
- **Noncommercial sources:** CC BY-NC and CC BY-NC-SA sources (such as MIT OpenCourseWare) fit Seneca's current noncommercial license. They would have to be removed if Seneca were ever sold.
- **Size:** keep each pack to one subject. Students install only what they take, and each pack is capped at 512 MiB.
- **Overwrites:** the builder never overwrites an existing pack. Install refuses a duplicate id unless `--replace` is given.

Installed packs live in `<Seneca data folder>/packs/`. That's `%LOCALAPPDATA%\Seneca\packs` on Windows and `~/Library/Application Support/Seneca/packs` on macOS.

## How a request uses packs

1. The student's selected documents and note excerpts are retrieved first.
2. `PackLibrary.search` takes the top passages across installed packs. The number and length of passages come from the hardware tier.
3. `merge` adds textbook passages only while the source context stays within 13,500 characters. Student sources are never dropped to make room.
4. Cloud requests still show the full preview, textbook passages included, before anything is sent.

To turn packs off, set the profile key `textbook_packs` to `false`. There is no settings toggle yet.

## Hardware tiers

`hardware_tier.detect()` reads only total memory and logical CPU count. Run `python tools/build_pack.py tier` to see the result.

| Tier | Memory | Suggested local model (4-bit) | Textbook passages |
| --- | --- | --- | --- |
| Cloud | < 6 GB | none; use a cloud or school connection | 2 × 900 chars |
| Small | 6–12 GB | `qwen2.5:3b` (~3 GB) | 2 × 1,000 chars |
| Medium | 12–24 GB | `qwen2.5:7b` (~6 GB) | 3 × 1,200 chars |
| Large | 24 GB+ | `qwen2.5:14b` (~10 GB) | 4 × 1,400 chars |

Machines with fewer than four logical cores drop one tier. Fewer, shorter passages keep prompts small, which matters most for CPU-only generation speed.

## Security

Pack files are treated as untrusted:

- Opened read-only and immutable
- SQLite defensive mode and `trusted_schema=OFF`
- A 1 MiB value limit
- Schema, format and license validation on every open
- `quick_check` plus passage bounds checks before install
- Installs are copied, re-hashed and then atomically moved into place

Damaged packs are skipped and reported, never deleted.

## Not done yet

- A Settings page to install, list and remove packs. For now, use the CLI.
- A settings toggle for `textbook_packs`.
- Signed pack manifests for downloading packs from the website.
- Optional hybrid retrieval (BM25 plus a small embedding model) for the medium and large tiers.
