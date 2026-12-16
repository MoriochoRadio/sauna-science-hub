#!/usr/bin/env python3
"""
Sauna Science Hub — 빌드 타임 정적 사이트 생성기 (v3).

data/research.json 을 읽어 index.html 을 생성한다.
- 근거 등급표(상단 안내판)와 등급 상자 — 제목보다 먼저 등급이 읽히게
- 검색·주제·연구 설계 필터, 정렬(최신/근거/임상), 공유 URL(q·cat·grp·sort)
- 한국어/원문 토글, 라이트/다크(시스템 설정 기본) — localStorage 키 ssh-lang·ssh-theme
- 브라우저 측 데이터 파싱 없이 완성된 정적 HTML 출력. 외부 의존성 없음(웹폰트만 Google Fonts).
"""
import json
import html
import sys
from collections import Counter, OrderedDict
from datetime import date

DATA = "data/research.json"
OUT = "index.html"
REPO_URL = "https://github.com/MoriochoRadio/sauna-science-hub"

CATEGORY_META = OrderedDict([
    ("심혈관", ("#b3261e", "심혈관 건강")),
    ("사망률·수명", ("#3f4b5e", "사망률 · 수명")),
    ("인지·뇌", ("#5a3f99", "인지 · 뇌")),
    ("대사·체중", ("#855400", "대사 · 체중")),
    ("호흡기", ("#0a6a93", "호흡기")),
    ("회복·운동", ("#1d7238", "회복 · 운동")),
    ("정신건강", ("#9c3570", "정신건강")),
    ("통증·염증", ("#ac3d12", "통증 · 염증")),
    ("기타", ("#5c6166", "기타")),
])

EVIDENCE_RANK = {
    "무작위 대조 시험(RCT)": 1,
    "대조 임상시험": 2,
    "임상시험": 3,
    "임상시험 I상": 3, "임상시험 II상": 3, "임상시험 III상": 3, "임상시험 IV상": 3,
    "메타분석": 1, "체계적 문헌고찰": 2, "리뷰": 4,
    "코호트 연구": 3, "환자-대조 연구": 3, "관찰 연구": 4, "단면 연구": 4,
    # 출판유형 미표기 논문의 키워드 추정(collect.py guess_design) — 휴리스틱이라 한 단계 낮춘다
    "메타분석(추정)": 2, "무작위 시험(추정)": 2, "체계적 문헌고찰(추정)": 3, "임상시험(추정)": 4,
    "코호트 연구(추정)": 4, "환자-대조 연구(추정)": 4, "단면 연구(추정)": 5, "리뷰(추정)": 5,
    "증례 보고": 5, "사설·논평": 5, "서신": 5,
    "연구 프로토콜": 5, "원저(유형 미표기)": 5, "기타": 5,
}
# 설계를 알 수 없어 등급을 매기지 않는 라벨(정렬상으로만 5급 취급)
UNRATED = {"연구 프로토콜", "원저(유형 미표기)", "기타"}

EVIDENCE_GROUPS = OrderedDict([
    ("RCT", ["무작위 대조 시험(RCT)", "무작위 시험(추정)"]),
    ("임상시험", ["임상시험", "임상시험 I상", "임상시험 II상", "임상시험 III상", "임상시험 IV상", "대조 임상시험",
              "임상시험(추정)"]),
    ("메타·고찰", ["메타분석", "체계적 문헌고찰", "리뷰", "메타분석(추정)", "체계적 문헌고찰(추정)", "리뷰(추정)"]),
    ("관찰연구", ["코호트 연구", "환자-대조 연구", "관찰 연구", "단면 연구",
              "코호트 연구(추정)", "환자-대조 연구(추정)", "단면 연구(추정)"]),
    ("증례·논평", ["증례 보고", "사설·논평", "서신"]),
])

# 상단 안내판의 등급 설명 (EVIDENCE_RANK 와 같은 기준)
GRADE_KEY = [
    ("1", "무작위 대조 시험(RCT) · 메타분석"),
    ("2", "대조 임상시험 · 체계적 문헌고찰"),
    ("3", "임상시험 · 코호트 · 환자-대조 연구"),
    ("4", "리뷰 · 관찰 · 단면 연구"),
    ("5", "증례 보고 · 논평 · 서신"),
    ("미상", "등급 미상 — 출판 유형 미표기 · 연구 프로토콜"),
]


def esc(s):
    """본문·속성 겸용 이스케이프(따옴표 포함 — 제목의 " 가 속성을 끊지 않도록)."""
    return html.escape(str(s or ""), quote=True)


def cat_color(cat):
    return CATEGORY_META.get(cat, CATEGORY_META["기타"])[0]


def ev_group(ev):
    for g, lst in EVIDENCE_GROUPS.items():
        if ev in lst:
            return g
    return "기타"


def grade_of(evidence):
    """(표시 문자, 순위, 상태) — 상태: solid(출판유형 기준) / est(키워드 추정) / none(등급 미상)"""
    rank = EVIDENCE_RANK.get(evidence, 5)
    if evidence in UNRATED:
        return "–", rank, "none"
    if evidence.endswith("(추정)"):
        return str(rank), rank, "est"
    return str(rank), rank, "solid"


