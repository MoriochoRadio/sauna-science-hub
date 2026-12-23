# 🧖 Sauna Science Hub

🇰🇷 [한국어](README.md) · 🇬🇧 English

**A serverless static site that answers "is sauna really good for you?" with PubMed papers: 21 questions, each showing how strong its evidence is and linking to the original papers.** (The site itself is in Korean.)
GitHub Actions handles the entire collect → translate → build → deploy pipeline, with zero operating cost and zero API keys.

🔗 **Live**: https://moriochoradio.github.io/sauna-science-hub/

**Tech stack**: Python 3 standard library only (`urllib` · `xml.etree` · `json` — zero external dependencies) · PubMed E-utilities · keyless machine translation (cached) · GitHub Actions · GitHub Pages

## What It Shows

- **Answers by question** (first view) — 21 questions such as "does it lower blood pressure?", grouped by verdict (likely helpful · mixed · no clear effect · too early to tell · how to do it · cautions). Opening one lists each supporting paper with who was studied and what was found
- **Evidence bars** (harvest plot) — one bar per paper; its lane is the direction of the result and its height is the study-design tier, so you see at once how many papers point which way and how solid they are. Estimated designs are drawn as outlines
- **Papers** (second view) — the latest 90 papers with translated abstracts, tiers 1–5, study design and PubMed/DOI links, plus which answers cite each paper
- **Topic × tier overview** — a table where circle size shows the number of papers; click a cell to filter to that combination

## Features

| Feature | Description |
|------|------|
| Search | Searches answers and papers (titles, abstracts, journals, authors) together; if no answer matches, Enter goes to the paper list |
| Answer ↔ paper | Jump from an answer to a paper's abstract and from a paper to the answers citing it; Back returns to where you were |
| New papers | Show only papers that arrived after the answers were last reviewed |
| Topic filters | Cardiovascular · mortality · cognition · metabolism · respiratory · recovery · mental health · pain · inflammation |
| Evidence-tier filter | Tiers 1–5 · unrated (also selectable from the evidence map) |
| Study-design filters | RCT / clinical trials / meta-analyses & reviews / observational studies |
| Sorting | Newest · by evidence level · clinical trials first |
| Shareable links | Search, filters and sort are kept in the URL (`q`·`cat`·`grp`·`grade`·`sort`·`new`); `#q-id` opens an answer and `#p-PMID` opens a paper |
| View settings | Original (EN) ↔ Korean, light/dark mode (follows the device by default; your choice is stored locally) |

## How It Works

```
        ┌──────────── GitHub Actions (daily schedule + on push) ────────────────┐
        │                                                                        │
  collect.py ──────────► data/research.json ──► build.py ──► index.html ──► Pages deploy
 (PubMed E-utilities      (paper metadata)      (static site   (finished HTML)
  collection + Korean   + translations.json cache  generator)
  translation)
```

1. **`collect.py`** — searches and collects the latest sauna-related research via PubMed E-utilities, assigns evidence tiers from the publication type (PublicationType) and topic categories from title/abstract keywords. Titles and abstracts are machine-translated into Korean, with the `translations.json` cache used first. Papers that mention a sauna only in passing (gay-sauna sexual-health surveys, combat-sport weight-cut surveys, the murine "SAUNA model" acronym, etc.) are removed by a relevance filter. PubMed 429/5xx/timeouts are retried with backoff (staying under 3 requests/s without a key), and a failed or empty collection never overwrites the existing `research.json` — the run is failed (to alert) only once that lasts 3+ days past the last successful collection.
2. **`build.py`** — reads `research.json` and `answers.json` (the answers) and generates a finished static `index.html` with search, filters, sorting, and dark mode built in (no browser-side data parsing).
3. **`daily.yml`** — runs the two steps above daily, commits data only when it has changed, and deploys to GitHub Pages. It also redeploys on push.

## Why It's Built This Way — Technical Choices Q&A

**Q. Why a serverless static site?**
A. Server rendering is waste for an archive whose data changes once a day. `build.py` produces finished HTML at build time, so the browser renders it directly with no parsing, and with free hosting (GitHub Pages) the operating cost is zero.

**Q. Why GitHub Actions?**
A. Cron scheduling, manual runs, push triggers, and deployment (Pages) are all handled by a single workflow file, and collected data lands as commits, giving history tracking too. To keep bot commits and local pushes from clashing, a `git pull --rebase --autostash` runs before committing.

**Q. Why PubMed E-utilities as the data source?**
A. PubMed is the right source for the "evidence-based" concept of covering only peer-reviewed research, and E-utilities is an official API that's free to use without a key. Its publication-type metadata (RCT, meta-analysis, cohort, etc.) is also what made automatic evidence-tier (1–5) labeling possible.

