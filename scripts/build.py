#!/usr/bin/env python3
"""
Sauna Science Hub — 빌드 타임 정적 사이트 생성기 (v4).

data/research.json 을 읽어 index.html 을 생성한다.
- 주제 × 근거 등급 지도(논문 수 = 원 크기, 근거 등급 = 색) — 칸을 누르면 그 조합으로 걸러진다
- 목록의 각 논문은 왼쪽 근거 막대(5칸)·등급·연구 설계가 제목보다 먼저 읽힌다
- 검색·근거 등급·주제·연구 설계 필터, 정렬(최신/근거/임상), 공유 URL(q·cat·grp·grade·sort)
- 한국어/원문 토글, 라이트/다크(시스템 설정 기본) — localStorage 키 ssh-lang·ssh-theme
- 브라우저 측 데이터 파싱 없이 완성된 정적 HTML 출력. 외부 의존성 없음(웹폰트만 Pretendard CDN).
- 색은 근거 등급에만 쓴다(한 가지 파랑의 진하기). 주제는 색 없이 글자로 표시한다.
"""
import json
import html
import math
import sys
from collections import Counter, OrderedDict
from datetime import date

DATA = "data/research.json"
OUT = "index.html"
REPO_URL = "https://github.com/MoriochoRadio/sauna-science-hub"

