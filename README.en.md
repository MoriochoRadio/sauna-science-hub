<img src="docs/readme/banner_en.png" width="100%" alt="Sauna Science Hub — sauna questions answered with PubMed papers. Solo personal project, Jul – Dec 2026, built with AI coding tools, not medical advice. 21 questions · 90 papers (reviewed 2026-12-23, 68 papers cited), 166 of 167 scheduled runs succeeded (2026-07-09 to 12-23), no server and no API key (GitHub Actions + Pages). On the right, the first screen of the site">

<div align="center">

[![Daily Update](https://github.com/MoriochoRadio/sauna-science-hub/actions/workflows/daily.yml/badge.svg)](https://github.com/MoriochoRadio/sauna-science-hub/actions/workflows/daily.yml) ![Python](https://img.shields.io/badge/Python-3.11_standard_library-3776AB?logo=python&logoColor=white) ![PubMed](https://img.shields.io/badge/PubMed-E--utilities-326599) ![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-scheduled_once_a_day-2088FF?logo=githubactions&logoColor=white) ![GitHub Pages](https://img.shields.io/badge/GitHub_Pages-static_site-222222?logo=githubpages&logoColor=white)

**See it live → [moriochoradio.github.io/sauna-science-hub](https://moriochoradio.github.io/sauna-science-hub/)** (in Korean)

[한국어](README.md) | **English**

</div>

> [!IMPORTANT]
> A solo personal project. It is for information, not medical advice, and the answers were written by AI from paper abstracts (the short summaries) only, so no full text was read and no medical expert reviewed them. The code and the answers were made with AI coding tools (22 commits from my account, from Aug 2026 on, carry a Claude co-author line); what I did and what AI did are listed [below](#work-split-with-ai).

## At a glance

<table>
<tr><th width="130" align="left">Intent</th><td>See on one screen whether sauna is really good for you: for each question, which papers found which result and how solid those studies are</td></tr>
<tr><th align="left">Period · Team</th><td>Jul – Dec 2026 · solo · personal project (commits from my account on 7 days; a scheduled job runs once a day in between)</td></tr>
<tr><th align="left">Stack</th><td>Python 3.11 (standard library only) · PubMed E-utilities · unittest · GitHub Actions · GitHub Pages</td></tr>
<tr><th align="left">My role</th><td><b>Set the topic and requirements · ran and checked the changes made by AI coding tools before accepting them · set up GitHub Pages deployment</b></td></tr>
<tr><th align="left">Key results</th><td><b>21</b> questions answered, citing <b>68</b> papers (reviewed 2026-12-23, out of the latest 90)<br><b>166 of 167</b> scheduled runs succeeded (2026-07-09 to 12-23, GitHub Actions run history)<br>Collection, translation, build and deployment run in one workflow, with no server and no API key (scheduled once a day)</td></tr>
</table>

<p align="center">
<a href="#1-why-i-built-it">Why I built it</a> ·
<a href="#2-what-it-does">What it does</a> ·
<a href="#3-how-i-built-it">How I built it</a> ·
<a href="#4-results-and-limits">Results and limits</a> ·
<a href="#5-review">Review</a> ·
<a href="#code-and-running-it">Code and running it</a>
</p>

## 1. Why I built it

How far health information can be trusted depends a lot on study design. For sauna too, the same question has papers reporting an improvement next to papers reporting no clear effect, and new papers keep appearing in English on PubMed (the U.S. National Library of Medicine's search service for medical papers).

| Problem | Today | This project |
|---|---|---|
| **Weight&nbsp;of&nbsp;evidence** | To tell a randomized controlled trial (participants split at random and compared) from a survey, you look it up paper by paper | Assigns tiers 1 – 5 (tier 1 is the most solid design) from the publication type PubMed attaches to each paper (randomized controlled trial · observational study · review, and so on). Tiers guessed from keywords are marked "estimated" |
| **Mixed&nbsp;results** | You gather the papers on one question and compare their directions yourself | For each question, papers stand as bars in three columns (improved · unclear · worsened) so they can be compared at a glance |
| **Language&nbsp;and&nbsp;recency** | Abstracts are in English and new papers keep appearing | Re-collects the latest 90 papers once a day and machine-translates titles and abstracts into Korean, with the original shown alongside |

## 2. What it does

The latest 90 sauna papers collected from PubMed go in, and a one-page site with answers to 21 questions and the list of papers comes out. Each bar on an answer is one paper: its column is the direction of the result and its height is the study-design tier.

<img src="docs/readme/screens_en.png" width="100%" alt="Three screens of the deployed site captured at phone width (2026-12-24); the site text is Korean. 1 Answers by question: under the title 'Is sauna really good for you?', a caution line (do not use a sauna after drinking…) and groups by verdict (may help 2 · mixed 5 · unclear effect 3…), then the first question 'Does it help people with heart disease?' with bars (improved 3 · unclear 2 · worsened 0). 2 Open an answer: the answer to 'Does blood pressure go down?' with bars (down 6 · unclear 5 · up 2), and for each paper its tier, participants, a one-line summary and a PubMed link. 3 Paper list: 90 papers, toggles for Korean/original and summary/title only, cards for a tier-4 review and a tier-1 randomized controlled trial">

| User | What they can do |
|---|---|
| **Someone curious about sauna** | Scan 21 questions such as "Does blood pressure go down?" grouped by verdict, open an answer, and follow each paper to PubMed |
| **Someone who wants the papers** | Search the latest 90 papers, filter by topic · evidence tier · study design, and read translated and original abstracts. The filter state can be shared as a URL |
| **Someone maintaining the repo** | When a new paper arrives, add one evidence row to `data/answers.json`, check it against the abstract with the tests, and rebuild |

## 3. How I built it

One GitHub Actions workflow runs everything from collection to deployment on a once-a-day schedule. The answers do not change automatically: what AI summarized from the abstracts changes only through commits from my account. Each of the 116 evidence rows carries a phrase copied word for word from the abstract, and the tests check that the phrase and every number in the answer really appear in the abstract.

```mermaid
flowchart LR
    P[PubMed<br/>E-utilities] --> C[Collect · relevance filter<br/>collect.py]
    C --> G[Evidence tier · topic<br/>auto-classified]
    G --> T[Korean translation<br/>cache first]
    T --> B[Static site build<br/>build.py]
    R[Topic · requirements<br/>set by me] --> A[21 answers<br/>AI summary · abstract-match tests]
    A --> V[Checked, then accepted<br/>commits from my account]
    V --> B
    B --> D[GitHub Pages<br/>deployed on every run]
    classDef mine fill:#FFFFFF,stroke:#C8322B,stroke-width:3px,color:#C8322B
    classDef plain fill:#FFFFFF,stroke:#9AA0A8,stroke-width:1px,color:#2B3038
    class R,V mine
    class P,C,G,T,B,A,D plain
```

<p align="center"><sub>Thick red border = steps I set, or checked before accepting · grey = automated steps built with AI coding tools, and content AI summarized</sub></p>

### Work split with AI

| | Work |
|---|---|
| **AI&nbsp;coding&nbsp;tools** | Collector · site generator · workflow · test code, the screen redesigns, reading the 90 abstracts and writing the answers, document drafts. 22 of the 27 commits from my account (from Aug 2026 on) carry a Claude co-author line; the tool used for the first 5 (Jul 2026) is not recorded |
| **Me** | Set the topic and requirements, ran and checked the changes AI made before accepting them, set up GitHub Pages deployment |

<table>
<tr><th width="90" align="left">Situation</th><td>Searching on the word <code>sauna</code> pulled in papers whose abstracts mention it only once, as a place or a means. As of 2026-11-16, <b>28</b> of the 90 listed papers were not sauna research (sexual behaviour surveys · combat-sport weight-cut surveys · the acronym SAUNA, and so on).</td></tr>
<tr><th align="left">Action</th><td>Added exclusion terms for off-topic subjects to the query, and a step after collection that judges relevance in order: title → index terms → abstract. It now searches 150 papers, filters them, and lists only the latest 90, and the rules are pinned down by tests (written with AI coding tools).</td></tr>
<tr><th align="left">Result</th><td>In the 2026-12-23 run, <b>25 of the 150 papers found were filtered out</b> and 90 were listed. The ID and reason for each filtered paper stay in the run log.</td></tr>
</table>

## 4. Results and limits

| Item | Result |
|---|---|
| Collection | Latest 150 papers searched → 25 that are not sauna research excluded → **90** published (2026-12-23 run log) |
| Answers | **21** questions · **68** papers used in answers (66 in evidence rows · 2 only in side notes) · 9 left out because they are not sauna research or the share due to sauna cannot be told · 13 kept in the list only (reviewed 2026-12-23) |
| Scheduled runs | **166 of 167** scheduled runs succeeded (the 168 days from 2026-07-09 to 12-23; GitHub ran no scheduled job on 2026-12-03). The one failure was a PubMed server error (HTTP 500) on 2026-11-05; retries and keeping the existing data were added afterwards |
| Translation | Uses Google Translate's unofficial keyless endpoint (gtx). Of the 40 runs (37 scheduled · 3 push) from the scheduled run of 2026-11-16, the day rate-limit handling was added, to 12-23, 13 needed new translations and 9 of those were deferred to a later run by rate limiting (HTTP 429). As of 2026-12-24, 3 titles and 1 abstract are shown in the original |
| Tests | 57 (collector 34 · answers 23). All passed at the last commit from my account (2026-12-23); PubMed then revised the wording of one abstract, so 1 fails as of 2026-12-24 |

> [!WARNING]
> **Limits** — The answers were written by AI from abstracts only; no full text was read and no medical expert reviewed them. Only the latest 90 papers are collected, so older studies are not included. A tier reflects study design only and says nothing about effect size or whether a conclusion is right, and of the 90 papers 29 are unrated and 20 have a tier estimated from keywords (2026-12-23 collection). Translation does not go through an official API, so text stays in the original when it is rate-limited, and no step checks translation quality. The tests are not part of the scheduled workflow, so nothing alerts when an abstract changes and no longer matches an answer.

## 5. Review

I learned a way to keep publishing on every scheduled run even when translation or collection partly fails, by **falling back to the original text or the existing data instead of stopping**. I also learned that in a repo where a scheduled job commits, `git pull --rebase --autostash` is needed right before the job pushes so that it does not collide with my pushes.

**If I did it again** I would put the abstract-match tests into the scheduled workflow, so that I find out the same day when an abstract on PubMed changes and no longer matches the evidence phrase in an answer.

## Code and running it

| Location | Contents |
|---|---|
| [`scripts/collect.py`](scripts/collect.py) | PubMed collection (through E-utilities, its public query API) · relevance filter · evidence tier and topic classification · translation cache |
| [`scripts/build.py`](scripts/build.py) · [`answers.py`](scripts/answers.py) · [`grades.py`](scripts/grades.py) | Static site build · answers and bars · tier table |
| [`data/`](data/) | `research.json` (latest 90 papers) · `translations.json` (translation cache) · `answers.json` (the answers; the scheduled job never touches it) |
| [`tests/`](tests/) | Collector 34 · answers 23 (no network needed) |
| [`.github/workflows/daily.yml`](.github/workflows/daily.yml) | Scheduled once a day (also on push and manual runs): collect → build → data commit → deploy |
| [`index.html`](index.html) | Build output. This file is the site |

```bash
python -m unittest discover -s tests   # 57 tests (no network needed; 1 fails as of 2026-12-24, see section 4)
python scripts/build.py                # rebuild index.html from data/
python scripts/collect.py              # PubMed collection + translation (needs internet, overwrites data/)
```

Python 3 is all you need (the workflow uses 3.11); no external packages or API keys. The tests and the build were run on 2026-12-24 with Python 3.12; collection was checked through the GitHub Actions run history.

## More

| Document | Contents |
|---|---|
| [Full&nbsp;project&nbsp;notes](docs/프로젝트_기록.md) | The entire previous README (feature table · how it works · tech-choice Q&A · file layout · lessons learned, in Korean) |
| [Editing&nbsp;the&nbsp;answers](docs/프로젝트_기록.md#질문별-답-고치기) | The steps for changing `data/answers.json`; the section that file's header note points to (in Korean) |
| [Tech-choice&nbsp;Q&A](docs/프로젝트_기록.md#왜-이렇게-만들었나--기술-선택-qa) | Why a static site · GitHub Actions · PubMed · keyless translation · the standard library (in Korean) |
| [How&nbsp;it&nbsp;was&nbsp;put&nbsp;together](https://moriochoradio.github.io/sauna-science-hub/#how) | The method and tier criteria as written on the site (in Korean) |

<sub>Paper data and abstracts: PubMed (U.S. National Library of Medicine) E-utilities · Korean titles and abstracts are machine translations · for information only, not medical advice · code under the [MIT License](LICENSE) · [third-party terms](THIRD_PARTY_NOTICES.md)</sub>
