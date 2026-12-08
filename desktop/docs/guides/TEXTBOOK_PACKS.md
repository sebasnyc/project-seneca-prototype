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

## OpenStax packs

Students install packs from **Settings → Textbooks**:

- They choose **Check catalog**, filter by subject, select packs and choose **Install selected**.
- Seneca downloads `catalog.json` from the fixed `textbook-packs-v1` release.
- It follows redirects only to GitHub's release hosts.
- It checks each pack's exact size and SHA-256, then installs atomically.
- The same page removes packs and turns textbook use on or off.

### Publishing the packs

The **Textbook packs** workflow (`.github/workflows/textbook-packs.yml`, run manually) does the whole job:

1. Sparse-clones every repo in `tools/openstax_books.txt`.
2. Builds one pack per book with `tools/openstax_catalog.py`. Multi-volume series such as Calculus, University Physics and World History become one pack each.
3. Verifies every pack against the catalog.
4. Publishes everything as a **pre-release that is never marked latest**. The desktop updater reads `releases/latest`, and so does the website's download page, so a packs release must never become latest.

Rerun the workflow to pick up OpenStax corrections. It replaces the assets in place, and installed packs then show **Update available**.

The current run covers 64 OpenStax books in 59 packs (about 165 MB in total, 0.5–6 MB each). Nearly all are CC BY-NC-SA 4.0. *Physics*, *Statistics* and *Introduction to Intellectual Property* are CC BY 4.0. The converter reads each book's license from its own collection file.

`tools/openstax_pack.py` converts single books by hand. Figures become their captions and MathML becomes linear text (`∫_a^(b)f(x)dx`). Worked examples, summaries, key equations and glossaries are kept, and end-of-chapter exercises are dropped.

### Ranking across many books

Each pack's own BM25 ranking is only used to shortlist about 24 passages per pack. Final ranking uses statistics from the whole installed library:

- **Shared word rarity.** How rare a word is gets counted across every installed passage. A word that's rare in one book but common in the library therefore can't win on its own. "Ka" is the Egyptian soul in World History and an acid constant in Chemistry.
- **Phrase and title bonuses.** Exact phrases add half their words' weight. Section-title matches add three quarters.
- **Topic boost.** A book gets up to 1.6× when the question's terms are at least three times more concentrated in it than in the library.
- **Relevance floor.** Passages scoring below 60% of the best match are dropped.

Results with all 59 packs installed:

- **Tuning set:** the right book ranked first for 37 of 39 questions. Before this ranking it was 22.
- **Held-out set:** 25 of 25 questions that were not used for tuning.
- **Speed:** about 110 ms per question with everything installed, and far less with the few packs a student actually takes.

Search still matches words, not meaning. Exact phrases ("integration by parts") rank first, short terms such as `Ka`, `pH` and `E2` are kept, and student shorthand (`trig`, `u-sub`, `ibp`, `rxn`, `orgo`) is expanded. Questions worded very differently from the book can still miss.

## How a request uses packs

1. The student's selected documents and note excerpts are retrieved first.
2. `PackLibrary.search` takes the top passages across installed packs. The number and length of passages come from the hardware tier.
3. `merge` adds textbook passages only while the source context stays within 13,500 characters. Student sources are never dropped to make room.
4. Cloud requests still show the full preview, textbook passages included, before anything is sent.

Settings → Textbooks has the on/off switch, which is stored as the profile key `textbook_packs`.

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

- Signed catalogs. Today trust rests on HTTPS to the fixed GitHub release, plus per-pack SHA-256 values taken from that catalog.
- Optional hybrid retrieval (BM25 plus a small embedding model) for the medium and large tiers.
- Choosing packs automatically from the student's enrolled classes.