# 주제(표시 순서). 두 번째 값은 긴 이름(접근성 라벨용)
CATEGORY_META = OrderedDict([
    ("심혈관", "심혈관 건강"),
    ("사망률·수명", "사망률 · 수명"),
    ("인지·뇌", "인지 · 뇌"),
    ("대사·체중", "대사 · 체중"),
    ("호흡기", "호흡기"),
    ("회복·운동", "회복 · 운동"),
    ("정신건강", "정신건강"),
    ("통증·염증", "통증 · 염증"),
    ("기타", "기타"),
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

# 등급 기준 (EVIDENCE_RANK 와 같은 기준). 키 "none" = 등급 미상
GRADE_KEY = [
    ("1", "무작위 대조 시험(RCT), 메타분석"),
    ("2", "대조 임상시험, 체계적 문헌고찰"),
    ("3", "임상시험, 코호트, 환자-대조 연구"),
    ("4", "리뷰, 관찰 연구, 단면 연구"),
    ("5", "증례 보고, 논평, 서신"),
    ("none", "출판 유형 미표기, 연구 프로토콜"),
]


def esc(s):
    """본문·속성 겸용 이스케이프(따옴표 포함 — 제목의 " 가 속성을 끊지 않도록)."""
    return html.escape(str(s or ""), quote=True)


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


def grade_key_of(evidence):
    """필터·지도용 등급 키: '1'~'5' 또는 'none'"""
    _, rank, state = grade_of(evidence)
    return "none" if state == "none" else str(rank)


def grade_name(key):
    return "등급 미상" if key == "none" else f"{key}등급"


def meter(key, state="solid", cls=""):
    """근거 막대: 다섯 칸 중 (6 - 등급)칸을 채운다. 1등급 = 다섯 칸, 미상 = 빈 막대."""
    filled = 0 if key == "none" else 6 - int(key)
    st = " est" if state == "est" else ""
    extra = f" {cls}" if cls else ""
    return (f'<span class="meter g{key} f{filled}{st}{extra}" aria-hidden="true">'
            '<i></i><i></i><i></i><i></i><i></i></span>')


def load():
    try:
        with open(DATA, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[build] {DATA} 없음 — 빈 사이트 생성", file=sys.stderr)
        return {"updated": str(date.today()), "count": 0, "articles": []}


ICON_EXT = ('<svg class="ic" viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3h7v7M13 3 4 12" '
            'fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>')
ICON_CHEV = ('<svg class="ic chev" viewBox="0 0 16 16" aria-hidden="true"><path d="m4 6 4 4 4-4" fill="none" '
             'stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>')
ICON_X = ('<svg class="ic" viewBox="0 0 16 16" aria-hidden="true"><path d="m4.5 4.5 7 7m0-7-7 7" fill="none" '
          'stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>')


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
    tags_html = "".join(f'<li>{esc(c)}</li>' for c in cats)
    authors = a.get("authors", [])
    if authors:
        author_str = ", ".join(authors[:3]) + (f" 외\u00a0{len(authors)-3}명" if len(authors) > 3 else "")
    else:
        author_str = "저자 미상"
    evidence = a.get("evidence", "기타")
    mark, rank, state = grade_of(evidence)
    gkey = grade_key_of(evidence)
    group = ev_group(evidence)
    if state == "est":
        ev_note = "제목·초록 키워드로 추정한 설계라 한 단계 낮춰 표시"
        grade_label = f"근거 {rank}등급(추정)"
        grade_txt = f'{rank}등급<span class="g-est">추정</span>'
    elif state == "none":
        ev_note = "PubMed 출판 유형이 'Journal Article'뿐이라 등급을 매기지 않음"
        grade_label = "근거 등급 미상"
        grade_txt = "등급 미상"
    else:
        ev_note = "PubMed 출판 유형 기준"
        grade_label = f"근거 {rank}등급"
        grade_txt = f"{rank}등급"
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
        abs_html = f'<div class="abs" id="abs-{pmid}"><p>{abs_inner}</p></div>'
        abs_btn = (f'<button type="button" class="abs-btn" aria-expanded="false" aria-controls="abs-{pmid}">'
                   f'<span class="abs-lbl">초록 펼치기</span>{ICON_CHEV}</button>')
    else:
        abs_html = '<p class="abs-none">초록이 없는 문서입니다. PubMed에서 원문을 확인하세요.</p>'
        abs_btn = ""
    year = esc(a.get("year", "")) or "연도 미상"
    journal = esc(a.get("journal", "")) or "출처 미상"
    cite = esc(citation(a))
    url = esc(a.get("url", ""))
    doi = a.get("doi", "")
    doi_html = (f'<a class="lk" href="https://doi.org/{esc(doi)}" target="_blank" rel="noopener">DOI{ICON_EXT}</a>'
                if doi else "")
    # 화면에 없는 전체 저자명만 검색용 속성으로 둔다 (본문 텍스트는 브라우저에서 DOM 으로 읽음)
    search_extra = esc(" ".join(authors).lower())
    return f"""
<article class="entry" data-idx="{idx}" data-year="{esc(a.get('year', '0'))}" data-rank="{rank}" data-grade="{gkey}" data-clinical="{clinical}" data-group="{esc(group)}" data-cats="{esc(json.dumps(cats, ensure_ascii=False))}" data-authors="{search_extra}">
  <div class="ev" title="{esc(grade_label)} — {esc(ev_note)}">
    {meter(gkey, state)}
    <p class="ev-grade"><span class="sr">{esc(grade_label)}</span><span aria-hidden="true">{grade_txt}</span></p>
    <p class="ev-design">{esc(evidence)}</p>
  </div>
  <div class="body">
    <p class="src"><span class="yr">{year}</span><span class="jr">{journal}</span>{(' <span class="cite">' + cite + '</span>') if cite else ''}</p>
    <h3><a href="{url}" target="_blank" rel="noopener">{title_html}</a></h3>
    <ul class="tags" aria-label="주제">{tags_html}</ul>
    {abs_html}
    <div class="foot">{abs_btn}<p class="au">{esc(author_str)}</p><p class="links"><a class="lk" href="{url}" target="_blank" rel="noopener">PubMed {pmid}{ICON_EXT}</a>{doi_html}</p></div>
  </div>
</article>"""


def evidence_map(articles):
    """주제 × 근거 등급 지도(표). 원 지름 = 논문 수(제곱근 비례), 색 = 등급."""
    keys = [k for k, _ in GRADE_KEY]
    cell, cell_est = Counter(), Counter()
    col_tot, col_est = Counter(), Counter()
    row_tot = Counter()
    for a in articles:
        ev = a.get("evidence", "기타")
        _, _, state = grade_of(ev)
        g = grade_key_of(ev)
        col_tot[g] += 1
        if state == "est":
            col_est[g] += 1
        for c in a.get("categories") or ["기타"]:
            cell[(c, g)] += 1
            row_tot[c] += 1
            if state == "est":
                cell_est[(c, g)] += 1
    mx = max(cell.values()) if cell else 1

    def dot(n, g):
        d = math.sqrt(n / mx)
        return f'<span class="dot g{g}" style="--d:{d:.2f}" aria-hidden="true"></span>'

    head = "".join(
        f'<th scope="col"><span class="h-full">{grade_name(k)}</span>'
        f'<span class="h-short" aria-hidden="true">{"미상" if k == "none" else k}</span></th>' for k in keys)
    rows = []
    for c in CATEGORY_META:
        if not row_tot.get(c):
            continue
        tds = []
        for g in keys:
            n = cell.get((c, g), 0)
            if not n:
                tds.append('<td><span class="nil" aria-label="0편">·</span></td>')
                continue
            est = cell_est.get((c, g), 0)
            est_txt = f", 그중 추정 {est}편" if est else ""
            label = f"{c} {grade_name(g)} {n}편{est_txt}"
            tds.append(
                f'<td><button type="button" class="cellbtn" data-cat="{esc(c)}" data-grade="{g}" '
                f'aria-pressed="false" aria-label="{esc(label)}" title="{esc(label)}">'
                f'{dot(n, g)}<span class="n" aria-hidden="true">{n}</span></button></td>')
        rows.append(f'<tr><th scope="row">{esc(c)}</th>{"".join(tds)}'
                    f'<td class="tot">{row_tot[c]}</td></tr>')
    foot = []
    for g in keys:
        n = col_tot.get(g, 0)
        est = col_est.get(g, 0)
        est_txt = f", 그중 추정 {est}편" if est else ""
        label = f"전체 논문 {grade_name(g)} {n}편{est_txt}"
        if n:
            foot.append(f'<td><button type="button" class="cellbtn colbtn" data-cat="all" data-grade="{g}" '
                        f'aria-pressed="false" aria-label="{esc(label)}" title="{esc(label)}">'
                        f'<span class="n">{n}</span></button></td>')
        else:
            foot.append('<td><span class="nil" aria-label="0편">·</span></td>')
    return (f'<thead><tr><th scope="col" class="corner">주제</th>{head}<th scope="col" class="tot">합계</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody>'
            f'<tfoot><tr><th scope="row">논문 수</th>{"".join(foot)}<td class="tot">{len(articles)}</td></tr></tfoot>')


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
    grade_counts = Counter(grade_key_of(a.get("evidence", "기타")) for a in articles)

    years = Counter(a.get("year", "") for a in articles if a.get("year"))
    year_stats = ", ".join(f"{y}년 {n}편" for y, n in sorted(years.items(), reverse=True)[:6])

    # 등급 기준표(읽는 법)
    key_rows = []
    for k, desc in GRADE_KEY:
        key_rows.append(
            f'<li>{meter(k)}<span class="k-name">{grade_name(k)}</span>'
            f'<span class="k-desc">{esc(desc)}</span><span class="k-n">{grade_counts.get(k, 0)}</span></li>')
    key_html = "".join(key_rows)

    # 접힌 지도 요약 줄(휴대폰): 전체 등급 분포 막대
    dist_parts, dist_lbl = [], []
    for k, _ in GRADE_KEY:
        n = grade_counts.get(k, 0)
        if n:
            dist_parts.append(f'<i style="flex-grow:{n};--gc:var(--g{k})"></i>')
            dist_lbl.append(f"{grade_name(k)} {n}편")
    dist_html = (f'<span class="dist" role="img" aria-label="전체 등급 분포: {esc(", ".join(dist_lbl))}">'
                 f'{"".join(dist_parts)}</span>')

    # 필터: 근거 등급
    gr_btns = [f'<button type="button" class="opt" data-grade="all" aria-pressed="true">'
               f'<span class="o-name">전체 등급</span><span class="cnt">{total}</span></button>']
    for k, _ in GRADE_KEY:
        if grade_counts.get(k):
            gr_btns.append(
                f'<button type="button" class="opt" data-grade="{k}" aria-pressed="false">{meter(k)}'
                f'<span class="o-name">{grade_name(k)}</span><span class="cnt">{grade_counts[k]}</span></button>')
    grade_html = "".join(gr_btns)

    cat_btns = [f'<button type="button" class="opt" data-cat="all" aria-pressed="true">'
                f'<span class="o-name">전체 주제</span><span class="cnt">{total}</span></button>']
    for c in CATEGORY_META:
        if cat_counts.get(c):
            cat_btns.append(
                f'<button type="button" class="opt" data-cat="{esc(c)}" aria-pressed="false">'
                f'<span class="o-name">{esc(c)}</span><span class="cnt">{cat_counts[c]}</span></button>'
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
        .replace("__TITLE__", "사우나 사이언스 허브 — 근거 등급으로 읽는 사우나 연구")
        .replace("__DESC__", esc("사우나·온열요법 PubMed 논문을 매일 모아 한국어로 옮기고 연구 설계에 따라 근거 등급을 매긴 아카이브. 심혈관, 사망률, 인지, 대사, 회복, 정신건강 주제별로 찾아보기."))
        .replace("__TOTAL__", str(total))
        .replace("__CLINICAL__", str(clinical))
        .replace("__NCAT__", str(len(cat_counts)))
        .replace("__UPDATED__", esc(updated))
        .replace("__YEARSTATS__", esc(year_stats) or "없음")
        .replace("__MAP__", evidence_map(articles))
        .replace("__DIST__", dist_html)
        .replace("__KEY__", key_html)
        .replace("__GRADE_FILTERS__", grade_html)
        .replace("__FILTERS__", filter_html)
        .replace("__EVIDENCE_FILTERS__", ev_html)
        .replace("__REPO__", REPO_URL)
        .replace("__ICON_EXT__", ICON_EXT)
        .replace("__ICON_CHEV__", ICON_CHEV)
        .replace("__ICON_X__", ICON_X)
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
<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#111318" media="(prefers-color-scheme: dark)">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%23ffffff'/%3E%3Crect x='5' y='19' width='4' height='7' rx='1' fill='%231b64be'/%3E%3Crect x='11' y='15' width='4' height='11' rx='1' fill='%231b64be'/%3E%3Crect x='17' y='11' width='4' height='15' rx='1' fill='%231b64be'/%3E%3Crect x='23' y='7' width='4' height='19' rx='1' fill='%23c9ced6'/%3E%3C/svg%3E">
<script>
/* 첫 페인트 전에 테마·언어 적용(깜빡임 방지): 저장값 > 시스템 설정 */
(function(){var d=document.documentElement,t=null,l=null;
try{t=localStorage.getItem('ssh-theme');l=localStorage.getItem('ssh-lang');}catch(e){}
if(t!=='dark'&&t!=='light'){t=(window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches)?'dark':'light';}
d.setAttribute('data-theme',t);d.setAttribute('data-lang',l==='en'?'en':'ko');})();
</script>
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<style>
/* 색 규칙: 바탕·글자는 무채색, 파랑 한 가지의 진하기 = 근거 등급(진할수록 강한 근거). 주제에는 색을 쓰지 않는다. */
:root{
  --bg:#ffffff; --bg2:#f6f7f9; --surface:#ffffff; --raised:#f0f2f5; --hover:#f4f5f7;
  --line:rgba(17,24,39,.11); --line2:rgba(17,24,39,.07);
  --ink:#111827; --ink2:#4b5565; --ink3:#626b7d;
  --accent:#1757ac; --accent-strong:#0f4a96; --on-accent:#ffffff; --focus:#1b64be; --mark:#ffec99;
  --g1:#0f4a96; --g2:#1b64be; --g3:#2f80e4; --g4:#5fa3ee; --g5:#8fbff3; --gnone:#c6ccd5; --track:#e3e7ec;
  --sans:"Pretendard Variable",Pretendard,-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR","Segoe UI",sans-serif;
  --ease:cubic-bezier(.22,1,.36,1);
  --shadow-pop:0 12px 32px rgba(17,24,39,.14),0 2px 6px rgba(17,24,39,.06);
  --top:64px;
  color-scheme:light;
}
[data-theme="dark"]{
  --bg:#111318; --bg2:#15181e; --surface:#171a20; --raised:#20242c; --hover:#1b1f26;
  --line:rgba(238,240,245,.12); --line2:rgba(238,240,245,.07);
  --ink:#eef0f5; --ink2:#b3b9c6; --ink3:#9299a8;
  --accent:#8fbff3; --accent-strong:#b6d5f8; --on-accent:#0b1a33; --focus:#8fbff3; --mark:#5c4a0e;
  --g1:#cce3fd; --g2:#9dc8f7; --g3:#6aabf1; --g4:#3a8ae6; --g5:#2366b8; --gnone:#4b515c; --track:#2a2f38;
  --shadow-pop:0 12px 32px rgba(0,0,0,.5),0 2px 6px rgba(0,0,0,.4);
  color-scheme:dark;
}
*,*::before,*::after{box-sizing:border-box}
*{margin:0;padding:0}
[hidden]{display:none!important}
html{-webkit-text-size-adjust:100%;scroll-padding-top:calc(var(--top) + 16px);scrollbar-color:var(--line) var(--bg)}
body{font-family:var(--sans);background:var(--bg);color:var(--ink);font-size:16px;line-height:1.6;-webkit-font-smoothing:antialiased;word-break:keep-all;overflow-wrap:anywhere;font-feature-settings:"ss06"}
::selection{background:var(--g5);color:#0b1a33}
a{color:inherit;text-underline-offset:.22em;text-decoration-thickness:1px}
button,input,select{font:inherit;color:inherit}
button,summary,a{-webkit-tap-highlight-color:transparent;touch-action:manipulation}
:focus-visible{outline:2px solid var(--focus);outline-offset:2px;border-radius:4px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.wrap{max-width:1280px;margin:0 auto;padding:0 32px}
.ic{width:16px;height:16px;flex:none}
.skip{position:absolute;left:12px;top:-60px;background:var(--ink);color:var(--bg);padding:10px 16px;font-weight:600;z-index:60;border-radius:8px}
.skip:focus{top:12px}
.num{font-variant-numeric:tabular-nums}

/* ── 근거 막대: 다섯 칸, 채운 칸이 많을수록 강한 근거 ── */
.meter{display:inline-flex;gap:2px;flex:none;vertical-align:middle}
.meter i{display:block;width:8px;height:12px;border-radius:2px;background:var(--track)}
.meter.g1{--gc:var(--g1)} .meter.g2{--gc:var(--g2)} .meter.g3{--gc:var(--g3)} .meter.g4{--gc:var(--g4)} .meter.g5{--gc:var(--g5)} .meter.gnone{--gc:var(--gnone)}
.meter.f1 i:nth-child(-n+1),.meter.f2 i:nth-child(-n+2),.meter.f3 i:nth-child(-n+3),.meter.f4 i:nth-child(-n+4),.meter.f5 i:nth-child(-n+5){background:var(--gc)}
/* 키워드 추정: 채운 칸을 테두리만 — 출판 유형으로 확인된 등급과 구분 */
.meter.est.f1 i:nth-child(-n+1),.meter.est.f2 i:nth-child(-n+2),.meter.est.f3 i:nth-child(-n+3),.meter.est.f4 i:nth-child(-n+4),.meter.est.f5 i:nth-child(-n+5){background:transparent;box-shadow:inset 0 0 0 1.5px var(--gc)}

/* ── 상단 바: 이름 · 검색 · 보기 설정 ── */
.top{position:sticky;top:0;z-index:40;background:color-mix(in srgb,var(--bg) 92%,transparent);backdrop-filter:saturate(1.4) blur(10px);-webkit-backdrop-filter:saturate(1.4) blur(10px);border-bottom:1px solid var(--line)}
.top .wrap{display:grid;grid-template-columns:auto minmax(0,560px) 1fr;align-items:center;gap:24px;height:var(--top)}
.brand{display:flex;align-items:center;gap:10px;font-size:17px;font-weight:650;letter-spacing:-.01em;text-decoration:none;white-space:nowrap}
.brand svg{width:22px;height:22px;flex:none}
.searchrow{display:flex;gap:8px;min-width:0}
.searchbox{position:relative;flex:1;min-width:0}
.searchbox svg{position:absolute;left:12px;top:50%;width:18px;height:18px;transform:translateY(-50%);color:var(--ink3);pointer-events:none}
.search{width:100%;height:40px;padding:0 12px 0 40px;border:1px solid var(--line);border-radius:10px;background:var(--raised);font-size:15px;transition:border-color .15s var(--ease),background-color .15s var(--ease),box-shadow .15s var(--ease)}
.search::placeholder{color:var(--ink3);opacity:1}
.search:hover{border-color:color-mix(in srgb,var(--ink) 22%,transparent)}
.search:focus{outline:none;background:var(--surface);border-color:var(--focus);box-shadow:0 0 0 3px color-mix(in srgb,var(--focus) 22%,transparent)}
input[type=search]::-webkit-search-cancel-button{filter:grayscale(1);cursor:pointer}
.kbd{position:absolute;right:10px;top:50%;transform:translateY(-50%);font-size:12px;line-height:1;color:var(--ink3);border:1px solid var(--line);border-radius:4px;padding:3px 6px;background:var(--surface);pointer-events:none}
.search:focus ~ .kbd,.search:not(:placeholder-shown) ~ .kbd{display:none}
.tools{display:flex;justify-content:flex-end;gap:4px}
.tbtn{display:inline-flex;align-items:center;gap:8px;height:36px;padding:0 12px;border:0;border-radius:8px;background:transparent;color:var(--ink2);cursor:pointer;font-size:14px;font-weight:500;transition:background-color .15s var(--ease),color .15s var(--ease)}
.tbtn:hover{background:var(--raised);color:var(--ink)}
.tbtn svg{width:18px;height:18px}
.fbtn{display:none}

/* ── 개요: 설명 + 등급 기준 | 주제 × 근거 등급 지도 ── */
.overview{background:var(--bg2);border-bottom:1px solid var(--line2)}
.overview .wrap{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:48px;padding-top:40px;padding-bottom:40px;align-items:start}
.intro h1{font-size:28px;line-height:1.3;font-weight:650;letter-spacing:-.02em;text-wrap:balance}
.lede{margin-top:12px;color:var(--ink2);font-size:16px;line-height:1.65;max-width:34em}
.stamp{margin-top:12px;font-size:14px;color:var(--ink3)}
.stamp time{color:var(--ink2);font-variant-numeric:tabular-nums}
.keybox{margin-top:32px}
.keybox summary{list-style:none;cursor:default;display:flex;align-items:center;justify-content:space-between}
.keybox summary::-webkit-details-marker{display:none}
.keyh{font-size:14px;font-weight:600;color:var(--ink)}
.dist{display:none}
.key{list-style:none;margin-top:8px;border-top:1px solid var(--line)}
.key li{display:grid;grid-template-columns:48px 64px minmax(0,1fr) auto;align-items:center;gap:8px;min-height:36px;padding:6px 0;border-bottom:1px solid var(--line2);font-size:14px}
.k-name{font-weight:600}
.k-desc{color:var(--ink2);line-height:1.45}
.k-n{color:var(--ink3);font-variant-numeric:tabular-nums;text-align:right;min-width:2ch}
.keynote{display:flex;align-items:center;gap:8px;margin-top:12px;font-size:13px;color:var(--ink2);line-height:1.5}
.how{margin-top:20px}
.how summary{display:inline-flex;align-items:center;gap:6px;min-height:36px;cursor:pointer;font-size:14px;font-weight:600;color:var(--accent);list-style:none;border-radius:6px}
.how summary::-webkit-details-marker{display:none}
.how summary:hover{text-decoration:underline;text-underline-offset:.22em}
.how .chev{transition:transform .2s var(--ease)}
.how[open] .chev{transform:rotate(180deg)}
.how ul{margin-top:8px;padding-left:18px;color:var(--ink2);font-size:14px;line-height:1.65;max-width:62ch}
.how li{margin:6px 0}
.how li b{color:var(--ink);font-weight:600}
.how a{color:var(--accent)}

.mapcard{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:20px 20px 12px}
.mapcard summary{list-style:none;cursor:default}
.mapcard summary::-webkit-details-marker{display:none}
.maph{display:flex;align-items:baseline;justify-content:space-between;gap:8px 16px;flex-wrap:wrap}
.maph h2{font-size:17px;font-weight:650;letter-spacing:-.01em}
.mapsub{font-size:13px;color:var(--ink3)}
.maptoggle{display:none}
.maptoggle .chev{transition:transform .2s var(--ease)}
.gm{width:100%;border-collapse:collapse;margin-top:12px;font-size:14px;table-layout:fixed}
.gm th,.gm td{padding:0;text-align:center;font-weight:400;height:40px}
.gm thead th{font-size:13px;color:var(--ink2);height:32px;vertical-align:bottom;padding-bottom:6px;border-bottom:1px solid var(--line)}
.gm .corner{text-align:left;width:88px}
.gm tbody th,.gm tfoot th{text-align:left;color:var(--ink);font-size:14px;white-space:nowrap}
.gm tbody tr+tr th,.gm tbody tr+tr td{border-top:1px solid var(--line2)}
.gm tfoot th,.gm tfoot td{border-top:1px solid var(--line);font-weight:600}
.gm tfoot th{font-weight:600;color:var(--ink2);font-size:13px}
.gm .tot{width:48px;text-align:right;color:var(--ink3);font-variant-numeric:tabular-nums;font-size:13px}
.gm thead .tot{color:var(--ink2)}
.h-short{display:none}
.cellbtn{display:flex;align-items:center;justify-content:center;gap:6px;width:100%;height:40px;border:0;border-radius:8px;background:none;cursor:pointer;transition:background-color .15s var(--ease)}
.cellbtn:hover{background:var(--hover)}
.cellbtn[aria-pressed="true"]{background:var(--raised);box-shadow:inset 0 0 0 1.5px var(--ink)}
.cellbtn .n{font-variant-numeric:tabular-nums;font-size:13px;color:var(--ink2);min-width:2ch;text-align:left}
.colbtn .n{color:var(--ink);font-weight:600;text-align:center}
.dot{display:block;flex:none;width:calc(6px + 20px * var(--d));height:calc(6px + 20px * var(--d));border-radius:50%;background:var(--gc)}
.dot.g1{--gc:var(--g1)} .dot.g2{--gc:var(--g2)} .dot.g3{--gc:var(--g3)} .dot.g4{--gc:var(--g4)} .dot.g5{--gc:var(--g5)} .dot.gnone{--gc:var(--gnone)}
.nil{color:var(--ink3);opacity:.6}
.mapfoot{display:flex;flex-wrap:wrap;gap:4px 16px;margin-top:8px;font-size:13px;color:var(--ink3);line-height:1.5}
.mapfoot .lg{display:inline-flex;align-items:center;gap:6px}
.lgdots{display:inline-flex;align-items:center;gap:3px}
.lgdots i{display:block;border-radius:50%;background:var(--ink3)}

/* ── 본문: 왼쪽 필터 | 오른쪽 결과 목록 ── */
.layout{display:grid;grid-template-columns:240px minmax(0,1fr);gap:48px;padding-top:24px;padding-bottom:80px}
.side{position:sticky;top:var(--top);align-self:start;max-height:calc(100vh - var(--top));overflow:auto;padding:8px 8px 24px 0;scrollbar-width:thin}
.sheet-head,.sheet-foot,.scrim{display:none}
.grp+.grp{margin-top:24px}
.grp h2{font-size:13px;font-weight:600;color:var(--ink2);margin:0 0 4px 8px}
.opts{display:flex;flex-direction:column;gap:2px}
.opt{display:flex;align-items:center;gap:10px;width:100%;min-height:36px;padding:6px 8px;border:0;border-radius:8px;background:none;cursor:pointer;text-align:left;font-size:15px;color:var(--ink);transition:background-color .15s var(--ease)}
.opt:hover{background:var(--hover)}
.opt .o-name{flex:1}
.opt .cnt{font-variant-numeric:tabular-nums;color:var(--ink3);font-size:13px}
.opt .meter i{width:6px;height:10px}
.opt[aria-pressed="true"]{background:var(--raised);font-weight:600}
.opt[aria-pressed="true"] .cnt{color:var(--ink)}

.results{min-width:0}
.bar{display:flex;align-items:center;gap:12px 16px;flex-wrap:wrap;min-height:48px;padding-bottom:12px;border-bottom:1px solid var(--line)}
.bar h2{font-size:20px;font-weight:650;letter-spacing:-.01em}
.count{font-size:15px;color:var(--ink2)}
.count b{font-weight:600;color:var(--ink);font-variant-numeric:tabular-nums}
.sortwrap{margin-left:auto;display:flex;align-items:center;gap:8px;font-size:14px;color:var(--ink2)}
.sortsel{height:36px;padding:0 32px 0 12px;border:1px solid var(--line);border-radius:8px;background:var(--surface) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='m4 6 4 4 4-4' fill='none' stroke='%23808899' stroke-width='1.5' stroke-linecap='round'/%3E%3C/svg%3E") no-repeat right 10px center/14px;appearance:none;-webkit-appearance:none;cursor:pointer;font-size:14px;color:var(--ink)}
.sortsel:hover{border-color:color-mix(in srgb,var(--ink) 25%,transparent)}
.chips{display:flex;flex-wrap:wrap;gap:8px;padding-top:12px}
.chip{display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 8px 0 12px;border:1px solid var(--line);border-radius:8px;background:var(--surface);cursor:pointer;font-size:14px;color:var(--ink)}
.chip:hover{background:var(--hover)}
.chip .ic{color:var(--ink3)}
.reset{border:0;background:none;color:var(--accent);font-weight:600;cursor:pointer;min-height:32px;font-size:14px;padding:0 4px;border-radius:6px}
.reset:hover{text-decoration:underline;text-underline-offset:.22em}

/* ── 논문 한 편 ── */
.entry{display:grid;grid-template-columns:128px minmax(0,1fr);gap:24px;padding:24px 0;border-bottom:1px solid var(--line2)}
.ev{padding-top:2px}
.ev-grade{margin-top:8px;font-size:15px;font-weight:650;line-height:1.3;color:var(--ink)}
.g-est{margin-left:6px;font-size:12px;font-weight:500;color:var(--ink2);border:1px solid var(--line);border-radius:4px;padding:1px 4px;vertical-align:1px}
.ev-design{margin-top:2px;font-size:13px;color:var(--ink2);line-height:1.4}
.src{font-size:13px;color:var(--ink3);line-height:1.5;text-wrap:pretty}
.src>span{margin-right:8px}
.src>span:last-child{margin-right:0}
.src .yr{font-weight:600;color:var(--ink2);font-variant-numeric:tabular-nums}
.src .jr{color:var(--ink2)}
.src .cite{font-variant-numeric:tabular-nums}
.entry h3{margin-top:4px;font-size:18px;font-weight:600;line-height:1.45;letter-spacing:-.01em;text-wrap:pretty;max-width:46em}
.entry h3 a{text-decoration:none}
.entry h3 a:hover .t-main{text-decoration:underline;text-decoration-thickness:1.5px}
.t-en.t-sub{display:block;margin-top:4px;font-size:14px;font-weight:400;line-height:1.5;color:var(--ink3);letter-spacing:0}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px;list-style:none}
.tags li{font-size:13px;line-height:1;color:var(--ink2);background:var(--raised);padding:5px 8px;border-radius:6px}
.abs{margin-top:12px;max-width:44em;text-wrap:pretty;font-size:15px;line-height:1.7;color:var(--ink)}
.abs p{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
.abs.open p{display:block;-webkit-line-clamp:unset}
.abs .t-en{display:none}
[data-lang="en"] .t-ko{display:none}
[data-lang="en"] .abs .t-en,.abs .t-en:only-child{display:inline}
[data-lang="en"] .t-en.t-sub{font-size:inherit;font-weight:inherit;color:inherit;margin-top:0;line-height:inherit}
.abs-none{margin-top:12px;font-size:14px;color:var(--ink3)}
.foot{display:flex;align-items:center;flex-wrap:wrap;gap:4px 16px;margin-top:8px}
.abs-btn{display:inline-flex;align-items:center;gap:4px;min-height:36px;padding:0 8px;margin-left:-8px;border:0;border-radius:8px;background:none;color:var(--accent);font-weight:600;font-size:14px;cursor:pointer;transition:background-color .15s var(--ease)}
.abs-btn:hover{background:var(--hover)}
.abs-btn .chev{transition:transform .2s var(--ease)}
.abs-btn[aria-expanded="true"] .chev{transform:rotate(180deg)}
.au{font-size:13px;color:var(--ink3);flex:1;min-width:12em;text-wrap:pretty}
.links{display:flex;gap:4px 16px;margin-left:auto}
.lk{display:inline-flex;align-items:center;gap:4px;min-height:36px;font-size:14px;font-weight:500;color:var(--accent);text-decoration:none;font-variant-numeric:tabular-nums;border-radius:6px}
.lk:hover{text-decoration:underline;text-underline-offset:.22em}
.lk .ic{width:14px;height:14px}
mark{background:var(--mark);color:inherit;border-radius:2px;padding:0 1px}

.nores{padding:64px 0;text-align:center;color:var(--ink2)}
.nores .nr-h{font-size:18px;color:var(--ink);font-weight:600;margin-bottom:4px}
.nores .reset{margin-top:16px;min-height:44px;padding:0 16px;border:1px solid var(--line);border-radius:8px;text-decoration:none}
.yearline{margin-top:32px;font-size:13px;color:var(--ink3)}

.totop{position:fixed;right:24px;bottom:24px;width:44px;height:44px;display:flex;align-items:center;justify-content:center;border:1px solid var(--line);border-radius:12px;background:var(--surface);color:var(--ink);cursor:pointer;box-shadow:var(--shadow-pop);z-index:30;opacity:0;visibility:hidden;transform:translateY(8px);transition:opacity .2s var(--ease),transform .2s var(--ease),visibility 0s .2s}
.totop.show{opacity:1;visibility:visible;transform:none;transition:opacity .2s var(--ease),transform .2s var(--ease)}
.totop svg{width:18px;height:18px}

footer{border-top:1px solid var(--line);background:var(--bg2);color:var(--ink2);font-size:14px;line-height:1.7}
footer .wrap{padding-top:32px;padding-bottom:40px;display:flex;flex-wrap:wrap;gap:12px 32px;justify-content:space-between}
footer a{color:var(--ink)}
footer p{max-width:62ch}

@media (max-width:1080px){
  .overview .wrap{grid-template-columns:1fr;gap:32px}
  .intro{max-width:640px}
}
@media (max-width:900px){
  :root{--top:56px}
  .wrap{padding:0 20px}
  /* 상단: 이름·설정 줄은 스크롤로 사라지고 검색 줄만 붙어 있다 */
  .top{top:-52px}
  .top .wrap{grid-template-columns:1fr auto;grid-template-areas:"brand tools" "search search";height:auto;gap:0 8px;padding-top:4px;padding-bottom:8px}
  .brand{grid-area:brand;height:48px;font-size:16px}
  .tools{grid-area:tools}
  .searchrow{grid-area:search}
  .search{height:44px;font-size:16px}
  .kbd{display:none}
  .tbtn{width:44px;height:44px;padding:0;justify-content:center}
  .tbtn span{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
  .fbtn{display:inline-flex;align-items:center;gap:6px;height:44px;padding:0 14px;border:1px solid var(--line);border-radius:10px;background:var(--surface);cursor:pointer;font-weight:600;font-size:15px;white-space:nowrap}
  .fbtn .badge{min-width:20px;height:20px;border-radius:10px;background:var(--ink);color:var(--bg);font-size:12px;display:inline-flex;align-items:center;justify-content:center;padding:0 6px;font-variant-numeric:tabular-nums}
  .overview .wrap{padding-top:24px;padding-bottom:24px;gap:20px}
  .intro h1{font-size:22px}
  .lede{font-size:15px;margin-top:8px}
  .layout{display:block;padding-top:16px}
  /* 필터: 아래에서 올라오는 시트 */
  .side{position:fixed;left:0;right:0;bottom:0;top:auto;z-index:70;max-height:min(84vh,720px);overflow:auto;overscroll-behavior:contain;padding:0 20px;background:var(--surface);border-radius:16px 16px 0 0;box-shadow:var(--shadow-pop);transform:translateY(100%);visibility:hidden;transition:transform .3s var(--ease),visibility 0s .3s}
  .side.open{transform:none;visibility:visible;transition:transform .3s var(--ease)}
  .sheet-head{display:flex;align-items:center;justify-content:space-between;position:sticky;top:0;background:var(--surface);padding:12px 0 8px;z-index:1}
  .sheet-head h2{font-size:17px;font-weight:650}
  .sheet-close{width:44px;height:44px;display:inline-flex;align-items:center;justify-content:center;border:0;border-radius:10px;background:none;color:var(--ink2);cursor:pointer;margin-right:-10px}
  .sheet-close .ic{width:20px;height:20px}
  .sheet-foot{display:flex;gap:8px;position:sticky;bottom:0;background:var(--surface);padding:12px 0 calc(12px + env(safe-area-inset-bottom));border-top:1px solid var(--line);margin-top:20px}
  .sheet-foot button{height:48px;border-radius:10px;font-weight:600;font-size:15px;cursor:pointer}
  .sheet-reset{padding:0 16px;border:1px solid var(--line);background:var(--surface)}
  .sheet-done{flex:1;border:0;background:var(--ink);color:var(--bg)}
  .scrim{display:block;position:fixed;inset:0;z-index:65;background:rgba(10,12,16,.42);opacity:0;visibility:hidden;transition:opacity .25s var(--ease),visibility 0s .25s}
  .scrim.show{opacity:1;visibility:visible;transition:opacity .25s var(--ease)}
  .grp h2{margin-left:0;font-size:14px;color:var(--ink)}
  .opts{flex-direction:row;flex-wrap:wrap;gap:8px;margin-top:8px}
  .opt{width:auto;min-height:44px;padding:8px 12px;border:1px solid var(--line);border-radius:10px}
  .opt[aria-pressed="true"]{box-shadow:inset 0 0 0 1.5px var(--ink);border-color:transparent}
  .entry{grid-template-columns:minmax(0,1fr);gap:0;padding:20px 0}
  .ev{display:flex;align-items:center;flex-wrap:wrap;gap:4px 8px;padding:0 0 8px}
  .ev-grade{margin:0;font-size:14px}
  .ev-design{margin:0;font-size:13px}
  .ev-design::before{content:"";display:inline-block;width:1px;height:12px;background:var(--line);margin-right:8px;vertical-align:-1px}
  .entry h3{font-size:17px}
  .abs-btn,.lk{min-height:44px}
  .au{flex-basis:100%;order:3;min-width:0}
  .links{margin-left:0}
  .bar h2{font-size:18px}
  .sortsel{height:40px}
  .chip{height:36px}
}
@media (max-width:640px){
  /* 지도: 휴대폰에서는 접어 두고, 요약 줄에 등급 분포만 */
  .mapcard{padding:16px 12px 8px;border-radius:14px}
  .mapcard summary{cursor:pointer;display:block}
  .maph{flex-wrap:nowrap;align-items:center}
  .maptoggle{display:inline-flex;align-items:center;justify-content:center;width:24px;color:var(--ink2);min-height:44px}
  .maptoggle .ic{width:18px;height:18px}
  .mapcard[open] .maptoggle .chev{transform:rotate(180deg)}
  .mapsub{display:none}
  .dist{display:flex;gap:2px;height:8px;margin:4px 0 8px;border-radius:4px;overflow:hidden}
  .dist i{display:block;min-width:2px;background:var(--gc)}
  .mapcard[open] .dist{display:none}
  .keybox{margin-top:16px;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
  .keybox summary{cursor:pointer;min-height:48px}
  .keybox[open] .maptoggle .chev{transform:rotate(180deg)}
  .keybox .key{border-top:0;margin-top:0}
  .keybox .keynote{margin-bottom:12px}
  .how{margin-top:0;border-bottom:1px solid var(--line)}
  .how summary{display:flex;justify-content:space-between;min-height:48px;color:var(--ink)}
  .how summary .chev{width:18px;height:18px;color:var(--ink2);margin-right:3px}
  .how summary:hover{text-decoration:none}
  .how ul{margin-bottom:12px}
  .overview .mapcard{margin-top:4px}
  .sortsel{height:44px}
  .gm{font-size:13px}
  .gm .corner{width:76px}
  .gm tbody th,.gm tfoot th{font-size:13px;white-space:normal;line-height:1.3;padding-right:4px}
  .gm th,.gm td,.cellbtn{height:44px}
  .h-full,.cellbtn:not(.colbtn) .n{display:none}
  .h-short{display:inline}
  .gm .tot{display:none}
  .dot{width:calc(6px + 18px * var(--d));height:calc(6px + 18px * var(--d))}
  .key li{grid-template-columns:44px 56px minmax(0,1fr) auto;font-size:13px}
  .stamp{font-size:13px}
  footer .wrap{flex-direction:column}
}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{transition-duration:0s!important;animation-duration:0s!important}
}
@media (forced-colors:active){
  .meter i,.dot{forced-color-adjust:none}
}
</style>
</head>
<body>
<a class="skip" href="#list">목록으로 건너뛰기</a>
<header class="top">
  <div class="wrap">
    <a class="brand" href="./" aria-label="사우나 사이언스 허브 처음으로"><svg viewBox="0 0 22 22" aria-hidden="true"><rect x="1" y="13" width="4" height="7" rx="1" fill="var(--g2)"/><rect x="6.5" y="9.5" width="4" height="10.5" rx="1" fill="var(--g2)"/><rect x="12" y="6" width="4" height="14" rx="1" fill="var(--g2)"/><rect x="17.5" y="2" width="3.5" height="18" rx="1" fill="var(--track)"/></svg>사우나 사이언스 허브</a>
    <div class="searchrow">
      <div class="searchbox">
        <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="m13 13 4 4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
        <input id="search" class="search" type="search" placeholder="제목, 초록, 저널, 저자 검색" aria-label="논문 검색 (제목·초록·저널·저자)" autocomplete="off" enterkeyhint="search">
        <span class="kbd" aria-hidden="true">/</span>
      </div>
      <button type="button" class="fbtn" id="fbtn" aria-expanded="false" aria-controls="side">필터<span class="badge" id="fbadge" hidden></span></button>
    </div>
    <div class="tools">
      <button type="button" class="tbtn" id="lang" aria-pressed="false"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 3.5h7M5.5 2v1.5M3.5 3.5c.6 2.6 2.4 4.6 5 5.5M7.5 3.5c-.6 2.7-2.6 5-5.5 6M9 14l2.5-6 2.5 6M9.8 12h3.4" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg><span>원문 보기</span></button>
      <button type="button" class="tbtn" id="dark" aria-pressed="false"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="5.6" fill="none" stroke="currentColor" stroke-width="1.3"/><path d="M8 2.4a5.6 5.6 0 0 1 0 11.2Z" fill="currentColor"/></svg><span>다크 모드</span></button>
    </div>
  </div>
</header>

<section class="overview" aria-labelledby="h-intro">
  <div class="wrap">
    <div class="intro">
      <h1 id="h-intro">사우나·온열요법 연구 __TOTAL__편을 근거 등급으로</h1>
      <p class="lede">PubMed에 실린 사우나 연구를 매일 모아 제목과 초록을 한국어로 옮기고, 연구 설계에 따라 1~5등급을 매겼습니다. 막대가 많이 찰수록 믿을 만한 설계입니다.</p>
      <p class="stamp"><time datetime="__UPDATED__">__UPDATED__</time> 갱신 · 매일 자동 수집</p>
      <details class="keybox fold-m" id="keybox" open>
        <summary><h2 class="keyh" id="h-key">등급 기준</h2><span class="maptoggle" aria-hidden="true">__ICON_CHEV__</span></summary>
        <ul class="key" aria-labelledby="h-key">__KEY__</ul>
        <p class="keynote"><span class="meter g2 f4 est" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span>테두리만 있는 막대는 키워드로 설계를 추정해 한 단계 낮춘 등급입니다.</p>
      </details>
      <details class="how">
        <summary>이 아카이브를 만든 방법__ICON_CHEV__</summary>
        <ul>
          <li><b>출처</b>: <a href="https://pubmed.ncbi.nlm.nih.gov/" target="_blank" rel="noopener">PubMed</a>(NCBI)의 peer-reviewed 논문 메타데이터를 키 없는 무료 E-utilities로 매일 수집합니다.</li>
          <li><b>근거 등급</b>: PubMed 출판 유형(RCT·임상시험·메타분석·코호트 등)을 그대로 1~5등급에 대응시킵니다. 1등급이 가장 높은 근거입니다.</li>
          <li><b>추정 등급</b>: 출판 유형이 아직 'Journal Article'뿐인 최신 논문은 제목·초록의 설계 키워드(randomized, cohort, cross-sectional 등)로 유형을 추정하고 한 단계 낮춰 표시합니다. 휴리스틱이라 틀릴 수 있으니 원문을 확인하세요. 단서가 없으면 '원저(유형 미표기)·등급 미상'입니다.</li>
          <li><b>번역</b>: 제목·초록은 기계번역입니다(원문 보기로 전환). 정확한 내용은 원문 링크에서 확인하세요.</li>
          <li><b>주제 분류</b>: 초록 키워드로 자동 분류합니다. 한 논문이 여러 주제에 들 수 있습니다.</li>
          <li><b>면책</b>: 교육·정보 목적이며 의학적 조언을 대체하지 않습니다. 사우나 이용은 건강 상태에 따라 전문의와 상담하세요.</li>
        </ul>
      </details>
    </div>
    <details class="mapcard fold-m" id="mapcard" open>
      <summary>
        <span class="maph"><h2>주제별 근거 지도</h2><span class="mapsub">칸을 누르면 그 논문만 봅니다</span><span class="maptoggle" aria-hidden="true">__ICON_CHEV__</span></span>
        __DIST__
      </summary>
      <table class="gm" id="gm">
        <caption class="sr">주제와 근거 등급별 논문 수. 한 논문이 여러 주제에 들면 각 주제에 셉니다.</caption>
        __MAP__
      </table>
      <p class="mapfoot"><span class="lg"><span class="lgdots" aria-hidden="true"><i style="width:7px;height:7px"></i><i style="width:12px;height:12px"></i><i style="width:18px;height:18px"></i></span>원 크기는 논문 수</span><span class="lg"><span class="meter g1 f5" aria-hidden="true" style="--gc:var(--g1)"><i></i><i></i><i></i><i></i><i></i></span>색이 진할수록 강한 근거</span><span>한 논문이 여러 주제에 들면 각각 셉니다</span></p>
    </details>
    <script>/* 휴대폰에서는 지도를 접어 두고 목록을 먼저 보여 준다. 넓은 화면에서는 늘 펼친 채로 둔다 */
    (function(){var mq=window.matchMedia&&matchMedia('(max-width:640px)');
    document.querySelectorAll('.fold-m').forEach(function(m){var s=m.querySelector('summary');
      if(mq&&mq.matches){m.removeAttribute('open');}
      else{s.setAttribute('tabindex','-1');}
      s.addEventListener('click',function(e){if(!(mq&&mq.matches))e.preventDefault();});});})();</script>
  </div>
</section>

<div class="wrap layout">
  <aside class="side" id="side" aria-label="필터">
    <div class="sheet-head"><h2>필터</h2><button type="button" class="sheet-close" id="sheetClose" aria-label="필터 닫기">__ICON_X__</button></div>
    <div class="grp">
      <h2 id="h-grade">근거 등급</h2>
      <div class="opts" id="gradeFilters" role="group" aria-labelledby="h-grade">__GRADE_FILTERS__</div>
    </div>
    <div class="grp">
      <h2 id="h-cat">주제</h2>
      <div class="opts" id="catFilters" role="group" aria-labelledby="h-cat">__FILTERS__</div>
    </div>
    <div class="grp">
      <h2 id="h-ev">연구 설계</h2>
      <div class="opts" id="evFilters" role="group" aria-labelledby="h-ev">__EVIDENCE_FILTERS__</div>
    </div>
    <div class="sheet-foot"><button type="button" class="sheet-reset" id="sheetReset">초기화</button><button type="button" class="sheet-done" id="sheetDone"><b id="sheetN">__TOTAL__</b>편 보기</button></div>
  </aside>
  <div class="scrim" id="scrim"></div>

  <main class="results" id="list" tabindex="-1">
    <div class="bar">
      <h2>논문</h2>
      <p class="count" aria-live="polite"><b id="shown">__TOTAL__</b>편<span id="ofTotal" hidden> / 전체 __TOTAL__편</span></p>
      <div class="sortwrap"><label for="sort">정렬</label>
        <select class="sortsel" id="sort">
          <option value="latest">최신순</option>
          <option value="evidence">근거 등급순</option>
          <option value="clinical">임상시험 우선</option>
        </select>
      </div>
    </div>
    <div class="chips" id="chips" hidden><span id="chipList" style="display:contents"></span><button type="button" class="reset" id="reset">모두 지우기</button></div>
    <div class="grid" id="grid">
__CARDS__
    </div>
    <div class="nores" id="nores"__EMPTY_HIDDEN__>
      <p class="nr-h">조건에 맞는 논문이 없습니다</p>
      <p>검색어를 줄이거나 등급·주제·설계 필터를 풀어 보세요.</p>
      <button type="button" class="reset" id="reset2">필터 초기화</button>
    </div>
    <p class="yearline">연도별 분포: __YEARSTATS__</p>
  </main>
</div>

<button type="button" class="totop" id="totop" aria-label="맨 위로"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 16V4M5 9l5-5 5 5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></button>

<footer>
  <div class="wrap">
    <p>사우나 사이언스 허브는 <a href="https://pubmed.ncbi.nlm.nih.gov/" target="_blank" rel="noopener">PubMed</a> 논문을 키 없이 무료로 자동 수집합니다. 모든 항목은 원논문으로 연결됩니다. 교육·정보 목적이며 의학적 조언을 대체하지 않습니다.</p>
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
  var ofTotal = document.getElementById('ofTotal');
  var sortSel = document.getElementById('sort');
  var resetBtn = document.getElementById('reset');
  var chips = document.getElementById('chips'), chipList = document.getElementById('chipList');
  var fbadge = document.getElementById('fbadge');
  var sheetN = document.getElementById('sheetN');
  var activeCat = 'all', activeGroup = 'all', activeGrade = 'all';
  var GRADE_NAME = {'1':'1등급','2':'2등급','3':'3등급','4':'4등급','5':'5등급','none':'등급 미상'};
  function norm(s){ return (s||'').toLowerCase(); }
  function toInt(v){ var n=parseInt(v,10); return isNaN(n)?0:n; }

  // 검색 색인: 화면 텍스트(한/영 제목·초록·저널) + 숨은 전체 저자명 — 한 번만 만든다
  cards.forEach(function(c){
    var cats; try { cats = JSON.parse(c.getAttribute('data-cats')||'[]'); } catch(e){ cats = []; }
    c._cats = cats;
    c._text = norm(c.querySelector('.body').textContent + ' ' + c.querySelector('.ev-design').textContent + ' ' + (c.getAttribute('data-authors')||''));
  });

  function apply() {
    var q = norm(search.value).trim();
    var list = cards.filter(function(c){
      var catOk = activeCat==='all' || c._cats.indexOf(activeCat)!==-1;
      var grpOk = activeGroup==='all' || c.getAttribute('data-group')===activeGroup;
      var grdOk = activeGrade==='all' || c.getAttribute('data-grade')===activeGrade;
      return catOk && grpOk && grdOk && (!q || c._text.indexOf(q)!==-1);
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
    sheetN.textContent = list.length;
    ofTotal.hidden = list.length===cards.length;
    nores.hidden = list.length!==0;
    var nf = (activeCat!=='all'?1:0) + (activeGroup!=='all'?1:0) + (activeGrade!=='all'?1:0);
    fbadge.hidden = !nf; fbadge.textContent = nf || '';
    renderChips(q);
    syncMap();
    syncURL(q);
    fitAbstracts();
  }

  // 적용 중인 조건을 지울 수 있는 칩으로
  var X = '__ICON_X__';
  function chip(label, fn){
    var b = document.createElement('button');
    b.type = 'button'; b.className = 'chip';
    b.setAttribute('aria-label', label + ' 조건 지우기');
    b.innerHTML = '<span></span>' + X;
    b.firstChild.textContent = label;
    b.addEventListener('click', function(){ fn(); apply(); search.focus({preventScroll:true}); });
    chipList.appendChild(b);
  }
  function renderChips(q){
    chipList.textContent = '';
    if(q) chip('“' + search.value.trim() + '”', function(){ search.value=''; });
    if(activeGrade!=='all') chip(GRADE_NAME[activeGrade], function(){ setGrade('all'); });
    if(activeCat!=='all') chip(activeCat, function(){ setCat('all'); });
    if(activeGroup!=='all') chip(activeGroup, function(){ setGroup('all'); });
    chips.hidden = !chipList.childNodes.length;
  }

  // 현재 필터/검색을 URL 쿼리에 반영 (공유용)
  function syncURL(q){
    try {
      var p = new URLSearchParams();
      if(q) p.set('q', q);
      if(activeCat!=='all') p.set('cat', activeCat);
      if(activeGroup!=='all') p.set('grp', activeGroup);
      if(activeGrade!=='all') p.set('grade', activeGrade);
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
  // 검색을 시작하면 결과 목록이 화면에 보이도록 내려 준다(개요가 화면을 차지하고 있을 때만)
  var wasEmpty = !search.value;
  function revealList(){
    var list = document.getElementById('list');
    if(list.getBoundingClientRect().top > window.innerHeight * 0.5){
      var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
      list.scrollIntoView({behavior: reduce ? 'auto' : 'smooth', block:'start'});
    }
  }
  search.addEventListener('input', function(){
    clearTimeout(timer);
    timer = setTimeout(function(){ apply(); if(wasEmpty && search.value.trim()) revealList(); wasEmpty = !search.value.trim(); }, 120);
  });
  sortSel.addEventListener('change', apply);
  // "/" 키로 검색창으로
  document.addEventListener('keydown', function(e){
    if(e.key==='/' && !e.metaKey && !e.ctrlKey && !e.altKey){
      var t = e.target, tag = (t && t.tagName) || '';
      if(tag==='INPUT' || tag==='SELECT' || tag==='TEXTAREA' || (t && t.isContentEditable)) return;
      e.preventDefault(); search.focus();
    }
  });

  function press(sel, val, attr){
    document.querySelectorAll(sel).forEach(function(x){ x.setAttribute('aria-pressed', x.getAttribute(attr)===val ? 'true' : 'false'); });
  }
  function setCat(v){ activeCat=v; press('#catFilters .opt', v, 'data-cat'); }
  function setGroup(v){ activeGroup=v; press('#evFilters .opt', v, 'data-group'); }
  function setGrade(v){ activeGrade=v; press('#gradeFilters .opt', v, 'data-grade'); }
  function bind(sel, attr, setter){
    document.querySelectorAll(sel).forEach(function(b){
      b.addEventListener('click', function(){ setter(b.getAttribute(attr)); apply(); });
    });
  }
  bind('#catFilters .opt', 'data-cat', setCat);
  bind('#evFilters .opt', 'data-group', setGroup);
  bind('#gradeFilters .opt', 'data-grade', setGrade);

  // 근거 지도 칸: 주제 + 등급을 한 번에 건다(같은 칸을 다시 누르면 해제)
  var cells = Array.prototype.slice.call(document.querySelectorAll('#gm .cellbtn'));
  cells.forEach(function(b){
    b.addEventListener('click', function(){
      var c = b.getAttribute('data-cat'), g = b.getAttribute('data-grade');
      if(b.getAttribute('aria-pressed')==='true'){ setCat('all'); setGrade('all'); }
      else { setCat(c); setGrade(g); }
      apply();
      var list = document.getElementById('list');
      var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
      list.scrollIntoView({behavior: reduce ? 'auto' : 'smooth', block:'start'});
    });
  });
  function syncMap(){
    cells.forEach(function(b){
      var on = b.getAttribute('data-cat')===activeCat && b.getAttribute('data-grade')===activeGrade && activeGroup==='all';
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  function resetAll(){
    setCat('all'); setGroup('all'); setGrade('all'); search.value='';
    apply();
  }
  resetBtn.addEventListener('click', function(){ resetAll(); search.focus({preventScroll:true}); });
  document.getElementById('reset2').addEventListener('click', function(){ resetAll(); search.focus(); });
  document.getElementById('sheetReset').addEventListener('click', resetAll);

  // 모바일: 아래에서 올라오는 필터 시트
  var side = document.getElementById('side'), fbtn = document.getElementById('fbtn'), scrim = document.getElementById('scrim');
  function sheet(open, back){
    side.classList.toggle('open', open);
    scrim.classList.toggle('show', open);
    fbtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    if(open){ side.setAttribute('role','dialog'); side.setAttribute('aria-modal','true'); setTimeout(function(){ var f = side.querySelector('[aria-pressed="true"]'); if(f) f.focus({preventScroll:true}); }, 50); }
    else { side.removeAttribute('role'); side.removeAttribute('aria-modal'); if(back) fbtn.focus(); }
  }
  fbtn.addEventListener('click', function(){ sheet(!side.classList.contains('open'), false); });
  document.getElementById('sheetClose').addEventListener('click', function(){ sheet(false, true); });
  document.getElementById('sheetDone').addEventListener('click', function(){
    sheet(false, true);
    var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    document.getElementById('list').scrollIntoView({behavior: reduce ? 'auto' : 'smooth', block:'start'});
  });
  scrim.addEventListener('click', function(){ sheet(false, true); });
  document.addEventListener('keydown', function(e){
    if(!side.classList.contains('open')) return;
    if(e.key==='Escape'){ sheet(false, true); return; }
    if(e.key==='Tab'){ // 시트가 열려 있는 동안 포커스를 시트 안에 가둔다
      var f = Array.prototype.filter.call(side.querySelectorAll('button'), function(x){ return x.offsetParent!==null; });
      if(!f.length) return;
      var first = f[0], last = f[f.length-1];
      if(e.shiftKey && document.activeElement===first){ e.preventDefault(); last.focus(); }
      else if(!e.shiftKey && document.activeElement===last){ e.preventDefault(); first.focus(); }
      else if(!side.contains(document.activeElement)){ e.preventDefault(); first.focus(); }
    }
  });

  // 공유 링크 복원: URL 쿼리에서 필터/검색/정렬 적용
  try {
    var u = new URLSearchParams(location.search);
    if(u.get('q')){ search.value = u.get('q'); }
    if(u.get('cat') && document.querySelector('#catFilters .opt[data-cat="'+CSS.escape(u.get('cat'))+'"]')) setCat(u.get('cat'));
    if(u.get('grp') && document.querySelector('#evFilters .opt[data-group="'+CSS.escape(u.get('grp'))+'"]')) setGroup(u.get('grp'));
    if(u.get('grade') && document.querySelector('#gradeFilters .opt[data-grade="'+CSS.escape(u.get('grade'))+'"]')) setGrade(u.get('grade'));
    if(u.get('sort') && sortSel.querySelector('option[value="'+CSS.escape(u.get('sort'))+'"]')){ sortSel.value=u.get('sort'); }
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
  langBtn.addEventListener('click', function(){ setLang(root.getAttribute('data-lang')==='ko' ? 'en' : 'ko', true); fitAbstracts(); });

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
    requestAnimationFrame(function(){ top.classList.toggle('show', window.scrollY>800); ticking = false; });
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

  apply();
})();
</script>
</body>
</html>"""


if __name__ == "__main__":
    build()