**Q. Why keyless machine translation + a cache?**
A. Paid translation APIs were ruled out under the zero-cost principle. Instead, translations are cached in `translations.json`, so even with daily runs, already-translated papers are never retranslated — avoiding rate limits and cutting run time at once. If a translation fails, the value is left empty and the original text is shown as-is (the site doesn't break).

**Q. Why only the Python standard library?**
A. HTTP requests, XML/JSON parsing, and HTML generation are perfectly doable with `urllib`, `xml.etree`, and `json`. With zero dependencies there's no install step in CI, and locally it runs with nothing but Python — fewer breakable parts in a pipeline that runs every day.

**Q. Why include evidence-level labeling?**
A. With health information, credibility varies enormously with study design, so distinguishing tiers from RCTs and meta-analyses (tier 1) down to observational and cross-sectional studies (tier 4 and below) is what makes it a true "evidence-based archive". Tier assignment maps PubMed's own publication types directly, ruling out arbitrary judgment. Two exceptions: a paper typed only as 'Review' whose title says systematic review or meta-analysis follows its title, treated as an estimate; and recent papers whose publication type is still only 'Journal Article' get a design guessed from title/abstract keywords, marked '(추정)' (estimated) and shown one tier lower (with no clue, they are shown as '원저(유형 미표기)' — untyped original article, unrated). Sentences such as "future randomized trials are needed" are ignored when guessing, since they do not describe the paper's own design.

**Q. Who wrote the answers?**
A. They were written with AI from the 90 abstracts, and the site says so. Full texts were not read and no medical expert has reviewed them. To keep invented claims out, every cited paper carries a verbatim fragment of its abstract (`trace`), and tests check that fragment and every number in the answers against the abstracts. Answers do not change automatically: new papers go to the list only, and the first view announces how many have arrived. As of 2026-12-23, 68 of the 90 papers are used in answers, 9 are left out because they are not sauna studies or the sauna effect cannot be isolated, and 13 appear only in the list because they have no abstract or fit no question.

## Editing the Answers

All answers live in `data/answers.json`; the bot never touches it. `python3 scripts/answers.py` refreshes the citation metadata and prints the PMIDs that arrived since the last review. Add a line to a question's `papers` (`dir` `+`/`0`/`-`, `who`, `says`, `trace`), adjust the answer and verdict if the balance changed (`caution` is the warning always shown on the first view), run `python3 scripts/answers.py --reviewed YYYY-MM-DD` to mark the current list as read, then run the tests and `build.py`.

## Running Locally

> All you need is Python 3. No external libraries to install.

```bash
python3 scripts/collect.py   # PubMed collection + Korean translation (requires internet)
python3 scripts/build.py     # Generate index.html
python3 -m unittest discover -s tests   # Collector and answer tests (no network)
# Open the generated index.html in a browser
```

- You can also skip collection and run only `build.py` against the existing `data/research.json`.
- To refresh immediately: GitHub **Actions tab → Sauna Science Hub — Daily Update → Run workflow**

## File Structure

```
sauna-science-hub/
├─ .github/workflows/daily.yml   # Daily automated collection · build · deploy
├─ scripts/
│  ├─ collect.py                 # PubMed collection + evidence/topic classification + Korean translation (cached)
│  ├─ grades.py                  # Evidence tiers and the tier bar
│  ├─ answers.py                 # Answers → HTML, citation refresh
│  └─ build.py                   # Static site generator
├─ tests/
│  ├─ test_collect.py            # Relevance filter, retry and keep-on-empty tests
│  └─ test_answers.py            # Checks answers against the abstracts; design-guess tests
├─ data/
│  ├─ answers.json               # Answers by question (edited by hand)
│  ├─ research.json              # Collected paper metadata
│  └─ translations.json          # Translation cache
├─ index.html                    # Build output (auto-generated)
├─ og.png                        # Link preview image
└─ README.md
```

## Lessons Learned

- **Taming external dependencies with a cache** — accumulating translations in a file cache, and migrating the translations already in `research.json` into that cache, lets the pipeline run reliably every day while staying under the free API's rate limit. Cache writes go through a temp file + `os.replace` so they're atomic, preventing file corruption on mid-write failures.
- **Ship a partial result rather than nothing on failure** — when some translations or collections fail, the pipeline falls back to showing the original text instead of dying on an exception, so the automation deploys something every day rather than being "perfect or halted".
- **Push contention in a repo where a bot commits** — in a repo mixing scheduled bot commits with development pushes, `git pull --rebase --autostash` right before committing is essential.

## Disclaimer

For educational and informational purposes; not a substitute for medical advice. Depending on your health,
consult a physician before using a sauna. Translation quality is for reference only — check the original paper (PubMed link) for exact details.