def load():
    try:
        with open(DATA, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[build] {DATA} 없음 — 빈 사이트 생성", file=sys.stderr)
        return {"updated": str(date.today()), "count": 0, "articles": []}


ICON_EXT = ('<svg class="ic" viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3h7v7M13 3 4 12" '
            'fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')
ICON_CHEV = ('<svg class="ic chev" viewBox="0 0 16 16" aria-hidden="true"><path d="m4 6 4 4 4-4" fill="none" '
             'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def citation(a):
    """저널 인용 꼬리: 40(10):e1087-e1093"""
    vol, iss, pages = a.get("volume", ""), a.get("issue", ""), a.get("pages", "")
    s = vol
    if iss:
        s += f"({iss})"
    if pages:
        s += (":" if s else "") + pages
    return s


def card(a, idx):
    cats = a.get("categories") or ["기타"]
    lines_html = "".join(
        f'<li class="line" style="--c:{cat_color(c)}">{esc(c)}</li>' for c in cats
    )
    authors = a.get("authors", [])
    if authors:
        author_str = ", ".join(authors[:3]) + (f" 외 {len(authors)-3}명" if len(authors) > 3 else "")
    else:
        author_str = "저자 미상"
    evidence = a.get("evidence", "기타")
    mark, rank, state = grade_of(evidence)
    group = ev_group(evidence)
    if state == "est":
        ev_note = "제목·초록 키워드로 추정한 설계 — 한 단계 낮춰 표시"
        grade_label = f"근거 {rank}급(추정)"
    elif state == "none":
        ev_note = "PubMed 출판 유형이 'Journal Article'뿐이라 등급을 매기지 않음"
        grade_label = "등급 미상"
    else:
        ev_note = "PubMed 출판 유형 기준"
        grade_label = f"근거 {rank}급"
    top = " g-top" if rank <= 1 and state == "solid" else ""
    clinical = "1" if a.get("is_clinical") else "0"
    pmid = esc(a.get("pmid", str(idx)))
    title_ko = esc(a.get("title_ko", ""))
    title_en = esc(a.get("title", ""))
    abs_ko = esc(a.get("abstract_ko", ""))
    abs_en = esc(a.get("abstract", ""))
    if title_ko:
        title_html = (f'<span class="t-ko t-main">{title_ko}</span>'
                      f'<span class="t-en t-sub" lang="en">{title_en}</span>')
    else:
        title_html = f'<span class="t-en t-main" lang="en">{title_en}</span>'
    if abs_ko or abs_en:
        abs_inner = ((f'<span class="t-ko">{abs_ko}</span>' if abs_ko else "") +
                     (f'<span class="t-en" lang="en">{abs_en}</span>' if abs_en else ""))
        abs_html = (f'<div class="abs" id="abs-{pmid}"><p>{abs_inner}</p></div>'
                    f'<button type="button" class="abs-btn" aria-expanded="false" aria-controls="abs-{pmid}">'
                    f'<span class="abs-lbl">초록 펼치기</span>{ICON_CHEV}</button>')
    else:
        abs_html = '<p class="abs-none">초록이 없는 문서입니다 — PubMed에서 원문을 확인하세요.</p>'
    year = esc(a.get("year", "")) or "—"
    journal = esc(a.get("journal", "")) or "출처 미상"
    cite = esc(citation(a))
    url = esc(a.get("url", ""))
    doi = a.get("doi", "")
    doi_html = (f'<a class="lk" href="https://doi.org/{esc(doi)}" target="_blank" rel="noopener">DOI{ICON_EXT}</a>'
                if doi else "")
    # 화면에 없는 전체 저자명만 검색용 속성으로 둔다 (본문 텍스트는 브라우저에서 DOM 으로 읽음)
    search_extra = esc(" ".join(authors).lower())
    return f"""
<article class="entry" data-idx="{idx}" data-year="{esc(a.get('year', '0'))}" data-rank="{rank}" data-clinical="{clinical}" data-group="{esc(group)}" data-cats="{esc(json.dumps(cats, ensure_ascii=False))}" data-authors="{search_extra}">
  <div class="when" aria-hidden="true">{year}</div>
  <div class="grade g-{state}{top}" role="img" aria-label="{esc(grade_label)}" title="{esc(grade_label)} — {esc(ev_note)}">{mark}</div>
  <div class="body">
    <p class="design"><span class="yr-m">{year}</span> {esc(evidence)}</p>
    <h3><a href="{url}" target="_blank" rel="noopener">{title_html}</a></h3>
    <ul class="lines" aria-label="주제">{lines_html}</ul>
    {abs_html}
    <p class="meta"><span class="ds">{esc(evidence)}<span aria-hidden="true"> · </span></span><span class="src">{journal}</span>{(' <span class="cite">' + cite + '</span>') if cite else ''}<span class="dot" aria-hidden="true"> · </span><span class="au">{esc(author_str)}</span></p>
    <p class="links"><a class="lk" href="{url}" target="_blank" rel="noopener">PubMed {pmid}{ICON_EXT}</a>{doi_html}</p>
  </div>
</article>"""


def build():
    data = load()
    articles = data.get("articles", [])
    updated = data.get("updated", str(date.today()))
    total = data.get("count", len(articles))
    clinical = data.get("clinical_count", sum(1 for a in articles if a.get("is_clinical")))

    cat_counts = Counter()
    for a in articles:
        for c in a.get("categories") or ["기타"]:
            cat_counts[c] += 1
    group_counts = Counter(ev_group(a.get("evidence", "기타")) for a in articles)

    grade_counts, grade_est = Counter(), Counter()
    for a in articles:
        mark, rank, state = grade_of(a.get("evidence", "기타"))
        key = "미상" if state == "none" else str(rank)
        grade_counts[key] += 1
        if state == "est":
            grade_est[key] += 1

    years = Counter(a.get("year", "") for a in articles if a.get("year"))
    year_stats = ", ".join(f"{y}년 {n}편" for y, n in sorted(years.items(), reverse=True)[:6])

    board_rows = []
    for key, desc in GRADE_KEY:
        n = grade_counts.get(key, 0)
        est = grade_est.get(key, 0)
        est_html = f'<span class="b-est">추정 {est}</span>' if est else ""
        state = "none" if key == "미상" else "solid"
        top = " g-top" if key == "1" else ""
        mark = "–" if key == "미상" else key
        name = "등급 미상" if key == "미상" else f"{key}급"
        board_rows.append(
            f'<tr><th scope="row"><span class="grade g-{state}{top}" aria-hidden="true">{mark}</span>'
            f'<span class="sr">{name}</span></th><td class="b-desc">{desc}</td>'
            f'<td class="b-n"><b>{n}</b>편{est_html}</td></tr>'
        )
    board_html = "\n".join(board_rows)

    cat_btns = [f'<button type="button" class="opt" data-cat="all" aria-pressed="true"><span class="sw sw-all" aria-hidden="true"></span>'
                f'<span class="o-name">전체 주제</span><span class="cnt">{total}</span></button>']
    for c in CATEGORY_META:
        if cat_counts.get(c):
            cat_btns.append(
                f'<button type="button" class="opt" data-cat="{esc(c)}" aria-pressed="false" style="--c:{cat_color(c)}">'
                f'<span class="sw" aria-hidden="true"></span><span class="o-name">{esc(c)}</span><span class="cnt">{cat_counts[c]}</span></button>'
            )
    filter_html = "".join(cat_btns)

    ev_btns = [f'<button type="button" class="opt" data-group="all" aria-pressed="true"><span class="o-name">전체 설계</span><span class="cnt">{total}</span></button>']
    for g in EVIDENCE_GROUPS:
        if group_counts.get(g):
            ev_btns.append(
                f'<button type="button" class="opt" data-group="{esc(g)}" aria-pressed="false"><span class="o-name">{esc(g)}</span><span class="cnt">{group_counts[g]}</span></button>'
            )
    ev_html = "".join(ev_btns)

    cards_html = "\n".join(card(a, i) for i, a in enumerate(articles))

    html_doc = (TEMPLATE
        .replace("__TITLE__", "사우나 사이언스 허브 — 증거 기반 사우나 연구 아카이브")
        .replace("__DESC__", esc("사우나의 과학적 근거: 심혈관, 사망률, 인지, 대사, 회복, 정신건강 등 PubMed 기반 peer-reviewed 연구 및 임상시험 한눈에 보기."))
        .replace("__TOTAL__", str(total))
        .replace("__CLINICAL__", str(clinical))
        .replace("__NCAT__", str(len(cat_counts)))
        .replace("__UPDATED__", esc(updated))
        .replace("__YEARSTATS__", esc(year_stats) or "—")
        .replace("__BOARD__", board_html)
        .replace("__FILTERS__", filter_html)
        .replace("__EVIDENCE_FILTERS__", ev_html)
        .replace("__REPO__", REPO_URL)
        .replace("__ICON_EXT__", ICON_EXT)
        .replace("__CARDS__", cards_html)
        .replace("__EMPTY_HIDDEN__", "" if total == 0 else " hidden"))

    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html_doc)
    print(f"[build] index.html 생성 완료 ({len(articles)}편)", file=sys.stderr)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko" data-theme="light" data-lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<meta name="description" content="__DESC__">
<meta property="og:title" content="__TITLE__">
<meta property="og:description" content="__DESC__">
<meta property="og:type" content="website">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#1b1f22">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='4' fill='%231b1f22'/%3E%3Ctext x='16' y='24' font-family='Arial' font-weight='700' font-size='20' text-anchor='middle' fill='%23f2b33d'%3E1%3C/text%3E%3C/svg%3E">
<script>
/* 첫 페인트 전에 테마·언어 적용(깜빡임 방지): 저장값 > 시스템 설정 */
(function(){var d=document.documentElement,t=null,l=null;
try{t=localStorage.getItem('ssh-theme');l=localStorage.getItem('ssh-lang');}catch(e){}
if(t!=='dark'&&t!=='light'){t=(window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches)?'dark':'light';}
d.setAttribute('data-theme',t);d.setAttribute('data-lang',l==='en'?'en':'ko');})();
</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Semi+Condensed:wght@500;600;700&display=swap">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Gothic+A1:wght@800&text=%EC%82%AC%EC%9A%B0%EB%82%98%20%EC%9D%B4%EC%96%B8%EC%8A%A4%ED%97%88%EB%B8%8C&display=swap">
<style>
:root{
  --ground:#f5f6f3; --panel:#ffffff; --ink:#14181b; --ink2:#4a5258; --rule:#d3d8d5; --rule2:#e6e9e6;
  --accent:#a93d0e; --focus:#a93d0e; --mark:#ffe08a; --hover:#eceeea;
  --board:#1b1f22; --board-ink:#ecebe6; --board-ink2:#aeb3b1; --board-rule:#343a3e; --amber:#f2b33d;
  --num:"Barlow Semi Condensed","Apple SD Gothic Neo","Malgun Gothic",sans-serif;
  --sans:-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR","Segoe UI",sans-serif;
  --shadow:0 1px 2px rgba(20,24,27,.06),0 8px 24px rgba(20,24,27,.08);
  color-scheme:light;
}
[data-theme="dark"]{
  --ground:#121517; --panel:#191d20; --ink:#e7e9e6; --ink2:#a3abae; --rule:#30373b; --rule2:#252b2e;
  --accent:#f0905f; --focus:#f2b33d; --mark:#6b5212; --hover:#1f2427;
  --board:#1f2529; --board-ink:#ecebe6; --board-ink2:#a8adab; --board-rule:#2a2f32;
  --shadow:0 1px 2px rgba(0,0,0,.5),0 8px 24px rgba(0,0,0,.4);
  color-scheme:dark;
}
*,*::before,*::after{box-sizing:border-box}
*{margin:0;padding:0}
[hidden]{display:none!important}
html{-webkit-text-size-adjust:100%;scroll-padding-top:96px}
html{scrollbar-color:var(--rule) var(--ground)}
body{font-family:var(--sans);background:var(--ground);color:var(--ink);line-height:1.6;font-size:16px;-webkit-font-smoothing:antialiased;word-break:keep-all;overflow-wrap:anywhere}
::selection{background:var(--amber);color:#14181b}
a{color:inherit;text-underline-offset:.2em;text-decoration-thickness:1px}
button,input,select{font:inherit;color:inherit}
:focus-visible{outline:2px solid var(--focus);outline-offset:2px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.wrap{max-width:1200px;margin:0 auto;padding:0 32px}
.ic{width:14px;height:14px;flex:none;vertical-align:-2px}
.skip{position:absolute;left:12px;top:-60px;background:var(--amber);color:#14181b;padding:10px 14px;font-weight:700;z-index:50;border-radius:4px}
.skip:focus{top:12px}

/* ── 안내판(마스트헤드): 역 출발 안내판처럼 등급표가 먼저 읽힌다 ── */
.board{background:var(--board);color:var(--board-ink);border-bottom:1px solid var(--board-rule)}
.runhead{display:flex;align-items:center;gap:8px 20px;flex-wrap:wrap;border-bottom:1px solid var(--board-rule);padding:10px 0;font-size:.875rem;color:var(--board-ink2)}
.runhead .src b{color:var(--board-ink);font-weight:600}
.runhead time{white-space:nowrap;font-family:var(--num);font-weight:600;color:var(--amber);font-variant-numeric:tabular-nums;letter-spacing:.01em;font-size:1rem}
.tools{margin-left:auto;display:flex;gap:8px}
.tbtn{display:inline-flex;align-items:center;gap:6px;min-height:40px;padding:0 14px;border:1px solid var(--board-rule);border-radius:6px;background:transparent;color:var(--board-ink);cursor:pointer;font-size:.875rem;transition:background-color .15s,border-color .15s}
.tbtn:hover{background:#262c30;border-color:#4a5157}
.tbtn svg{width:16px;height:16px}
.mast{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,560px);gap:40px 56px;padding:44px 0 48px;align-items:start}
.mast h1{font-family:"Gothic A1",var(--sans);font-weight:800;font-size:3rem;line-height:1.1;letter-spacing:-.03em;color:#fff}
.dek{margin-top:16px;max-width:34em;color:var(--board-ink2);font-size:1.0625rem;line-height:1.7}
.dek b{color:var(--board-ink);font-weight:600}
.nw{white-space:nowrap}
.legend-h{text-wrap:balance;margin-top:28px;font-weight:600;color:var(--board-ink);font-size:.9375rem}
.keytbl{width:100%;border-collapse:collapse;font-size:.9375rem}
.keytbl caption{text-align:left;font-weight:700;color:var(--board-ink);padding-bottom:10px;font-size:1rem}
.keytbl thead th{font-size:.8125rem;font-weight:400;color:var(--board-ink2);padding:0 0 6px;width:auto}
.keytbl thead tr{border-top:0}
.keytbl tr{border-top:1px solid var(--board-rule)}
.keytbl tr:last-child{border-bottom:1px solid var(--board-rule)}
.keytbl th,.keytbl td{padding:8px 0;vertical-align:middle;text-align:left;font-weight:400}
.keytbl th{white-space:nowrap;width:1%;padding-right:16px}
.keytbl th .grade{display:inline-flex;vertical-align:middle}
.b-desc{color:var(--board-ink);padding-right:16px}
.b-n{white-space:nowrap;text-align:right!important;color:var(--board-ink2)}
.b-n b{font-family:var(--num);font-weight:700;font-size:1.25rem;color:var(--amber);font-variant-numeric:tabular-nums;margin-right:2px}
.b-est{display:block;font-size:.75rem;line-height:1.2;color:var(--board-ink2)}
.legend{display:grid;grid-template-columns:repeat(2,max-content);gap:10px 28px;margin-top:12px;font-size:.875rem;color:var(--board-ink2)}
.legend>span{display:inline-flex;align-items:center;gap:10px}
.legend .grade{width:26px;height:26px;font-size:.9375rem}
.board .grade.g-solid{border-color:var(--board-ink2);color:var(--board-ink)}
.board .grade.g-none{color:var(--board-ink2);border-color:var(--board-rule)}
.board .grade.g-est{border-color:var(--board-ink2);color:var(--board-ink)}

/* ── 등급 상자: 승강장 번호판 ── */
.grade{display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;border:1.5px solid var(--ink);border-radius:4px;font-family:var(--num);font-weight:700;font-size:1.5rem;line-height:1;color:var(--ink);font-variant-numeric:tabular-nums;flex:none}
.grade.g-est{border-style:dashed}
.grade.g-none{border-color:var(--rule);color:var(--ink2)}
.grade.g-top,.board .grade.g-top{background:var(--amber);border-color:var(--amber);color:#14181b}
.grade.g-top{border-color:#c98a12}
.keytbl .grade{width:34px;height:34px;font-size:1.25rem}

/* ── 본문 레이아웃: 왼쪽 색인(필터) + 오른쪽 시간표(목록) ── */
.layout{display:grid;grid-template-columns:272px minmax(0,1fr);gap:48px;padding-top:32px;padding-bottom:72px}
.side{position:sticky;top:0;align-self:start;max-height:100vh;overflow:auto;padding:16px 4px 24px 0;scrollbar-width:thin}
.searchbox{position:relative}
.searchbox svg{position:absolute;left:12px;top:50%;width:18px;height:18px;transform:translateY(-50%);color:var(--ink2);pointer-events:none}
.search{caret-color:var(--accent);width:100%;height:46px;padding:0 12px 0 40px;border:1.5px solid var(--rule);border-radius:6px;background:var(--panel);font-size:1rem;transition:border-color .15s}
input[type=search]::-webkit-search-cancel-button{filter:grayscale(1);cursor:pointer}
.search::placeholder{color:var(--ink2);opacity:1}
.search:hover{border-color:var(--ink2)}
.search:focus{outline:none;border-color:var(--ink)}
.search:focus-visible{outline:2px solid var(--focus);outline-offset:1px}
.fbtn-toggle{display:none}
.panel{margin-top:20px}
.grp+.grp{margin-top:22px}
.grp h2{font-size:.875rem;font-weight:700;color:var(--ink);padding-bottom:8px;border-bottom:1.5px solid var(--ink);margin-bottom:4px;display:flex;justify-content:space-between;align-items:baseline}
.grp h2 small{font-weight:400;color:var(--ink2);font-size:.8125rem}
.sortsel{width:100%;height:44px;padding:0 36px 0 12px;border:1.5px solid var(--rule);border-radius:6px;background:var(--panel) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='m4 6 4 4 4-4' fill='none' stroke='%23737b80' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E") no-repeat right 12px center/14px;appearance:none;-webkit-appearance:none;cursor:pointer;font-size:.9375rem;margin-top:8px}
.sortsel:hover{border-color:var(--ink2)}
.opts{display:flex;flex-direction:column}
.opt{display:flex;align-items:center;gap:10px;width:100%;min-height:40px;padding:6px 10px;border:0;border-radius:4px;background:none;cursor:pointer;text-align:left;font-size:.9375rem;transition:background-color .15s}
.opt:hover{background:var(--hover)}
.opt .o-name{flex:1}
.opt .cnt{font-family:var(--num);font-weight:600;font-variant-numeric:tabular-nums;color:var(--ink2);font-size:.9375rem}
.sw{width:18px;height:10px;border-radius:999px;background:var(--c);flex:none}
.sw-all{background:none;border:1.5px solid var(--ink2)}
.opt[aria-pressed="true"]{background:var(--ink);color:var(--ground);font-weight:600}
.opt[aria-pressed="true"] .cnt{color:var(--ground)}
.opt[aria-pressed="true"] .sw-all{border-color:var(--ground)}
.opt[aria-pressed="true"] .sw{box-shadow:0 0 0 1.5px var(--ground)}

.listhead{display:flex;align-items:baseline;gap:8px 16px;flex-wrap:wrap;padding:16px 0 14px;border-bottom:2px solid var(--ink)}
.listhead h2{font-size:1.25rem;font-weight:800;letter-spacing:-.01em}
.count{font-size:.9375rem;color:var(--ink2)}
.count b{font-family:var(--num);font-weight:700;color:var(--ink);font-size:1.125rem;font-variant-numeric:tabular-nums}
.reset{border:0;background:none;color:var(--accent);font-weight:600;cursor:pointer;text-decoration:underline;text-underline-offset:.2em;min-height:32px;font-size:.9375rem}
.reset:hover{text-decoration-thickness:2px}
.cols{display:grid;grid-template-columns:64px 44px minmax(0,1fr);gap:20px;padding:8px 0;border-bottom:1px solid var(--rule);font-size:.8125rem;color:var(--ink2)}

.note{margin:20px 0 4px;border:1px solid var(--rule);border-radius:6px;background:var(--panel)}
.note summary{cursor:pointer;font-weight:600;padding:12px 16px;min-height:44px;display:flex;align-items:center;gap:8px;list-style:none}
.note summary::-webkit-details-marker{display:none}
.note summary .chev{transition:transform .2s}
.note[open] summary .chev{transform:rotate(180deg)}
.note ul{padding:0 20px 16px 36px;color:var(--ink2);font-size:.9375rem;max-width:72ch}
.note li{margin:6px 0}
.note li b{color:var(--ink)}
.note a{color:var(--accent)}

/* ── 목록 한 줄 = 시간표의 한 행 ── */
.entry{display:grid;grid-template-columns:64px 44px minmax(0,1fr);gap:20px;padding:22px 0 24px;border-bottom:1px solid var(--rule)}
.when{font-family:var(--num);font-weight:600;font-size:1.25rem;line-height:44px;font-variant-numeric:tabular-nums;color:var(--ink)}
.design{display:none}
.meta .ds{color:var(--ink);font-weight:600}
@media (min-width:901px){.meta .ds+.src{font-weight:500}}
.entry h3{font-size:1.1875rem;font-weight:700;line-height:1.45;letter-spacing:-.01em;margin-top:4px;text-wrap:pretty}
.entry h3 a{text-decoration:none}
.entry h3 a:hover .t-main{text-decoration:underline;text-decoration-thickness:1.5px}
.t-en.t-sub{display:block;font-weight:400;font-size:.9375rem;color:var(--ink2);margin-top:4px;line-height:1.45}
.lines{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 2px;list-style:none}
.line{font-size:.8125rem;font-weight:600;line-height:1;color:#fff;background:var(--c);padding:5px 10px;border-radius:999px}
.abs{position:relative;margin-top:12px;max-width:72ch;font-size:1rem;line-height:1.75;color:var(--ink)}
.abs p{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
.abs.open p{display:block;-webkit-line-clamp:unset}
.abs .t-en{display:none}
[data-lang="en"] .t-ko{display:none}
[data-lang="en"] .abs .t-en,.abs .t-en:only-child{display:inline}
[data-lang="en"] .t-en.t-sub{font-size:inherit;font-weight:inherit;color:inherit;margin-top:0;line-height:inherit}
.abs-btn{display:inline-flex;align-items:center;gap:6px;margin-top:6px;min-height:40px;padding:0 2px;border:0;background:none;color:var(--accent);font-weight:600;font-size:.9375rem;cursor:pointer}
.abs-btn:hover .abs-lbl{text-decoration:underline;text-underline-offset:.2em}
.abs-btn .chev{transition:transform .2s}
.abs-btn[aria-expanded="true"] .chev{transform:rotate(180deg)}
.abs-none{margin-top:10px;font-size:.9375rem;color:var(--ink2)}
.meta{margin-top:10px;font-size:.875rem;color:var(--ink2);line-height:1.55}
.meta .src{color:var(--ink);font-weight:600}
.meta .cite{font-family:var(--num);font-variant-numeric:tabular-nums;font-weight:500;margin-left:4px}
.links{display:flex;flex-wrap:wrap;gap:4px 18px;margin-top:4px}
.lk{display:inline-flex;align-items:center;gap:5px;min-height:36px;font-size:.875rem;font-weight:600;color:var(--accent);text-decoration:none}
.lk:hover{text-decoration:underline}
mark{background:var(--mark);color:inherit;border-radius:2px;padding:0 1px}

.nores{padding:56px 0;text-align:center;color:var(--ink2)}
.nores p:first-child{font-size:1.125rem;color:var(--ink);font-weight:600;margin-bottom:6px}
.nores .reset{margin-top:10px;min-height:44px}
.yearline{margin-top:28px;font-size:.875rem;color:var(--ink2)}

.totop{position:fixed;right:20px;bottom:20px;width:48px;height:48px;display:flex;align-items:center;justify-content:center;border:1px solid var(--rule);border-radius:50%;background:var(--panel);color:var(--ink);cursor:pointer;box-shadow:var(--shadow);z-index:30;opacity:0;visibility:hidden;transform:translateY(8px);transition:opacity .2s,transform .2s cubic-bezier(.2,.8,.2,1),visibility 0s .2s}
.totop.show{opacity:1;visibility:visible;transform:none;transition:opacity .2s,transform .2s cubic-bezier(.2,.8,.2,1)}
.totop svg{width:20px;height:20px}

footer{background:var(--board);color:var(--board-ink2);font-size:.875rem;line-height:1.7}
footer .wrap{padding-top:28px;padding-bottom:36px;display:flex;flex-wrap:wrap;gap:10px 32px;justify-content:space-between}
footer a{color:var(--board-ink)}
footer p{max-width:60ch}

@media (max-width:1100px){
  .mast{grid-template-columns:1fr;gap:32px}
  .keytbl{max-width:640px}
}
@media (max-width:900px){
  .wrap{padding:0 20px}
  html{scroll-padding-top:80px}
  .layout{display:block;padding-top:0}
  .side{position:sticky;top:0;z-index:20;max-height:none;overflow:visible;background:var(--ground);margin:0 -20px;padding:10px 20px;border-bottom:1px solid var(--rule)}
  .side-row{display:flex;gap:8px}
  .searchbox{flex:1}
  .fbtn-toggle{display:inline-flex;align-items:center;gap:6px;height:46px;padding:0 14px;border:1.5px solid var(--rule);border-radius:6px;background:var(--panel);cursor:pointer;font-weight:600;font-size:.9375rem;white-space:nowrap}
  .fbtn-toggle[aria-expanded="true"]{border-color:var(--ink);background:var(--ink);color:var(--ground)}
  .fbtn-toggle .badge{font-family:var(--num);font-weight:700;min-width:20px;height:20px;border-radius:10px;background:var(--accent);color:#fff;font-size:.8125rem;display:inline-flex;align-items:center;justify-content:center;padding:0 5px}
  .fbtn-toggle .badge[hidden]{display:none}
  .panel{display:none;margin-top:12px;max-height:calc(100vh - 140px);overflow:auto;padding-bottom:6px}
  .side.open .panel{display:block}
  .opts{flex-direction:row;flex-wrap:wrap;gap:6px;margin-top:8px}
  .opt{width:auto;min-height:44px;border:1.5px solid var(--rule);border-radius:6px;padding:6px 12px;gap:8px}
  .opt[aria-pressed="true"]{border-color:var(--ink)}
  .grp h2{border-bottom-width:1px}
  .mast{padding:28px 0 32px}
  .mast h1{font-size:2.125rem}
  .dek{font-size:1rem}
  .listhead{padding-top:20px}
  .cols{display:none}
  .entry{grid-template-columns:44px minmax(0,1fr);gap:4px 14px;padding:20px 0 22px}
  .when{display:none}
  .design{display:block;font-size:.875rem;color:var(--ink2);line-height:1.4;padding-top:1px}
  .yr-m{font-family:var(--num);font-weight:600;color:var(--ink);font-size:1.0625rem;margin-right:6px}
  .meta .ds{display:none}
  .body{display:contents}
  .design{grid-column:2;align-self:center}
  .entry h3,.lines,.abs,.abs-btn,.abs-none,.meta,.links{grid-column:1 / -1}
  .abs-btn{justify-self:start;min-height:44px}
  .lk{min-height:44px}
  .links{gap:0 20px;margin-top:0}
  .entry h3{font-size:1.125rem;margin-top:8px}
}
@media (max-width:560px){
  .runhead{flex-wrap:nowrap;gap:12px}
  .runhead .rh-opt{display:none}
  .tools{margin-left:auto;gap:6px}
  .tbtn{width:44px;height:44px;padding:0;justify-content:center}
  .tbtn svg{width:18px;height:18px}
  .tbtn span{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
  .legend .lg-x{display:none}
  .keytbl .b-desc{font-size:.875rem;line-height:1.45}
  .keytbl th,.keytbl td{padding:6px 0}
  .keytbl th{padding-right:12px}
  .keytbl .b-desc{padding-right:10px}
  .legend{grid-template-columns:1fr;gap:6px;font-size:.8125rem}
  .legend .grade{width:22px;height:22px;font-size:.8125rem}
  .legend-h{margin-top:14px}
  .keytbl .grade{width:28px;height:28px;font-size:1.0625rem}
  .mast{padding:20px 0 20px;gap:18px}
  .dek{margin-top:10px;font-size:.9375rem;line-height:1.6}
  .mast h1{font-size:1.875rem}
  footer .wrap{flex-direction:column}
}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{transition-duration:0s!important;animation-duration:0s!important}
  html{scroll-behavior:auto}
}
</style>
</head>
<body>
<a class="skip" href="#list">목록으로 건너뛰기</a>
<header class="board">
  <div class="wrap">
    <div class="runhead">
      <span class="src"><b>PubMed</b> 논문 __TOTAL__편 · <span class="rh-opt">매일 자동 수집 · </span><span class="nw">최종 갱신 <time datetime="__UPDATED__">__UPDATED__</time></span></span>
      <div class="tools">
        <button type="button" class="tbtn" id="lang" aria-pressed="false"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 3.5h7M5.5 2v1.5M3.5 3.5c.6 2.6 2.4 4.6 5 5.5M7.5 3.5c-.6 2.7-2.6 5-5.5 6M9 14l2.5-6 2.5 6M9.8 12h3.4" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg><span>원문 보기</span></button>
        <button type="button" class="tbtn" id="dark" aria-pressed="false"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="5.6" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M8 2.4a5.6 5.6 0 0 1 0 11.2Z" fill="currentColor"/></svg><span>다크 모드</span></button>
      </div>
    </div>
    <div class="mast">
      <div>
        <h1>사우나 사이언스 허브</h1>
        <p class="dek">사우나와 온열요법이 몸에 어떤 영향을 주는지, <b>peer-reviewed 연구</b>만 모아 근거 수준별로 정리했다. 제목과 초록은 기계번역 한국어로 읽고, 원문은 언제든 펼쳐 볼 수 있다.</p>
        <p class="legend-h">읽는 법 — 상자 속 숫자가 작을수록 근거가 강하다.</p>
        <p class="legend"><span class="lg-x"><span class="grade g-solid g-top" aria-hidden="true">1</span>가장 강한 근거(1급)</span><span><span class="grade g-solid" aria-hidden="true">3</span>PubMed 출판 유형 기준</span><span><span class="grade g-est" aria-hidden="true">3</span>키워드로 추정 · 한 단계 낮춤</span><span class="lg-x"><span class="grade g-none" aria-hidden="true">–</span>등급 미상</span></p>
      </div>
      <div>
        <table class="keytbl">
          <caption>근거 등급표</caption>
          <thead><tr><th scope="col">등급</th><th scope="col">연구 설계</th><th scope="col" class="b-n">편수</th></tr></thead>
          <tbody>
__BOARD__
          </tbody>
        </table>
      </div>
    </div>
  </div>
</header>

<div class="wrap layout">
  <aside class="side" id="side" aria-label="검색과 필터">
    <div class="side-row">
      <div class="searchbox">
        <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="m13 13 4 4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>
        <input id="search" class="search" type="search" placeholder="제목·초록·저널·저자 검색" aria-label="논문 검색 (제목·초록·저널·저자)" autocomplete="off">
      </div>
      <button type="button" class="fbtn-toggle" id="fbtn" aria-expanded="false" aria-controls="panel">필터<span class="badge" id="fbadge" hidden></span></button>
    </div>
    <div class="panel" id="panel">
      <div class="grp">
        <h2><label for="sort">정렬</label></h2>
        <select class="sortsel" id="sort">
          <option value="latest">최신순</option>
          <option value="evidence">근거 수준순</option>
          <option value="clinical">임상시험 우선</option>
        </select>
      </div>
      <div class="grp">
        <h2 id="h-cat">주제</h2>
        <div class="opts" id="catFilters" role="group" aria-labelledby="h-cat">__FILTERS__</div>
      </div>
      <div class="grp">
        <h2 id="h-ev">연구 설계 <small>근거 등급의 바탕</small></h2>
        <div class="opts" id="evFilters" role="group" aria-labelledby="h-ev">__EVIDENCE_FILTERS__</div>
      </div>
    </div>
  </aside>

  <main id="list" tabindex="-1">
    <div class="listhead">
      <h2>연구 목록</h2>
      <p class="count" aria-live="polite"><b id="shown">__TOTAL__</b> / __TOTAL__편 표시</p>
      <button type="button" class="reset" id="reset" hidden>필터 초기화</button>
    </div>
    <details class="note">
      <summary>이 아카이브는 어떻게 만들어졌나 (방법론)<svg class="ic chev" viewBox="0 0 16 16" aria-hidden="true"><path d="m4 6 4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg></summary>
      <ul>
        <li><b>출처</b>: <a href="https://pubmed.ncbi.nlm.nih.gov/" target="_blank" rel="noopener">PubMed</a>(NCBI)의 peer-reviewed 논문 메타데이터. 키 없이 무료 E-utilities로 매일 수집한다.</li>
        <li><b>근거 수준</b>: 출판 유형별로 RCT·임상시험·메타분석·코호트 등을 라벨링하고 1~5급으로 표시한다(1급=가장 높은 근거). 1급은 진한 상자로 표시한다.</li>
        <li><b>(추정) 라벨</b>: PubMed 출판 유형이 아직 'Journal Article'뿐인 최신 논문은 제목·초록의 설계 키워드(randomized, cohort, cross-sectional 등)로 유형을 추정해 한 단계 낮춰 표시한다(점선 상자). 휴리스틱이라 틀릴 수 있으니 원문을 확인하라. 단서가 없으면 '원저(유형 미표기)·등급 미상'이다.</li>
        <li><b>번역</b>: 제목·초록은 기계번역으로 한국어를 제공한다(원문 보기로 전환). 번역 품질은 참고용이며 정확한 내용은 원문 링크를 확인하라.</li>
        <li><b>주제 분류</b>: 초록 키워드 기반 자동 태깅(심혈관·사망률·인지·대사·호흡기·회복·정신건강·통증·염증).</li>
        <li><b>면책</b>: 교육·정보 목적이며 의학적 조언을 대체하지 않는다. 사우나 이용은 건강 상태에 따라 전문의와 상담하라.</li>
      </ul>
    </details>
    <div class="cols" aria-hidden="true"><span>연도</span><span>등급</span><span>연구 설계 · 논문</span></div>
    <div class="grid" id="grid">
__CARDS__
    </div>
    <div class="nores" id="nores"__EMPTY_HIDDEN__>
      <p>조건에 맞는 논문이 없습니다.</p>
      <p>검색어를 줄이거나 주제·설계 필터를 풀어 보세요.</p>
      <button type="button" class="reset" id="reset2">필터 초기화</button>
    </div>
    <p class="yearline">연도별 분포: __YEARSTATS__</p>
  </main>
</div>

<button type="button" class="totop" id="totop" aria-label="맨 위로"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 16V4M5 9l5-5 5 5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg></button>

<footer>
  <div class="wrap">
    <p>사우나 사이언스 허브 · <a href="https://pubmed.ncbi.nlm.nih.gov/" target="_blank" rel="noopener">PubMed</a> 기반 무료·키 없는 자동 수집. 모든 항목은 원논문(PubMed)으로 연결된다. 본 아카이브는 교육·정보 목적이며 의학적 조언을 대체하지 않는다.</p>
    <p><a href="__REPO__" target="_blank" rel="noopener">소스 코드 (GitHub)</a></p>
  </div>
</footer>

<script>
(function() {
  var root = document.documentElement;
  var grid = document.getElementById('grid');
  var cards = Array.prototype.slice.call(grid.querySelectorAll('.entry'));
  var search = document.getElementById('search');
  var nores = document.getElementById('nores');
  var shownEl = document.getElementById('shown');
  var sortSel = document.getElementById('sort');
  var resetBtn = document.getElementById('reset');
  var fbadge = document.getElementById('fbadge');
  var activeCat = 'all', activeGroup = 'all';
  function norm(s){ return (s||'').toLowerCase(); }
  function toInt(v){ var n=parseInt(v,10); return isNaN(n)?0:n; }

  // 검색 색인: 화면 텍스트(한/영 제목·초록·저널) + 숨은 전체 저자명 — 한 번만 만든다
  cards.forEach(function(c){
    var cats; try { cats = JSON.parse(c.getAttribute('data-cats')||'[]'); } catch(e){ cats = []; }
    c._cats = cats;
    c._text = norm(c.querySelector('.body').textContent + ' ' + (c.getAttribute('data-authors')||''));
  });

  function apply() {
    var q = norm(search.value).trim();
    var list = cards.filter(function(c){
      var catOk = activeCat==='all' || c._cats.indexOf(activeCat)!==-1;
      var grpOk = activeGroup==='all' || c.getAttribute('data-group')===activeGroup;
      return catOk && grpOk && (!q || c._text.indexOf(q)!==-1);
    });
    var mode = sortSel.value;
    function yr(a,b){ return toInt(b.getAttribute('data-year'))-toInt(a.getAttribute('data-year')) || toInt(a.getAttribute('data-idx'))-toInt(b.getAttribute('data-idx')); }
    list.sort(function(a,b){
      if(mode==='evidence'){ return toInt(a.getAttribute('data-rank'))-toInt(b.getAttribute('data-rank')) || yr(a,b); }
      if(mode==='clinical'){ return toInt(b.getAttribute('data-clinical'))-toInt(a.getAttribute('data-clinical')) || yr(a,b); }
      return yr(a,b);
    });
    cards.forEach(function(c){ c.hidden = true; clearHL(c); });
    list.forEach(function(c){ c.hidden = false; grid.appendChild(c); if(q) highlight(c,q); });
    shownEl.textContent = list.length;
    nores.hidden = list.length!==0;
    var nf = (activeCat!=='all'?1:0) + (activeGroup!=='all'?1:0);
    resetBtn.hidden = !(nf || q);
    fbadge.hidden = !nf; fbadge.textContent = nf || '';
    syncURL(q);
    if(typeof fitAbstracts==='function') fitAbstracts();
  }

  // 현재 필터/검색을 URL 쿼리에 반영 (공유용)
  function syncURL(q){
    try {
      var p = new URLSearchParams();
      if(q) p.set('q', q);
      if(activeCat!=='all') p.set('cat', activeCat);
      if(activeGroup!=='all') p.set('grp', activeGroup);
      if(sortSel.value!=='latest') p.set('sort', sortSel.value);
      var s = p.toString();
      history.replaceState(null, '', s ? (location.pathname+'?'+s) : location.pathname);
    } catch(e){}
  }

  // 검색어 강조: 텍스트 노드만 감싼다(마크업·엔티티를 건드리지 않음)
  function highlight(card, q){
    card.querySelectorAll('h3 a, .abs p').forEach(function(node){
      var walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT, null);
      var texts = [], t;
      while((t = walker.nextNode())) texts.push(t);
      texts.forEach(function(tn){
        var s = tn.nodeValue, low = s.toLowerCase(), i = low.indexOf(q);
        if(i===-1) return;
        var frag = document.createDocumentFragment(), last = 0;
        while(i!==-1){
          frag.appendChild(document.createTextNode(s.slice(last, i)));
          var m = document.createElement('mark'); m.textContent = s.slice(i, i+q.length); frag.appendChild(m);
          last = i + q.length; i = low.indexOf(q, last);
        }
        frag.appendChild(document.createTextNode(s.slice(last)));
        tn.parentNode.replaceChild(frag, tn);
      });
    });
  }
  function clearHL(card){
    card.querySelectorAll('mark').forEach(function(m){
      var p=m.parentNode; if(!p) return;
      p.replaceChild(document.createTextNode(m.textContent), m); p.normalize();
    });
  }

  var timer;
  search.addEventListener('input', function(){ clearTimeout(timer); timer = setTimeout(apply, 120); });
  sortSel.addEventListener('change', apply);
  function press(sel, btn){
    document.querySelectorAll(sel).forEach(function(x){ x.setAttribute('aria-pressed', x===btn ? 'true' : 'false'); });
  }
  function bindFilters(sel, attr, cb){
    document.querySelectorAll(sel).forEach(function(b){
      b.addEventListener('click', function(){ press(sel, b); cb(b.getAttribute(attr)); apply(); });
    });
  }
  bindFilters('#catFilters .opt', 'data-cat', function(v){ activeCat=v; });
  bindFilters('#evFilters .opt', 'data-group', function(v){ activeGroup=v; });
  function resetAll(){
    activeCat='all'; activeGroup='all'; search.value='';
    press('#catFilters .opt', document.querySelector('#catFilters .opt'));
    press('#evFilters .opt', document.querySelector('#evFilters .opt'));
    apply();
  }
  resetBtn.addEventListener('click', resetAll);
  document.getElementById('reset2').addEventListener('click', function(){ resetAll(); search.focus(); });

  // 모바일: 필터 패널 열고 닫기
  var side = document.getElementById('side'), fbtn = document.getElementById('fbtn');
  fbtn.addEventListener('click', function(){
    var open = !side.classList.contains('open');
    side.classList.toggle('open', open);
    fbtn.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
  document.addEventListener('keydown', function(e){
    if(e.key==='Escape' && side.classList.contains('open')){ side.classList.remove('open'); fbtn.setAttribute('aria-expanded','false'); fbtn.focus(); }
  });

  // 공유 링크 복원: URL 쿼리에서 필터/검색/정렬 적용
  try {
    var u = new URLSearchParams(location.search);
    if(u.get('q')){ search.value = u.get('q'); }
    document.querySelectorAll('#catFilters .opt').forEach(function(b){
      if(u.get('cat') && b.getAttribute('data-cat')===u.get('cat')){ press('#catFilters .opt', b); activeCat=u.get('cat'); }
    });
    document.querySelectorAll('#evFilters .opt').forEach(function(b){
      if(u.get('grp') && b.getAttribute('data-group')===u.get('grp')){ press('#evFilters .opt', b); activeGroup=u.get('grp'); }
    });
    if(u.get('sort') && sortSel.querySelector('option[value="'+u.get('sort')+'"]')){ sortSel.value=u.get('sort'); }
  } catch(e){}

  function store(k, v){ try { localStorage.setItem(k, v); } catch(e){} }

  // 언어 토글 (한국어 <-> 원문)
  var langBtn = document.getElementById('lang');
  function setLang(l, save){
    root.setAttribute('data-lang', l);
    langBtn.querySelector('span').textContent = l==='ko' ? '원문 보기' : '한국어 보기';
    langBtn.setAttribute('aria-pressed', l==='en' ? 'true' : 'false');
    if(save) store('ssh-lang', l);
  }
  setLang(root.getAttribute('data-lang')==='en' ? 'en' : 'ko', false);
  langBtn.addEventListener('click', function(){ setLang(root.getAttribute('data-lang')==='ko' ? 'en' : 'ko', true); });

  // 다크모드 (기본값은 시스템 설정, 누르면 저장)
  var btn = document.getElementById('dark');
  function setDark(on, save){
    root.setAttribute('data-theme', on?'dark':'light');
    btn.querySelector('span').textContent = on ? '라이트 모드' : '다크 모드';
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    if(save) store('ssh-theme', on?'dark':'light');
  }
  setDark(root.getAttribute('data-theme')==='dark', false);
  btn.addEventListener('click', function(){ setDark(root.getAttribute('data-theme')!=='dark', true); });

  // 맨 위로
  var top = document.getElementById('totop');
  var ticking = false;
  window.addEventListener('scroll', function(){
    if(ticking) return; ticking = true;
    requestAnimationFrame(function(){ top.classList.toggle('show', window.scrollY>600); ticking = false; });
  }, {passive:true});
  top.addEventListener('click', function(){
    var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    window.scrollTo({top:0, behavior: reduce ? 'auto' : 'smooth'});
    search.focus({preventScroll:true});
  });

  // 초록 펼침/접힘 토글
  document.querySelectorAll('.abs-btn').forEach(function(t){
    var el = document.getElementById(t.getAttribute('aria-controls'));
    if(!el) return;
    t.addEventListener('click', function(){
      var open = !el.classList.contains('open');
      el.classList.toggle('open', open);
      t.setAttribute('aria-expanded', open ? 'true' : 'false');
      t.querySelector('.abs-lbl').textContent = open ? '초록 접기' : '초록 펼치기';
    });
  });

  // 세 줄 안에 다 들어가는 짧은 초록은 펼치기 버튼을 숨긴다(언어·화면 폭이 바뀌면 다시 계산)
  function fitAbstracts(){
    document.querySelectorAll('.abs-btn').forEach(function(t){
      var el = document.getElementById(t.getAttribute('aria-controls'));
      if(!el || el.classList.contains('open') || el.closest('.entry').hidden) return;
      var p = el.firstElementChild;
      t.hidden = p.scrollHeight <= p.clientHeight + 2;
    });
  }
  var rz;
  window.addEventListener('resize', function(){ clearTimeout(rz); rz = setTimeout(fitAbstracts, 150); });
  langBtn.addEventListener('click', fitAbstracts);

  apply();
  fitAbstracts();
})();
</script>
</body>
</html>"""


if __name__ == "__main__":
    build()
