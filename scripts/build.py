#!/usr/bin/env python3
"""
Sauna Science Hub — 빌드 타임 정적 사이트 생성기 (v6).

data/research.json(매일 수집) + data/answers.json(사람이 고치는 답)을 읽어 index.html 을 만든다.
- 첫 화면 '질문별 답': 질문마다 한두 문장 답 + 근거 그림(막대 하나 = 논문 한 편). 조각은 answers.py 가 만든다
- '논문' 화면: 검색·근거 등급·주제·연구 설계 필터, 정렬, 주제 × 등급 지도, 초록 펼치기, 한국어/원문 전환
- 주소: 기본 = 질문별 답, #q-<id> = 그 답 펼침, ?view=papers 또는 q·cat·grp·grade·sort·new = 논문, #p-<PMID> = 그 논문 펼침
- localStorage 키 ssh-lang·ssh-theme·ssh-view
- 브라우저 측 데이터 파싱 없이 완성된 정적 HTML 출력. 외부 의존성 없음(웹폰트만 Pretendard CDN).
- 색은 근거 등급에만 쓴다(한 가지 파랑의 진하기). 결과의 방향은 색이 아니라 자리로 보여 준다.
- 데이터는 건드리지 않는다. 초록 앞의 저널 인용 머리말 제거·구조화 초록 단락 나누기·제목 끝 마침표 제거·
  추정 등급 다시 매기기(collect.refine_label)는 모두 여기서 화면에 낼 때만 한다.
"""
import json
import math
import re
import sys
from collections import Counter, OrderedDict
from datetime import date

import answers
from collect import refine_label
from grades import GRADE_KEY, GRADE_KEYS, esc, grade_key_of, grade_name, grade_of, meter

DATA = "data/research.json"
OUT = "index.html"
REPO_URL = "https://github.com/MoriochoRadio/sauna-science-hub"
SITE_URL = "https://moriochoradio.github.io/sauna-science-hub/"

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

EVIDENCE_GROUPS = OrderedDict([
    ("RCT", ["무작위 대조 시험(RCT)", "무작위 시험(추정)"]),
    ("임상시험", ["임상시험", "임상시험 I상", "임상시험 II상", "임상시험 III상", "임상시험 IV상", "대조 임상시험",
              "임상시험(추정)"]),
    ("메타·고찰", ["메타분석", "체계적 문헌고찰", "리뷰", "메타분석(추정)", "체계적 문헌고찰(추정)", "리뷰(추정)"]),
    ("관찰연구", ["코호트 연구", "환자-대조 연구", "관찰 연구", "단면 연구",
              "코호트 연구(추정)", "환자-대조 연구(추정)", "단면 연구(추정)"]),
    ("증례·논평", ["증례 보고", "증례 보고(추정)", "사설·논평", "서신"]),
    ("동물 실험", ["동물 실험(추정)"]),
])

# 필터에 보이는 이름(값은 그대로 — 공유 URL grp= 값이 바뀌지 않도록)
GROUP_LABEL = {"기타": "유형 미표기"}

AUTHOR_CAP = 6  # collect.py 가 저장하는 저자 수 상한


def ev_group(ev):
    for g, lst in EVIDENCE_GROUPS.items():
        if ev in lst:
            return g
    return "기타"


def load():
    try:
        with open(DATA, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[build] {DATA} 없음 — 빈 사이트 생성", file=sys.stderr)
        return {"updated": str(date.today()), "count": 0, "articles": []}


# 아이콘은 본문 맨 위의 SVG 묶음(SPRITE)을 <use> 로 가져다 쓴다 — 논문마다 같은 path 를 되풀이하지 않는다
def icon(name, cls=""):
    extra = f" {cls}" if cls else ""
    return f'<svg class="ic{extra}" aria-hidden="true"><use href="#i-{name}"/></svg>'


ICON_EXT = icon("ext")
ICON_CHEV = icon("chev", "chev")
ICON_X = icon("x")
ICON_LINK = icon("link")
SPRITE = (
    '<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>'
    '<symbol id="i-ext" viewBox="0 0 16 16"><path d="M6 3h7v7M13 3 4 12" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></symbol>'
    '<symbol id="i-chev" viewBox="0 0 16 16"><path d="m4 6 4 4 4-4" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></symbol>'
    '<symbol id="i-x" viewBox="0 0 16 16"><path d="m4.5 4.5 7 7m0-7-7 7" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round"/></symbol>'
    '<symbol id="i-link" viewBox="0 0 16 16"><path d="M6.8 9.2a2.6 2.6 0 0 0 3.7 0l2.2-2.2a2.6 2.6 0 0 0-3.7-3.7l-.9.9'
    'M9.2 6.8a2.6 2.6 0 0 0-3.7 0L3.3 9a2.6 2.6 0 0 0 3.7 3.7l.9-.9" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></symbol>'
    '</defs></svg>')


# ── 화면에 낼 때만 하는 글 다듬기 (데이터 파일은 그대로 둔다) ──────────────────────────

# 초록 맨 앞에 저널이 붙여 둔 인용 머리말: "저자. 제목. J Strength Cond Res XX(X): 000-000, 2026-본문…"
# 형식이 확실한 저널만 등록한다(모르는 형식을 넘겨짚어 본문을 자르지 않도록).
_CITE_LEADS = [
    re.compile(r"^.{0,400}?\bJ Strength Cond Res\b[^.]{0,40}?,\s*(?:19|20)\d{2}\s*[-–—]\s*", re.S),
]


def strip_citation_lead(text):
    """초록 앞의 저널 인용 머리말을 떼어 낸다. 본문이 충분히 남을 때만 자른다."""
    text = (text or "").strip()
    for pat in _CITE_LEADS:
        m = pat.match(text)
        if m and len(text) - m.end() >= 150:
            return text[m.end():].lstrip()
    return text


_TITLE_ABBR = re.compile(r"(?:\b(?:et al|vs|spp|sp|Inc|Ltd|Jr|Sr|Dr|St|No)|\.)\.$")


def clean_title(title):
    """목록 제목 끝의 마침표 하나를 뗀다(PubMed 제목은 대부분 마침표로 끝난다). 약어·말줄임표는 둔다."""
    t = (title or "").strip()
    if t.endswith(".") and not _TITLE_ABBR.search(t):
        return t[:-1].rstrip()
    return t


# 구조화 초록의 소제목. 영어는 전부 대문자이거나 아래 낱말일 때만, 한국어는 짧은 명사구일 때만 소제목으로 본다.
_EN_WORDS = ("Background|Backgrounds|Introduction|Context|Objective|Objectives|Purpose|Aim|Aims|Design|Setting|"
             "Participants|Patients|Methods|Materials and Methods|Patients and Methods|Methods and Results|"
             "Measurements|Interventions?|Results|Findings|Discussion|Limitations|Conclusion|Conclusions|"
             "Significance|Trial Registration")
_SEC_EN = re.compile(r"(?:^|(?<=[.!?] ))((?:[A-Z][A-Z ,&/\-]{2,38}[A-Z])|(?:" + _EN_WORDS + r")): +")
_SEC_KO = re.compile(r"(?:^|(?<=[.!?] ))([가-힣]{2,6}(?: (?:및 )?[가-힣]{2,6}){0,2}): +")
_SEC_BR = re.compile(r"(?:^|(?<=[.!?] ))\[([A-Za-z][A-Za-z ,&/\-]{2,38}|[가-힣]{2,6}(?: (?:및 )?[가-힣]{2,6}){0,2})\] *")


def split_sections(text):
    """구조화 초록을 [(소제목, 본문), …] 으로 나눈다. 소제목으로 시작하고 두 개 이상일 때만 나눈다.
    그렇지 않으면 [(None, 전체)] 를 돌려준다."""
    text = (text or "").strip()
    for pat in (_SEC_BR, _SEC_EN, _SEC_KO):
        ms = list(pat.finditer(text))
        if len(ms) >= 2 and ms[0].start() == 0:
            parts = []
            for i, m in enumerate(ms):
                end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
                body = text[m.end():end].strip()
                if body:
                    parts.append((m.group(1).strip(), body))
            if len(parts) >= 2:
                return parts
    return [(None, text)]


def abstract_html(text):
    """초록 HTML: 접힌 상태에서는 한 줄로 이어지고, 펼치면 소제목마다 단락이 된다(.sec)."""
    text = strip_citation_lead(text)
    if not text:
        return ""
    parts = split_sections(text)
    if len(parts) == 1 and parts[0][0] is None:
        return esc(text)
    return " ".join(f'<span class="sec"><b class="lab">{esc(lab)}:</b> {esc(body)}</span>' for lab, body in parts)


def date_ko(iso):
    """2026-12-16 → 2026년 12월 16일"""
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", str(iso or ""))
    if not m:
        return str(iso or "")
    return f"{int(m.group(1))}년 {int(m.group(2))}월 {int(m.group(3))}일"


def citation(a):
    """저널 인용 꼬리: 40(10):e1087-e1093"""
    vol, iss, pages = a.get("volume", ""), a.get("issue", ""), a.get("pages", "")
    s = vol
    if iss:
        s += f"({iss})"
    if pages:
        s += (":" if s else "") + pages
    return s


def card(a, idx, used=(), aside="", is_new=False):
    cats = a.get("categories") or ["기타"]
    tags_html = "".join(
        f'<li><button type="button" class="tag" data-cat="{esc(c)}" aria-label="{esc(c)} 주제 논문만 보기">{esc(c)}</button></li>'
        for c in cats)
    authors = a.get("authors", [])
    if authors:
        # 수집기가 저자를 AUTHOR_CAP 명까지만 저장하므로, 꽉 찼으면 나머지 인원수를 알 수 없다 → 숫자 없이 "외"
        capped = len(authors) >= AUTHOR_CAP
        if len(authors) == 1:
            first_author = authors[0]
        elif capped:
            first_author = authors[0] + " 외"
        else:
            first_author = authors[0] + f" 외\u00a0{len(authors)-1}명"
        author_full = ", ".join(authors) + (" 외" if capped else "")
    else:
        first_author = ""
        author_full = "저자 미상"
    evidence = a.get("evidence", "기타")
    mark, rank, state = grade_of(evidence)
    gkey = grade_key_of(evidence)
    group = ev_group(evidence)
    if evidence == "동물 실험(추정)":
        ev_note = "사람을 대상으로 한 결과가 아니라 등급을 매기지 않았습니다"
        grade_label = "근거 등급 없음"
        grade_txt = "등급 없음"
    elif state == "est":
        ev_note = "제목·초록의 단어로 설계를 추정해 한 단계 낮춰 표시했습니다"
        grade_label = f"근거 {rank}등급(추정)"
        grade_txt = f'{rank}등급<span class="g-est">추정</span>'
    elif state == "none":
        ev_note = "PubMed 출판 유형이 아직 'Journal Article'뿐이라 등급을 매기지 않았습니다"
        grade_label = "근거 등급 미상"
        grade_txt = "등급 미상"
    else:
        ev_note = "PubMed 출판 유형 기준"
        grade_label = f"근거 {rank}등급"
        grade_txt = f"{rank}등급"
    clinical = "1" if a.get("is_clinical") else "0"
    pmid = esc(a.get("pmid", str(idx)))
    title_ko = esc(clean_title(a.get("title_ko", "")))
    title_en = esc(clean_title(a.get("title", "")))
    abs_ko = abstract_html(a.get("abstract_ko", ""))
    abs_en = abstract_html(a.get("abstract", ""))
    if title_ko:
        title_html = (f'<span class="t-ko t-main">{title_ko}</span>'
                      f'<span class="t-en t-sub" lang="en">{title_en}</span>')
    else:
        title_html = f'<span class="t-en t-main" lang="en">{title_en}</span>'
    if abs_ko or abs_en:
        abs_inner = ((f'<span class="t-ko">{abs_ko}</span>' if abs_ko else "") +
                     (f'<span class="t-en" lang="en">{abs_en}</span>' if abs_en else ""))
        abs_html = f'<div class="abs" id="abs-{pmid}"><p>{abs_inner}</p></div>'
    else:
        abs_html = f'<div class="abs abs-none" id="abs-{pmid}"><p>PubMed에 초록이 없는 문서입니다.</p></div>'
    lang_btn = ('<button type="button" class="ab-lang" hidden>원문 초록 보기</button>' if abs_ko and abs_en else "")
    year = esc(a.get("year", "")) or "연도 미상"
    journal_raw = a.get("journal", "")
    journal = esc(journal_raw) or "출처 미상"
    cite = citation(a)
    url = esc(a.get("url", ""))
    doi = a.get("doi", "")
    doi_html = (f'<a class="lk" href="https://doi.org/{esc(doi)}" target="_blank" rel="noopener">DOI{ICON_EXT}</a>'
                if doi else "")
    meta = f'<span class="yr">{year}</span><span class="jr">{journal}</span>'
    if first_author:
        meta += f'<span class="au1">{esc(first_author)}</span>'
    src_full = (journal_raw or "출처 미상") + ". " + (a.get("year", "") or "연도 미상") + (f";{cite}" if cite else "")
    trans_row = ('<dt>번역</dt><dd>제목과 초록은 기계 번역이라 어색하거나 틀린 곳이 있을 수 있습니다.</dd>'
                 if (a.get("title_ko") or a.get("abstract_ko")) else "")
    used_html = ""
    if used:
        links = "".join(f'<li><a class="to-q" href="#q-{esc(i)}">{esc(q)}</a></li>' for i, q in used)
        used_html = f'<dt>쓰인 답</dt><dd><ul class="usedin">{links}</ul></dd>'
    aside_html = f'<p class="aside">{esc(aside)}</p>' if aside else ""
    new_attr = ' data-new="1"' if is_new else ""
    new_html = '<span class="newtag">새 논문</span>' if is_new else ""
    # 화면에 없는 전체 저자명만 검색용 속성으로 둔다 (본문 텍스트는 브라우저에서 DOM 으로 읽음)
    search_extra = esc(" ".join(authors).lower())
    return f"""
<article class="entry" id="p-{pmid}" data-idx="{idx}" data-year="{esc(a.get('year', '0'))}" data-rank="{rank}" data-grade="{gkey}" data-clinical="{clinical}" data-group="{esc(group)}" data-cats="{esc(json.dumps(cats, ensure_ascii=False))}" data-authors="{search_extra}"{new_attr}>
  <div class="ev">
    {meter(gkey, state)}
    <p class="ev-grade"><span class="sr">{esc(grade_label)}</span><span aria-hidden="true">{grade_txt}</span></p>
    <p class="ev-design">{esc(evidence.replace("(추정)", ""))}</p>
  </div>
  <div class="body">
    <h3><a class="t-link" href="#p-{pmid}" aria-expanded="false" aria-controls="det-{pmid}">{title_html}</a></h3>
    <p class="meta">{new_html}{meta}</p>
    {aside_html}
    <ul class="tags" aria-label="주제">{tags_html}</ul>
    {abs_html}
    <dl class="det" id="det-{pmid}" hidden>
      {used_html}
      <dt>저자</dt><dd class="d-au">{esc(author_full)}</dd>
      <dt>출처</dt><dd class="d-src"><span lang="en">{esc(src_full)}</span> · PMID {pmid}</dd>
      <dt>등급</dt><dd>{esc(grade_name(gkey))} · {esc(evidence)} — {esc(ev_note)}</dd>
      {trans_row}
    </dl>
    <div class="foot"><button type="button" class="abs-btn" aria-expanded="false" aria-controls="det-{pmid}"><span class="abs-lbl">자세히</span>{ICON_CHEV}</button>{lang_btn}<p class="links"><a class="lk" href="{url}" target="_blank" rel="noopener" aria-label="PubMed에서 보기, PMID {pmid}">PubMed{ICON_EXT}</a>{doi_html}<button type="button" class="lk cp" data-id="p-{pmid}" aria-label="이 논문으로 바로 가는 링크 복사">{ICON_LINK}<span>링크 복사</span></button></p></div>
  </div>
</article>"""


def evidence_map(articles):
    """주제 × 근거 등급 지도(표). 원 지름 = 논문 수(제곱근 비례), 색 = 등급. (표 HTML, 범례 HTML)"""
    keys = GRADE_KEYS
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
        f'<th scope="col">{meter(k)}<span class="h-full">{grade_name(k)}</span>'
        f'<span class="h-short" aria-hidden="true">{"미상" if k == "none" else k + "등급"}</span></th>' for k in keys)
    rows = []
    for c in CATEGORY_META:
        if not row_tot.get(c):
            continue
        tds = []
        for g in keys:
            n = cell.get((c, g), 0)
            if not n:
                tds.append('<td><span class="nil"><span class="sr">0편</span></span></td>')
                continue
            est = cell_est.get((c, g), 0)
            est_txt = f", 그중 추정 {est}편" if est else ""
            label = f"{c} {grade_name(g)} {n}편{est_txt}"
            tds.append(
                f'<td><button type="button" class="cellbtn" data-cat="{esc(c)}" data-grade="{g}" '
                f'aria-pressed="false" aria-label="{esc(label)}" title="{esc(label)}">'
                f'{dot(n, g)}<span class="n" aria-hidden="true">{n}</span></button></td>')
        row_label = f"{c} 주제 전체 {row_tot[c]}편"
        rows.append(
            f'<tr><th scope="row"><button type="button" class="cellbtn rowbtn" data-cat="{esc(c)}" data-grade="all" '
            f'aria-pressed="false" aria-label="{esc(row_label)}" title="{esc(row_label)}">{esc(c)}</button></th>'
            f'{"".join(tds)}<td class="tot">{row_tot[c]}</td></tr>')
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
            foot.append('<td><span class="nil"><span class="sr">0편</span></span></td>')
    table = (f'<thead><tr><th scope="col" class="corner">주제</th>{head}<th scope="col" class="tot">합계</th></tr></thead>'
             f'<tbody>{"".join(rows)}</tbody>'
             f'<tfoot><tr><th scope="row">논문 수</th>{"".join(foot)}<td class="tot">{len(articles)}</td></tr></tfoot>')
    # 크기 범례: 실제 값 세 개(1편 · 중간 · 최대)
    samples = sorted({1, max(1, round(mx / 3)), mx})
    lg = "".join(
        f'<span class="lgi"><i style="--d:{math.sqrt(n / mx):.2f}"></i>{n}편</span>' for n in samples)
    return table, lg


def build():
    data = load()
    # 저장된 추정 라벨을 지금 규칙으로 다시 매긴다(데이터 파일은 봇이 다음 수집 때 갱신한다)
    articles = [dict(a, evidence=refine_label(a.get("evidence"), a.get("title", ""), a.get("abstract", "")))
                for a in data.get("articles", [])]
    papers = {a["pmid"]: a for a in articles}
    ans = answers.load()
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
    year_stats = " · ".join(f"{y}년 {n}편" for y, n in sorted(years.items(), reverse=True)[:6])

    # 등급 기준표(읽는 법)
    key_rows = []
    for k, desc, plain in GRADE_KEY:
        key_rows.append(
            f'<li>{meter(k)}<span class="k-name">{grade_name(k)}</span>'
            f'<span class="k-desc">{esc(desc)}<span class="k-plain">{esc(plain)}</span></span>'
            f'<span class="k-n">{grade_counts.get(k, 0)}편</span></li>')
    key_html = "".join(key_rows)

    # 필터: 근거 등급
    gr_btns = [f'<button type="button" class="opt" data-grade="all" aria-pressed="true">'
               f'<span class="o-name">전체 등급</span><span class="cnt">{total}</span></button>']
    for k in GRADE_KEYS:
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
    for g in list(EVIDENCE_GROUPS) + ["기타"]:
        if group_counts.get(g):
            ev_btns.append(
                f'<button type="button" class="opt" data-group="{esc(g)}" aria-pressed="false"><span class="o-name">{esc(GROUP_LABEL.get(g, g))}</span><span class="cnt">{group_counts[g]}</span></button>'
            )
    ev_html = "".join(ev_btns)

    # 질문별 답(첫 화면)
    if ans:
        new = answers.new_pmids(ans, articles)
        used, aside = answers.used_in(ans), ans["aside"]
        qa_html, qnav_html, nq = answers.render(ans, papers), answers.render_nav(ans), len(ans["questions"])
        reviewed, nrev = ans["reviewed_on"], len(ans["reviewed_pmids"])
        n_used, n_aside, n_rest = answers.coverage(ans)
        caution = ans["caution"]
    else:
        new, used, aside, qa_html, qnav_html, nq, reviewed, nrev = set(), {}, {}, "", "", 0, updated, 0
        n_used, n_aside, n_rest, caution = 0, 0, 0, ""
    fresh_html = (f'<p class="fresh"><a class="to-new" href="?new=1">답을 정리한 뒤 들어온 새 논문 {len(new)}편 보기</a></p>'
                  if ans and new else "")
    cards_html = "\n".join(card(a, i, used.get(a["pmid"], ()), aside.get(a["pmid"], ""), bool(ans) and a["pmid"] in new)
                           for i, a in enumerate(articles))
    # 수집된 논문이 하나도 없을 때(첫 실행 · 데이터 파일 없음)의 안내
    nodata_html = ("" if articles else
                   '    <div class="nores"><p class="nr-h">아직 수집된 논문이 없습니다</p>'
                   '<p>매일 한 번 PubMed에서 새 논문을 가져옵니다. 잠시 뒤 다시 확인해 주세요.</p></div>')
    yearline_html = (f'    <p class="yearline" id="yearline">발표 연도 · {esc(year_stats)}</p>' if year_stats else "")
    map_html, map_legend = evidence_map(articles)

    # 답 파일이 없으면 논문 목록만 보여 준다(data-noans 가 답 화면 · 탭 · 설명을 감춘다)
    html_doc = ((TEMPLATE if ans else TEMPLATE.replace("<html ", "<html data-noans ", 1))
        .replace("__TITLE__", "사우나, 정말 몸에 좋을까? — 사우나 사이언스 허브")
        .replace("__DESC__", "혈압, 수면, 체중, 근육통까지 사우나에 관한 질문에 PubMed 논문으로 답합니다. 답마다 근거가 얼마나 탄탄한지 막대로 보여 주고 원 논문으로 연결합니다.")
        .replace("__SITE__", SITE_URL)
        .replace("__TOTAL__", str(total))
        .replace("__CLINICAL__", str(clinical))
        .replace("__NCAT__", str(len(cat_counts)))
        .replace("__UPDATED_KO__", esc(date_ko(updated)))
        .replace("__UPDATED__", esc(updated))
        .replace("__MAP_LEGEND__", map_legend)
        .replace("__MAP__", map_html)
        .replace("__QA__", qa_html)
        .replace("__QNAV__", qnav_html)
        .replace("__NQ__", str(nq))
        .replace("__FRESH__", fresh_html)
        .replace("__CAUTION__", esc(caution))
        .replace("__NUSED__", str(n_used))
        .replace("__NASIDE__", str(n_aside))
        .replace("__NREST__", str(n_rest))
        .replace("__REVIEWED_KO__", esc(date_ko(reviewed)))
        .replace("__REVIEWED__", esc(reviewed))
        .replace("__NREV__", str(nrev))
        .replace("__KEY__", key_html)
        .replace("__GRADE_FILTERS__", grade_html)
        .replace("__FILTERS__", filter_html)
        .replace("__EVIDENCE_FILTERS__", ev_html)
        .replace("__REPO__", REPO_URL)
        .replace("__SPRITE__", SPRITE)
        .replace("__ICON_EXT__", ICON_EXT)
        .replace("__ICON_CHEV__", ICON_CHEV)
        .replace("__ICON_X__", ICON_X)
        .replace("__ICON_LINK__", ICON_LINK)
        .replace("__CARDS__", cards_html)
        .replace("__NODATA__", nodata_html)
        .replace("__YEARLINE__", yearline_html))

    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html_doc)
    print(f"[build] index.html 생성 완료 ({len(articles)}편)", file=sys.stderr)



TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko" data-theme="light" data-lang="ko" data-view="full">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>__TITLE__</title>
<meta name="description" content="__DESC__">
<link rel="canonical" href="__SITE__">
<meta property="og:title" content="__TITLE__">
<meta property="og:description" content="__DESC__">
<meta property="og:type" content="website">
<meta property="og:url" content="__SITE__">
<meta property="og:site_name" content="사우나 사이언스 허브">
<meta property="og:locale" content="ko_KR">
<meta property="og:image" content="__SITE__og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="사우나, 정말 몸에 좋을까? — 사우나 사이언스 허브">
<meta name="twitter:card" content="summary_large_image">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#111318" media="(prefers-color-scheme: dark)">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%23ffffff'/%3E%3Crect x='4' y='9' width='4' height='14' rx='1' fill='%230f4a96'/%3E%3Crect x='9' y='9' width='4' height='14' rx='1' fill='%231b64be'/%3E%3Crect x='14' y='9' width='4' height='14' rx='1' fill='%232f80e4'/%3E%3Crect x='19' y='9' width='4' height='14' rx='1' fill='%235fa3ee'/%3E%3Crect x='24' y='9' width='4' height='14' rx='1' fill='%23d5dae1'/%3E%3C/svg%3E">
<script>
/* 첫 페인트 전에 테마·언어·목록 보기 적용(깜빡임 방지): 저장값 > 시스템 설정 */
(function(){var d=document.documentElement,t=null,l=null,v=null;
try{t=localStorage.getItem('ssh-theme');l=localStorage.getItem('ssh-lang');v=localStorage.getItem('ssh-view');}catch(e){}
if(t!=='dark'&&t!=='light'){t=(window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches)?'dark':'light';}
d.setAttribute('data-theme',t);d.setAttribute('data-lang',l==='en'?'en':'ko');d.setAttribute('data-view',v==='compact'?'compact':'full');
d.setAttribute('data-tab',(d.hasAttribute('data-noans')||/[?&](view=papers|q=|cat=|grp=|grade=|sort=|new=)/.test(location.search)||/^#(p-|list)/.test(location.hash))?'papers':'answers');})();
</script>
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="preload" as="style" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css" onload="this.onload=null;this.rel='stylesheet'">
<noscript><link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"></noscript>
<style>
/* 색 규칙: 바탕·글자는 무채색, 파랑 한 가지의 진하기 = 근거 등급(진할수록 강한 근거). 주제에는 색을 쓰지 않는다. */
/* 웹폰트가 오기 전 Windows 기본 글꼴(맑은 고딕)은 한글 폭이 넓다 — 크기를 맞춰 글자가 바뀔 때 줄이 밀리지 않게 한다 */
@font-face{font-family:"Pretendard Fallback";src:local("Malgun Gothic");size-adjust:88%}
:root{
  --bg:#ffffff; --bg2:#f6f7f9; --surface:#ffffff; --raised:#f0f2f5; --hover:#f4f5f7;
  --line:rgba(17,24,39,.11); --line2:rgba(17,24,39,.07);
  --ink:#111827; --ink2:#4b5565; --ink3:#626b7d;
  --accent:#1757ac; --accent-strong:#0f4a96; --on-accent:#ffffff; --focus:#1b64be; --mark:#ffec99;
  --g1:#0f4a96; --g2:#1b64be; --g3:#2f80e4; --g4:#5fa3ee; --g5:#8fbff3; --gnone:#c6ccd5; --track:#e3e7ec;
  /* 옅은 등급 색은 흰 바탕에서 잘 안 보인다 — 같은 색의 진한 테두리(대비 3:1 이상)를 두른다 */
  --r4:#3d86e0; --r5:#4a8fe3; --rnone:#858d9b;
  --sans:"Pretendard Variable",Pretendard,"Pretendard Fallback",-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR","Segoe UI",sans-serif;
  --ease:cubic-bezier(.22,1,.36,1);
  --shadow-pop:0 12px 32px rgba(17,24,39,.14),0 2px 6px rgba(17,24,39,.06);
  --top:64px; --rail:128px;
  color-scheme:light;
}
[data-theme="dark"]{
  --bg:#111318; --bg2:#15181e; --surface:#171a20; --raised:#20242c; --hover:#1b1f26;
  --line:rgba(238,240,245,.12); --line2:rgba(238,240,245,.07);
  --ink:#eef0f5; --ink2:#b3b9c6; --ink3:#9299a8;
  --accent:#8fbff3; --accent-strong:#b6d5f8; --on-accent:#0b1a33; --focus:#8fbff3; --mark:#5c4a0e;
  --g1:#cce3fd; --g2:#9dc8f7; --g3:#6aabf1; --g4:#3a8ae6; --g5:#2366b8; --gnone:#4b515c; --track:#2a2f38;
  --r4:#3a8ae6; --r5:#2f74cc; --rnone:#7a8290;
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
:focus-visible{outline:2px solid var(--focus);outline-offset:2px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.wrap{max-width:1280px;margin:0 auto;padding:0 32px}
.ic{width:16px;height:16px;flex:none}
.skip{position:absolute;left:12px;top:-60px;background:var(--ink);color:var(--bg);padding:10px 16px;font-weight:600;z-index:80;border-radius:8px}
.skip:focus{top:12px}

/* ── 근거 막대: 다섯 칸, 채운 칸이 많을수록 강한 근거 ── */
.meter{display:inline-flex;gap:2px;flex:none;vertical-align:middle}
.meter i{display:block;width:8px;height:12px;border-radius:2px;background:var(--track)}
.g1{--gc:var(--g1);--gr:var(--g1)} .g2{--gc:var(--g2);--gr:var(--g2)} .g3{--gc:var(--g3);--gr:var(--g3)}
.g4{--gc:var(--g4);--gr:var(--r4)} .g5{--gc:var(--g5);--gr:var(--r5)} .gnone{--gc:var(--gnone);--gr:var(--rnone)}
.meter.f1 i:nth-child(-n+1),.meter.f2 i:nth-child(-n+2),.meter.f3 i:nth-child(-n+3),.meter.f4 i:nth-child(-n+4),.meter.f5 i:nth-child(-n+5){background:var(--gc);box-shadow:inset 0 0 0 1px var(--gr)}
/* 키워드 추정: 채운 칸을 테두리만 — 출판 유형으로 확인된 등급과 구분 */
.meter.est.f1 i:nth-child(-n+1),.meter.est.f2 i:nth-child(-n+2),.meter.est.f3 i:nth-child(-n+3),.meter.est.f4 i:nth-child(-n+4),.meter.est.f5 i:nth-child(-n+5){background:transparent;box-shadow:inset 0 0 0 1.5px var(--gr)}

/* ── 두 칸 전환 버튼(언어 · 목록 보기) ── */
.seg{display:inline-flex;padding:2px;border-radius:10px;background:var(--raised);flex:none}
.seg button{height:32px;padding:0 12px;border:0;border-radius:8px;background:none;color:var(--ink2);font-size:14px;font-weight:500;cursor:pointer;white-space:nowrap;transition:color .15s var(--ease),background-color .15s var(--ease)}
.seg button:hover{color:var(--ink)}
.seg button[aria-pressed="true"]{background:var(--surface);color:var(--ink);font-weight:600;box-shadow:0 0 0 1px var(--line),0 1px 2px rgba(17,24,39,.06)}

/* ── 상단 바: 이름 · 검색 · 보기 설정 ── */
.top{position:sticky;top:0;z-index:40;background:var(--bg);border-bottom:1px solid var(--line)}
.top .wrap{display:grid;grid-template-columns:auto auto minmax(0,1fr) auto;align-items:center;gap:24px;height:var(--top)}
.brand{display:flex;align-items:center;gap:10px;font-size:16px;font-weight:650;letter-spacing:-.01em;text-decoration:none;white-space:nowrap;border-radius:6px}
.brand svg{width:22px;height:22px;flex:none}
.searchrow{display:flex;gap:8px;min-width:0;width:100%;max-width:400px;justify-self:end}
.searchbox{position:relative;flex:1;min-width:0}
.searchbox svg{position:absolute;left:12px;top:50%;width:18px;height:18px;transform:translateY(-50%);color:var(--ink3);pointer-events:none}
.search{width:100%;height:40px;padding:0 12px 0 40px;border:1px solid var(--line);border-radius:10px;background:var(--raised);font-size:15px;transition:border-color .15s var(--ease),background-color .15s var(--ease),box-shadow .15s var(--ease)}
.search::placeholder{color:var(--ink3);opacity:1}
.search:hover{border-color:color-mix(in srgb,var(--ink) 22%,transparent)}
.search:focus{outline:none;background:var(--surface);border-color:var(--focus);box-shadow:0 0 0 3px color-mix(in srgb,var(--focus) 22%,transparent)}
input[type=search]::-webkit-search-cancel-button{filter:grayscale(1);cursor:pointer}
.kbd{position:absolute;right:10px;top:50%;transform:translateY(-50%);font-size:12px;line-height:1;color:var(--ink3);border:1px solid var(--line);border-radius:4px;padding:3px 6px;background:var(--surface);pointer-events:none}
.search:focus ~ .kbd,.search:not(:placeholder-shown) ~ .kbd{display:none}
.tools{display:flex;justify-content:flex-end;align-items:center;gap:8px}
.ibtn{display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;border:0;border-radius:8px;background:transparent;color:var(--ink2);cursor:pointer;transition:background-color .15s var(--ease),color .15s var(--ease)}
.ibtn:hover{background:var(--raised);color:var(--ink)}
.ibtn svg{width:18px;height:18px}
.fbtn{display:none}

/* ── 화면 전환: 질문별 답 | 논문 ── */
.tabs{display:flex;align-self:stretch;gap:4px}
.tabs a{min-height:44px;display:flex;align-items:center;gap:6px;padding:0 12px;font-size:15px;font-weight:500;color:var(--ink2);text-decoration:none;border-bottom:2px solid transparent;border-top:2px solid transparent;white-space:nowrap;transition:color .15s var(--ease)}
.tabs a:hover{color:var(--ink)}
.tabs a[aria-current="page"]{color:var(--ink);font-weight:650;border-bottom-color:var(--ink)}
.tn{font-size:13px;font-weight:500;color:var(--ink3);font-variant-numeric:tabular-nums}
[data-tab="answers"] .view-p,[data-tab="papers"] .view-a,[data-tab="answers"] .fbtn{display:none}
[data-noans] .view-a,[data-noans] #tabA,[data-noans] .ans-only{display:none}
main:focus{outline:none}

/* ── 질문별 답: 머리 ── */
.intro{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:24px 64px;align-items:end;padding-top:40px;padding-bottom:32px}
.intro h1{font-size:30px;line-height:1.3;font-weight:700;letter-spacing:-.025em;text-wrap:balance}
.lede{margin-top:10px;color:var(--ink2);font-size:16px;line-height:1.65;max-width:36em;text-wrap:pretty}
.howbar{display:none}
.lede a,.stamp a,.legend a{white-space:nowrap}
.stamp{margin-top:10px;font-size:14px;color:var(--ink3)}
.lede a,.stamp a,.legend a,.fresh a,.toans a,.qfind a,.qnotes a{color:var(--accent);font-weight:500;text-decoration:none;border-radius:4px}
.stamp a:hover,.legend a:hover,.fresh a:hover,.toans a:hover,.qfind a:hover,.qnotes a:hover{text-decoration:underline}
.fresh{margin-top:6px;font-size:14px}
.caution{margin-top:14px;max-width:40em;padding:10px 14px;border:1px solid var(--line);border-radius:10px;font-size:15px;color:var(--ink);text-wrap:pretty}
.caution a{color:var(--accent);font-weight:500;text-decoration:none;white-space:nowrap}
.caution a:hover{text-decoration:underline}
.legend{max-width:392px}
.lg-bars{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:0;font-size:12px;line-height:1.35;color:var(--ink2);text-align:center}
.lg-bars span{min-width:58px}
.lg-bars em{display:flex;align-items:flex-end;justify-content:center;height:41px;margin-bottom:5px;border-bottom:1.5px solid color-mix(in srgb,var(--ink) 46%,transparent)}
.legend figcaption{margin-top:8px;font-size:13px;color:var(--ink3);line-height:1.5}

/* ── 근거 그림(수확 도표): 막대 하나 = 논문 한 편, 자리 = 결과 방향, 높이 = 연구 설계 등급 ── */
.bars i,.lg-bars i{display:block;flex:none;width:8px;height:calc(var(--f,0)*8px);border-radius:2px 2px 0 0;background:var(--gc);box-shadow:inset 0 0 0 1px var(--gr)}
.bars .f1,.lg-bars .f1{--f:1}.bars .f2,.lg-bars .f2{--f:2}.bars .f3,.lg-bars .f3{--f:3}.bars .f4,.lg-bars .f4{--f:4}.bars .f5,.lg-bars .f5{--f:5}
.bars .f0,.lg-bars .f0{height:4px}
.bars .est{background:transparent;box-shadow:inset 0 0 0 1.5px var(--gr)}
.hp{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px}
.hp2{grid-template-columns:repeat(2,minmax(0,1fr))}
.ln{display:flex;flex-direction:column;min-width:0}
.bars{display:flex;align-items:flex-end;gap:3px;height:42px;padding:0 6px;border-bottom:1.5px solid color-mix(in srgb,var(--ink) 46%,transparent)}
.z .bars{border-bottom-color:var(--line)}
.ll{margin-top:5px;padding:0 6px;font-size:12px;line-height:1.35;color:var(--ink2);white-space:nowrap}
.ll b{font-weight:600;color:var(--ink);font-variant-numeric:tabular-nums}
.z .ll,.z .ll b{color:var(--ink3);font-weight:400}

/* ── 질문 목록 ── */
.alayout{display:grid;grid-template-columns:152px minmax(0,1fr);gap:48px;padding-bottom:80px;border-top:0}
.qnav{position:sticky;top:calc(var(--top) + 20px);align-self:start}
.qnav ul{list-style:none;display:flex;flex-direction:column;gap:2px;margin-left:-10px}
.qnav a{display:flex;align-items:center;justify-content:space-between;min-height:36px;padding:0 10px;border-radius:8px;font-size:15px;color:var(--ink2);text-decoration:none;white-space:nowrap}
.qnav a:hover{background:var(--hover);color:var(--ink)}
.qnav a[aria-current="true"]{background:var(--raised);color:var(--ink);font-weight:600}
.qnav .cnt{font-size:13px;font-weight:400;color:var(--ink3);font-variant-numeric:tabular-nums}
.qlist{grid-column:2;min-width:0}
[data-q] .intro{display:none}
[data-q] .alayout{padding-top:32px}
[data-q] .vg{margin-top:0!important}
[data-q] .vg:not([hidden]) ~ .vg{margin-top:32px!important}
main{min-height:72vh}
.vg{scroll-margin-top:calc(var(--top) + 12px)}
.vg+.vg{margin-top:44px}
.vg-h{display:flex;align-items:baseline;flex-wrap:wrap;gap:2px 12px;padding-bottom:12px;border-bottom:1px solid var(--line)}
.vg-h h2{font-size:20px;font-weight:650;letter-spacing:-.015em;line-height:1.4}
.vg-h p{font-size:14px;color:var(--ink3)}
.qa{border-bottom:1px solid var(--line2);scroll-margin-top:calc(var(--top) + 8px)}
.qa-h{position:relative;display:grid;grid-template-columns:minmax(0,1fr) 328px 16px;gap:0 32px;align-items:center;padding:18px 12px 16px;margin:0 -12px;border-radius:10px;transition:background-color .15s var(--ease)}
.qa-h:hover{background:var(--hover)}
.qa h3{font-size:17px;font-weight:650;line-height:1.45;letter-spacing:-.01em}
.q-btn{border:0;background:none;font:inherit;letter-spacing:inherit;text-align:left;cursor:pointer;color:inherit;border-radius:4px}
.q-btn::after{content:"";position:absolute;inset:0;border-radius:10px}
.q-btn:focus-visible{outline:none}
.q-btn:focus-visible::after{outline:2px solid var(--focus);outline-offset:-2px}
.q-a{margin-top:4px;font-size:15px;line-height:1.6;color:var(--ink2);max-width:36em;text-wrap:pretty}
.qa-h .chev{color:var(--ink3);transition:transform .2s var(--ease)}
.qa.open .chev{transform:rotate(180deg)}
.qa.open .q-a{color:var(--ink)}
.qd{padding:4px 0 20px}
.qnotes{list-style:none;margin:0 0 20px;padding:12px 16px;border-radius:10px;background:var(--bg2);font-size:14px;line-height:1.6;color:var(--ink2)}
.qnotes li+li{margin-top:4px}
.qlane+.qlane{margin-top:20px}
.qlane h4{font-size:14px;font-weight:600;padding-bottom:6px;border-bottom:1px solid var(--line2)}
.qlane h4 span{font-weight:400;color:var(--ink3);margin-left:4px;font-variant-numeric:tabular-nums}
.qlane ul{list-style:none}
.qp{display:grid;grid-template-columns:132px minmax(0,1fr) auto;gap:0 20px;padding:12px 0;border-bottom:1px solid var(--line2)}
.qlane li:last-child{border-bottom:0}
.qp-ev{font-size:13px;line-height:1.45;color:var(--ink2);padding-top:5px}
.qp-ev .meter{display:flex;margin-bottom:6px}
.qp-ev .meter i{width:7px;height:10px}
.qp-g{display:block;font-weight:600;color:var(--ink)}
.qp-d{display:block}
.qp-s{font-size:15px;line-height:1.6;max-width:38em;text-wrap:pretty}
.qp-m{margin-top:2px;font-size:13px;color:var(--ink3);line-height:1.5}
.dot-sep::before{content:"·";margin:0 6px}
.qp-l{display:flex;gap:0 14px;align-self:start}
.qp-l .lk{min-height:32px}
.qd-f{margin-top:8px}
.qfind{padding:0 0 20px;font-size:15px;color:var(--ink2);line-height:1.6}
.qfind b{color:var(--ink);font-weight:600}

/* ── 논문 화면: 주제 × 근거 등급 지도(접어 둠) ── */
.toans{padding-top:12px;font-size:14px;color:var(--ink2)}
.mapcard{border-bottom:1px solid var(--line)}
.mapcard summary{list-style:none;cursor:pointer;border-radius:8px}
.mapcard summary::-webkit-details-marker{display:none}
.maph{display:flex;align-items:center;gap:6px;min-height:44px}
.maph h2{font-size:14px;font-weight:500;color:var(--ink2)}
.mapcard summary:hover h2{color:var(--ink)}
.maph .chev{color:var(--ink3);transition:transform .2s var(--ease)}
.mapcard[open] .maph .chev{transform:rotate(180deg)}
.gm{width:100%;border-collapse:collapse;margin-top:8px;font-size:14px;table-layout:fixed}
.gm th,.gm td{padding:0;text-align:center;font-weight:400;height:40px}
.gm thead th{font-size:13px;color:var(--ink2);height:auto;vertical-align:bottom;padding-bottom:8px;border-bottom:1px solid var(--line);line-height:1.3}
.gm thead .meter{display:flex;justify-content:center;margin-bottom:6px}
.gm thead .meter i{width:6px;height:10px}
.gm .corner{text-align:left;width:96px}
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
.rowbtn{justify-content:flex-start;width:auto;margin-left:-8px;padding:0 8px;font-size:14px;color:var(--ink);white-space:nowrap}
.rowbtn[aria-pressed="true"]{font-weight:600}
.dot{display:block;flex:none;width:calc(6px + 20px * var(--d));height:calc(6px + 20px * var(--d));border-radius:50%;background:var(--gc);box-shadow:inset 0 0 0 1px var(--gr)}
.nil::before{content:"";display:inline-block;width:3px;height:3px;border-radius:50%;background:var(--ink3);opacity:.45;vertical-align:middle}
.mapfoot{display:flex;flex-wrap:wrap;align-items:center;gap:4px 20px;margin:12px 0 16px;font-size:13px;color:var(--ink3);line-height:1.5}
.lgsize{display:inline-flex;align-items:center;gap:12px}
.lgi{display:inline-flex;align-items:center;gap:6px;font-variant-numeric:tabular-nums}
.lgi i{display:block;width:calc(6px + 20px * var(--d));height:calc(6px + 20px * var(--d));border-radius:50%;background:var(--gnone);box-shadow:inset 0 0 0 1px var(--rnone)}

/* ── 본문: 왼쪽 필터 | 오른쪽 결과 목록 ── */
.layout{display:grid;grid-template-columns:240px minmax(0,1fr);gap:48px;padding-top:24px;padding-bottom:80px}
.side{position:sticky;top:var(--top);align-self:start;max-height:calc(100vh - var(--top));overflow:auto;padding:8px 8px 24px 0;scrollbar-width:thin}
.sheet-head,.sheet-foot,.scrim{display:none}
.grp+.grp{margin-top:20px}
.grp h2{font-size:13px;font-weight:600;color:var(--ink2);margin:0 0 4px 8px}
.opts{display:flex;flex-direction:column;gap:2px}
.opt{display:flex;align-items:center;gap:10px;width:100%;min-height:34px;padding:5px 8px;border:0;border-radius:8px;background:none;cursor:pointer;text-align:left;font-size:15px;color:var(--ink);transition:background-color .15s var(--ease)}
.opt:hover{background:var(--hover)}
.opt .o-name{flex:1}
.opt .cnt{font-variant-numeric:tabular-nums;color:var(--ink3);font-size:13px}
.opt .meter i{width:6px;height:10px}
.opt[aria-pressed="true"]{background:var(--raised);font-weight:600}
.opt[aria-pressed="true"] .cnt{color:var(--ink)}
.opt.zero:not([aria-pressed="true"]) .o-name,.opt.zero:not([aria-pressed="true"]) .cnt{color:var(--ink3)}
.opt.zero:not([aria-pressed="true"]) .meter{opacity:.45}

.results{min-width:0}
.results:focus{outline:none}
.bar{display:flex;align-items:center;gap:8px 16px;flex-wrap:wrap;min-height:48px;padding-bottom:12px;border-bottom:1px solid var(--line)}
.bar h1{font-size:20px;font-weight:650;letter-spacing:-.01em}
.count{font-size:15px;color:var(--ink2)}
.count b{font-weight:600;color:var(--ink);font-variant-numeric:tabular-nums}
.bartools{margin-left:auto;display:flex;align-items:center;gap:12px}
.sortwrap{display:flex;align-items:center;gap:8px;font-size:14px;color:var(--ink2)}
.sortsel{height:36px;padding:0 32px 0 12px;border:1px solid var(--line);border-radius:10px;background:var(--surface) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='m4 6 4 4 4-4' fill='none' stroke='%23808899' stroke-width='1.5' stroke-linecap='round'/%3E%3C/svg%3E") no-repeat right 10px center/14px;appearance:none;-webkit-appearance:none;cursor:pointer;font-size:14px;color:var(--ink)}
.sortsel:hover{border-color:color-mix(in srgb,var(--ink) 25%,transparent)}
.chips{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding-top:12px}
.chip{display:inline-flex;align-items:center;gap:6px;height:32px;padding:0 8px 0 12px;border:1px solid var(--line);border-radius:8px;background:var(--surface);cursor:pointer;font-size:14px;color:var(--ink)}
.chip:hover{background:var(--hover)}
.chip .ic{color:var(--ink3)}
.reset,.sharebtn{display:inline-flex;align-items:center;gap:4px;border:0;background:none;color:var(--accent);font-weight:600;cursor:pointer;min-height:32px;font-size:14px;padding:0 4px;border-radius:6px}
.reset:hover,.sharebtn:hover{text-decoration:underline;text-underline-offset:.22em}
.sharebtn{margin-left:auto;font-weight:500}

/* ── 논문 한 편 ── */
.entry{display:grid;grid-template-columns:var(--rail) minmax(0,1fr);column-gap:24px;padding:24px 0;border-bottom:1px solid var(--line2);scroll-margin-top:calc(var(--top) + 8px)}
.entry.hit{animation:hit 2.4s var(--ease)}
@keyframes hit{0%,40%{background:color-mix(in srgb,var(--g5) 22%,transparent)}100%{background:transparent}}
.ev{padding-top:5px}
.ev-grade{margin-top:8px;font-size:15px;font-weight:650;line-height:1.3;color:var(--ink)}
.g-est{margin-left:6px;font-size:12px;font-weight:500;color:var(--ink2);border:1px solid var(--line);border-radius:4px;padding:1px 4px;vertical-align:1px}
.ev-design{margin-top:2px;font-size:13px;color:var(--ink2);line-height:1.4}
.entry h3{font-size:18px;font-weight:600;line-height:1.45;letter-spacing:-.01em;text-wrap:pretty;max-width:44em}
.t-link{display:block;text-decoration:none;border-radius:4px}
.t-link:hover .t-main{text-decoration:underline;text-decoration-thickness:1.5px}
.t-sub{display:block;margin-top:4px;font-size:14px;font-weight:400;line-height:1.5;color:var(--ink3);letter-spacing:0}
.meta{margin-top:8px;font-size:13px;color:var(--ink2);line-height:1.5;text-wrap:pretty}
.meta span+span::before{content:"·";margin:0 6px;color:var(--ink3)}
.meta .yr{font-weight:600;color:var(--ink);font-variant-numeric:tabular-nums}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;list-style:none}
.tag{position:relative;display:block;border:0;font-size:13px;line-height:1;color:var(--ink2);background:var(--raised);padding:5px 8px;border-radius:6px;cursor:pointer;transition:background-color .15s var(--ease),color .15s var(--ease)}
.tag:hover{color:var(--ink);background:color-mix(in srgb,var(--ink) 10%,var(--raised))}
.tag[aria-pressed="true"]{color:var(--bg);background:var(--ink)}
.aside{margin-top:8px;font-size:13px;line-height:1.5;color:var(--ink2)}
.newtag{font-weight:600;color:var(--ink);border:1px solid var(--line);border-radius:4px;padding:1px 5px;font-size:12px}
.meta .newtag+.yr::before{content:none}
.meta .newtag{margin-right:8px}
.usedin{list-style:none;display:flex;flex-wrap:wrap;gap:2px 14px}
.usedin a{color:var(--accent);font-weight:500;text-decoration:none}
.usedin a:hover{text-decoration:underline}
.abs{margin-top:12px;max-width:44em;text-wrap:pretty;font-size:15px;line-height:1.7;color:var(--ink2)}
.abs p{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
.abs .lab{font-weight:600;color:var(--ink)}
.entry.open .abs{color:var(--ink)}
.entry.open .abs p{display:block;-webkit-line-clamp:unset;overflow:visible}
.entry.open .sec{display:block}
.entry.open .sec+.sec{margin-top:10px}
.abs-none{color:var(--ink3);font-size:14px}
/* 언어: 기본 한국어. 원문 모드에서는 영어 제목이 주 제목이 되고 초록도 원문으로. .alt = 이 논문만 반대 언어 */
.abs .t-en{display:none}
[data-lang="en"] .t-ko{display:none}
[data-lang="en"] .abs .t-en{display:inline}
[data-lang="en"] .t-en.t-sub{margin-top:0;font-size:inherit;font-weight:inherit;line-height:inherit;color:inherit;letter-spacing:inherit}
.entry.alt .abs .t-ko{display:none}
.entry.alt .abs .t-en{display:inline}
[data-lang="en"] .entry.alt .abs .t-ko{display:inline}
[data-lang="en"] .entry.alt .abs .t-en{display:none}
.abs p>span:only-child{display:inline!important}
.det{display:grid;grid-template-columns:auto minmax(0,1fr);gap:6px 16px;margin-top:16px;padding-top:12px;border-top:1px solid var(--line2);font-size:13px;line-height:1.55;max-width:50.8em}
.det dt{color:var(--ink3);white-space:nowrap}
.det dd{color:var(--ink2)}
.foot{display:flex;align-items:center;flex-wrap:wrap;gap:0 8px;margin-top:8px}
.abs-btn,.ab-lang{display:inline-flex;align-items:center;gap:4px;min-height:36px;padding:0 8px;border:0;border-radius:8px;background:none;color:var(--accent);font-weight:600;font-size:14px;cursor:pointer;transition:background-color .15s var(--ease)}
.abs-btn{margin-left:-8px}
.ab-lang{font-weight:500}
.abs-btn:hover,.ab-lang:hover{background:var(--hover)}
.abs-btn .chev{transition:transform .2s var(--ease)}
.abs-btn[aria-expanded="true"] .chev{transform:rotate(180deg)}
.links{display:flex;align-items:center;gap:0 16px;margin-left:auto}
.lk{display:inline-flex;align-items:center;gap:4px;min-height:36px;border:0;background:none;padding:0;font-size:14px;font-weight:500;color:var(--accent);text-decoration:none;border-radius:6px;cursor:pointer;white-space:nowrap}
.lk:hover{text-decoration:underline;text-underline-offset:.22em}
.lk .ic{width:14px;height:14px}
.cp{color:var(--ink2)}
.cp:hover{color:var(--ink)}
mark{background:var(--mark);color:inherit;border-radius:2px;padding:0 1px}

/* 목록 보기 '제목만': 펼치지 않은 논문은 등급 · 제목 · 서지 한 줄만 */
[data-view="compact"] .entry{padding:14px 0}
[data-view="compact"] .entry:not(.open) .t-sub,[data-view="compact"] .entry:not(.open) .tags,[data-view="compact"] .entry:not(.open) .abs,[data-view="compact"] .entry:not(.open) .foot{display:none}
[data-view="compact"] .entry:not(.open) h3{font-size:16px}
[data-view="compact"] .entry:not(.open) .meta{margin-top:4px}
[data-view="compact"] .entry:not(.open) .ev{display:flex;flex-wrap:wrap;align-items:center;gap:2px 8px;padding-top:6px}
[data-view="compact"] .entry:not(.open) .ev-grade{margin:0;font-size:14px}
[data-view="compact"] .entry:not(.open) .ev-design{flex-basis:100%;margin:0}
[data-view="compact"] .entry:not(.open) .g-est{display:none}

.nores{padding:64px 0;text-align:center;color:var(--ink2)}
.nores .nr-h{font-size:18px;color:var(--ink);font-weight:600;margin-bottom:4px;text-wrap:balance}
.nr-acts{display:flex;justify-content:center;flex-wrap:wrap;gap:8px;margin-top:20px}
.nr-acts button{min-height:44px;padding:0 16px;border:1px solid var(--line);border-radius:10px;background:var(--surface);color:var(--ink);font-size:15px;font-weight:600;cursor:pointer}
.nr-acts button:hover{background:var(--hover)}
.nr-acts .primary{background:var(--ink);color:var(--bg);border-color:transparent}
.nr-acts .primary:hover{background:color-mix(in srgb,var(--ink) 86%,var(--bg))}
.yearline{margin-top:32px;font-size:13px;color:var(--ink3);font-variant-numeric:tabular-nums}

.totop{position:fixed;right:24px;bottom:calc(24px + env(safe-area-inset-bottom));width:44px;height:44px;display:flex;align-items:center;justify-content:center;border:1px solid var(--line);border-radius:12px;background:var(--surface);color:var(--ink);cursor:pointer;box-shadow:var(--shadow-pop);z-index:30;opacity:0;visibility:hidden;transform:translateY(8px);transition:opacity .2s var(--ease),transform .2s var(--ease),visibility 0s .2s}
.totop.show{opacity:1;visibility:visible;transform:none;transition:opacity .2s var(--ease),transform .2s var(--ease)}
.totop svg{width:18px;height:18px}
.toast{position:fixed;left:50%;bottom:calc(24px + env(safe-area-inset-bottom));z-index:90;max-width:calc(100vw - 32px);padding:10px 16px;border-radius:10px;background:var(--ink);color:var(--bg);font-size:14px;font-weight:500;line-height:1.4;box-shadow:var(--shadow-pop);opacity:0;visibility:hidden;transform:translate(-50%,8px);transition:opacity .2s var(--ease),transform .2s var(--ease),visibility 0s .2s;pointer-events:none}
.toast.show{opacity:1;visibility:visible;transform:translate(-50%,0);transition:opacity .2s var(--ease),transform .2s var(--ease)}

footer{border-top:1px solid var(--line);background:var(--bg2);color:var(--ink2);font-size:14px;line-height:1.65}
footer .wrap{padding-top:40px;padding-bottom:calc(40px + env(safe-area-inset-bottom))}
.about{scroll-margin-top:calc(var(--top) + 16px)}
.about h2{font-size:16px;font-weight:650;color:var(--ink);letter-spacing:-.01em}
.about:focus{outline:none}
.about dl{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:24px 40px;margin-top:16px}
.about+.about{margin-top:36px}
.g-note{margin-top:8px;max-width:60em;text-wrap:pretty}
.key{list-style:none;margin-top:16px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:40px}
.key li{display:grid;grid-template-columns:48px 60px minmax(0,1fr) auto;align-items:start;column-gap:12px;padding:10px 0;border-top:1px solid var(--line2);font-size:14px;line-height:1.45}
.key .meter{margin-top:4px}
.k-name{font-weight:600;color:var(--ink)}
.k-desc{color:var(--ink)}
.k-plain{display:block;margin-top:2px;font-size:13px;color:var(--ink2);line-height:1.5}
.k-n{color:var(--ink2);font-variant-numeric:tabular-nums;text-align:right;min-width:3ch}
.about dt{font-size:14px;font-weight:600;color:var(--ink)}
.about dd{margin-top:4px;text-wrap:pretty}
.about a,.fine a{color:var(--ink)}
.fine{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px 32px;margin-top:32px;padding-top:20px;border-top:1px solid var(--line);font-size:13px;color:var(--ink3)}

@media (max-width:1080px){
  .alayout{grid-template-columns:120px minmax(0,1fr);gap:32px}
  .qnav a{font-size:14px}
  .qa-h{grid-template-columns:minmax(0,1fr) 276px 16px;gap:0 24px}
  .vg-h p{flex-basis:100%}
  .intro{column-gap:40px}
  .key{grid-template-columns:minmax(0,1fr)}
  .about dl{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media (max-width:900px){
  :root{--top:56px}
  .wrap{padding:0 20px}
  /* 상단: 이름·설정 줄은 스크롤로 사라지고 검색 줄만 붙어 있다 */
  .top{top:-96px}
  .top .wrap{grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"brand tools" "tabs tabs" "search search";height:auto;gap:0 8px;padding-top:4px;padding-bottom:8px}
  .brand{grid-area:brand;height:48px;justify-self:start}
  .tools{grid-area:tools;gap:4px}
  .searchrow{grid-area:search;max-width:none;padding-top:8px}
  .tabs{grid-area:tabs;height:44px;gap:0;margin:0 -20px;padding:0 8px;border-bottom:1px solid var(--line)}
  .search{height:44px;font-size:16px}
  .kbd{display:none}
  .seg button{height:40px;min-width:44px;position:relative}
  .seg button::after{content:"";position:absolute;inset:-2px 0}
  .ibtn{width:44px;height:44px}
  .fbtn{display:inline-flex;align-items:center;gap:6px;height:44px;padding:0 14px;border:1px solid var(--line);border-radius:10px;background:var(--surface);cursor:pointer;font-weight:600;font-size:15px;white-space:nowrap}
  .fbtn .badge{min-width:20px;height:20px;border-radius:10px;background:var(--ink);color:var(--bg);font-size:12px;display:inline-flex;align-items:center;justify-content:center;padding:0 6px;font-variant-numeric:tabular-nums}
  .intro{grid-template-columns:minmax(0,1fr);padding-top:24px;padding-bottom:16px;gap:20px}
  .legend{max-width:480px}
  .alayout{display:block;padding-bottom:56px}
  .qnav{position:static;margin:0 -20px 20px;overflow-x:auto;scrollbar-width:none}
  .qnav::-webkit-scrollbar{display:none}
  .qnav ul{flex-direction:row;gap:8px;margin:0;padding:2px 20px;width:max-content}
  .qnav a,.qnav a[aria-current="true"]{min-height:44px;padding:0 12px;gap:6px;border:1px solid var(--line);border-radius:10px;font-size:15px;font-weight:500;background:none;color:var(--ink)}
  .qp{grid-template-columns:112px minmax(0,1fr)}
  .qp-l{grid-column:2}
  .qp-l .lk{min-height:44px}
  .to-q,.qnotes a,.lede a,.stamp a,.caution a{position:relative}
  .to-q::after,.qnotes a::after,.lede a::after,.stamp a::after,.caution a::after{content:"";position:absolute;inset:-15px -6px}
  .usedin{gap:14px}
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
  .sheet-done b{font-weight:inherit;font-variant-numeric:tabular-nums}
  .scrim{display:block;position:fixed;inset:0;z-index:65;background:rgba(10,12,16,.42);opacity:0;visibility:hidden;transition:opacity .25s var(--ease),visibility 0s .25s}
  .scrim.show{opacity:1;visibility:visible;transition:opacity .25s var(--ease)}
  html.sheet-open{overflow:hidden}
  .grp h2{margin-left:0;font-size:14px;color:var(--ink)}
  .opts{flex-direction:row;flex-wrap:wrap;gap:8px;margin-top:8px}
  .opt{width:auto;min-height:44px;padding:8px 12px;border:1px solid var(--line);border-radius:10px}
  .opt[aria-pressed="true"]{box-shadow:inset 0 0 0 1.5px var(--ink);border-color:transparent}
  .entry{grid-template-columns:minmax(0,1fr);padding:20px 0}
  .ev,[data-view="compact"] .entry:not(.open) .ev{display:flex;align-items:center;flex-wrap:wrap;gap:4px 8px;padding:0 0 8px}
  .ev-grade{margin:0;font-size:14px}
  .ev-design,[data-view="compact"] .entry:not(.open) .ev-design{margin:0;font-size:13px;flex-basis:auto}
  .ev-design::before{content:"";display:inline-block;width:1px;height:12px;background:var(--line);margin-right:8px;vertical-align:-1px}
  .entry h3{font-size:17px}
  .entry:not(.open) .t-sub{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden}
  .abs-btn,.ab-lang,.lk{min-height:44px}
  .tag{min-width:44px;text-align:center}
  .tag::after{content:"";position:absolute;left:0;right:0;top:-11px;bottom:-11px}
  .cp span{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
  .cp{min-width:44px;justify-content:center}
  .cp .ic{width:18px;height:18px}
  .links{gap:0 12px}
  .bar h1{font-size:18px}
  .sortsel{height:44px}
  .chip{height:36px}
  .reset,.sharebtn{min-height:36px}
  .totop{right:16px;bottom:calc(16px + env(safe-area-inset-bottom))}
  .toast{bottom:calc(72px + env(safe-area-inset-bottom))}
}
@media (max-width:640px){
  .intro h1{font-size:24px}
  .lede{font-size:15px;margin-top:8px}
  .stamp,.fresh{font-size:13px}
  .legend{display:none}
  .howbar{display:inline}
  .bars{height:34px}
  .bars i{height:calc(var(--f,0)*6.4px)}
  .qp-j{display:none}
  .vg+.vg{margin-top:36px}
  .vg-h h2{font-size:18px}
  .qa-h{grid-template-columns:minmax(0,1fr) 16px;gap:12px 12px;padding:16px 8px;margin:0 -8px}
  .qa-t{grid-column:1}
  .qa-h .chev{grid-column:2;grid-row:1;align-self:start;margin-top:5px}
  .hp{grid-column:1 / -1;grid-row:2}
  .qp{grid-template-columns:minmax(0,1fr);gap:6px 0}
  .qp-ev{display:flex;align-items:center;gap:8px;padding:0}
  .qp-ev .meter{margin:0}
  .qp-l{grid-column:1;margin-bottom:-8px}
  .key li{grid-template-columns:44px 56px minmax(0,1fr) auto;column-gap:10px}
  .gm{font-size:13px;margin-top:4px}
  .gm .corner{width:78px}
  .gm tbody th,.gm tfoot th{font-size:13px;white-space:normal;line-height:1.3}
  .gm th,.gm td{height:52px}
  .gm thead th{font-size:12px;height:auto}
  .gm thead .meter{gap:1px}
  .gm thead .meter i{width:4px;height:8px;border-radius:1px}
  .cellbtn{flex-direction:column;gap:2px;height:52px;min-width:44px}
  .cellbtn .n{font-size:12px;min-width:0;text-align:center;line-height:1}
  .rowbtn{flex-direction:row;height:52px;margin-left:-6px;padding:0 6px;white-space:normal;text-align:left;line-height:1.3;font-size:13px}
  .h-full{display:none}
  .h-short{display:inline}
  .gm .tot{display:none}
  .dot{width:calc(6px + 16px * var(--d));height:calc(6px + 16px * var(--d))}
  .lgi i{width:calc(6px + 16px * var(--d));height:calc(6px + 16px * var(--d))}
  /* 첫 줄: 편수 + 정렬, 둘째 줄: 언어 · 보기 */
  .bartools{display:contents}
  .sortwrap{order:1;margin-left:auto}
  .sortwrap label{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
  .bartools .seg{order:2}
  .bartools .seg:first-child{margin-right:auto}
  .bar::after{content:"";order:1;flex-basis:100%;height:0;margin-top:-8px}
  .bar{padding-bottom:8px}
  .sortsel{height:44px}
  .sharebtn{margin-left:0}
  .det{grid-template-columns:minmax(0,1fr);gap:0}
  .det dt{margin-top:8px;font-size:12px}
  .det dt:first-child{margin-top:0}
  .about dl{grid-template-columns:minmax(0,1fr);gap:16px}
  .fine{flex-direction:column}
}
/* 아주 좁은 화면: 표만 좌우로 넓혀 칸이 손가락 크기(44px)를 지키게 한다 */
@media (max-width:374px){
  .mapcard .gm{width:calc(100% + 28px);margin-left:-14px;margin-right:-14px}
}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{transition-duration:0s!important;animation-duration:0s!important}
}
@media (forced-colors:active){
  .meter i,.dot,.bars i,.lg-bars i,.lgi i{forced-color-adjust:none}
  .cellbtn[aria-pressed="true"],.opt[aria-pressed="true"],.seg button[aria-pressed="true"]{outline:2px solid Highlight;outline-offset:-2px}
}
@media print{
  :root,[data-theme="dark"]{--bg:#fff;--bg2:#fff;--surface:#fff;--raised:#f0f2f5;--ink:#000;--ink2:#333;--ink3:#555;--accent:#000;--line:#bbb;--line2:#ddd;
    --g1:#0f4a96;--g2:#1b64be;--g3:#2f80e4;--g4:#5fa3ee;--g5:#8fbff3;--gnone:#c6ccd5;--track:#e3e7ec;--r4:#3d86e0;--r5:#4a8fe3;--rnone:#858d9b}
  *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
  body{font-size:11pt}
  .top{position:static;border:0}
  .top .wrap{display:block;height:auto;padding:0 0 8pt}
  .searchrow,.tools,.side,.scrim,.skip,.totop,.toast,.bartools,.chips .reset,.sharebtn,.chip .ic,.abs-btn,.ab-lang,.cp,.mapcard,.nores,.qnav,.tabs,.fresh,.toans,.to-paper{display:none!important}
  .wrap{max-width:none;padding:0}
  .alayout{display:block}
  .qa,.qp{break-inside:avoid}
  .layout{display:block;padding:0}
  .entry{grid-template-columns:96pt minmax(0,1fr);padding:10pt 0;break-inside:avoid}
  .entry .abs p{display:block!important;-webkit-line-clamp:unset!important;overflow:visible!important}
  .entry .sec{display:block}
  .entry .det{display:grid!important}
  .abs,.entry h3,.det{max-width:none}
  .lk[href]::after{content:" " attr(href);font-weight:400;word-break:break-all}
  .lk .ic{display:none}
  .links{display:block;margin:0}
  .lk{display:block;min-height:0;font-size:9pt;color:#333}
  footer{background:none}
  .about dl{grid-template-columns:repeat(2,minmax(0,1fr));gap:8pt 20pt}
}
</style>
</head>
<body>
__SPRITE__
<a class="skip" href="#main">본문으로 건너뛰기</a>
<header class="top">
  <div class="wrap">
    <a class="brand" href="./" aria-label="사우나 사이언스 허브 처음으로"><svg viewBox="0 0 22 22" aria-hidden="true"><path d="M1 18.5h20" stroke="currentColor" stroke-width="1.5"/><rect x="2" y="3" width="4" height="14" rx="1" fill="var(--g1)"/><rect x="7" y="7" width="4" height="10" rx="1" fill="var(--g2)"/><rect x="13" y="11" width="4" height="6" rx="1" fill="var(--g4)"/></svg>사우나 사이언스 허브</a>
    <nav class="tabs" aria-label="화면">
      <a href="./" id="tabA" data-to="answers">질문별 답</a><a href="?view=papers" id="tabP" data-to="papers">논문 <span class="tn">__TOTAL__</span></a>
    </nav>
    <div class="searchrow">
      <div class="searchbox">
        <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="m13 13 4 4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
        <input id="search" class="search" type="search" placeholder="혈압, 수면, 근육통" aria-label="질문과 논문 검색" autocomplete="off" enterkeyhint="search">
        <span class="kbd" aria-hidden="true">/</span>
      </div>
      <button type="button" class="fbtn" id="fbtn" aria-expanded="false" aria-controls="side">필터<span class="badge" id="fbadge" hidden></span></button>
    </div>
    <div class="tools">
      <button type="button" class="ibtn" id="dark" aria-pressed="false" aria-label="다크 모드로 바꾸기" title="다크 모드로 바꾸기"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="5.6" fill="none" stroke="currentColor" stroke-width="1.3"/><path d="M8 2.4a5.6 5.6 0 0 1 0 11.2Z" fill="currentColor"/></svg></button>
    </div>
  </div>
</header>

<main id="main" tabindex="-1">
<div class="view-a" id="answers">
  <div class="wrap intro">
    <div>
      <h1>사우나, 정말 몸에 좋을까?</h1>
      <p class="lede">궁금한 것 __NQ__가지를 논문으로 답했습니다. 막대 하나가 논문 한 편이고, 높을수록 믿을 만한 연구 설계입니다. <a class="howbar" href="#grades">막대 읽는 법</a></p>
      <p class="stamp"><time datetime="__REVIEWED__">__REVIEWED_KO__</time>에 논문 __NREV__편의 초록을 읽고 정리 · <a href="#how">정리한 방법</a></p>
      __FRESH__
      <p class="caution">__CAUTION__ <a href="#v-care">조심할 점 보기</a></p>
    </div>
    <figure class="legend" aria-label="근거 그림 읽는 법. 막대 높이는 연구 설계 등급입니다. 1등급이 가장 높고 5등급이 가장 낮습니다.">
      <div class="lg-bars" aria-hidden="true">
        <span><em><i class="g1 f5"></i></em>무작위 시험<br>메타분석</span><span><em><i class="g2 f4"></i></em>체계적<br>고찰</span><span><em><i class="g3 f3"></i></em>추적<br>조사</span><span><em><i class="g4 f2"></i></em>리뷰<br>관찰</span><span><em><i class="g5 f1"></i></em>사례<br>의견</span><span><em><i class="gnone f0"></i></em>유형<br>미표기</span>
      </div>
      <figcaption>테두리만 있는 막대는 설계를 추정해 한 단계 낮춘 논문입니다. <a href="#grades">등급 기준</a></figcaption>
    </figure>
  </div>
  <div class="wrap alayout">
    <nav class="qnav" id="qnav" aria-label="결론별로 보기">__QNAV__</nav>
    <div class="qlist" id="qlist">
      <p class="qfind" id="qfind" role="status" hidden></p>
__QA__
    </div>
  </div>
</div>

<div class="view-p" id="papers">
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

  <section class="results" id="list" tabindex="-1" aria-labelledby="h-list">
    <div class="bar">
      <h1 id="h-list">논문</h1>
      <p class="count" aria-live="polite"><b id="shown">__TOTAL__</b>편<span id="ofTotal" hidden> / 전체 __TOTAL__편</span></p>
      <div class="bartools">
        <div class="seg" role="group" aria-label="제목·초록 언어">
          <button type="button" id="langKo" aria-pressed="true">한국어</button><button type="button" id="langEn" aria-pressed="false">원문</button>
        </div>
        <div class="seg" role="group" aria-label="목록 보기">
          <button type="button" id="viewFull" aria-pressed="true">요약</button><button type="button" id="viewCompact" aria-pressed="false">제목만</button>
        </div>
        <div class="sortwrap"><label for="sort">정렬</label>
          <select class="sortsel" id="sort">
            <option value="latest">최신순</option>
            <option value="evidence">근거 등급순</option>
            <option value="clinical">임상시험 우선</option>
          </select>
        </div>
      </div>
    </div>
    <p class="toans" id="toans" hidden></p>
    <details class="mapcard" id="mapcard">
      <summary><span class="maph"><h2 id="h-map">주제와 등급으로 한눈에 보기</h2>__ICON_CHEV__</span></summary>
      <table class="gm" id="gm">
        <caption class="sr">주제와 근거 등급별 논문 수. 여러 주제에 걸친 논문은 주제마다 셉니다. 칸을 누르면 그 조합의 논문만 보이고, 화살표 키로 칸 사이를 옮길 수 있습니다.</caption>
        __MAP__
      </table>
      <p class="mapfoot"><span>칸을 누르면 그 논문만 봅니다. 여러 주제에 걸친 논문은 주제마다 셉니다.</span><span class="lgsize" aria-hidden="true">__MAP_LEGEND__</span></p>
    </details>
    <div class="chips" id="chips" hidden><span id="chipList" style="display:contents"></span><button type="button" class="reset" id="reset">모두 지우기</button><button type="button" class="sharebtn" id="share">__ICON_LINK__이 조건 링크 복사</button></div>
    <div class="grid" id="grid">
__CARDS__
    </div>
    <div class="nores" id="nores" hidden>
      <p class="nr-h" id="nrH">조건에 맞는 논문이 없습니다</p>
      <p id="nrP">검색어를 줄이거나 등급·주제·설계 조건을 풀어 보세요.</p>
      <div class="nr-acts"><button type="button" class="primary" id="nrA"></button><button type="button" id="nrB"></button></div>
    </div>
__NODATA__
__YEARLINE__
  </section>
</div>
</div>
</main>

<button type="button" class="totop" id="totop" aria-label="맨 위로"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 16V4M5 9l5-5 5 5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
<div class="toast" id="toast" role="status" aria-live="polite"></div>

<footer>
  <div class="wrap">
    <section class="about" id="how" tabindex="-1" aria-labelledby="h-how">
      <h2 id="h-how">정리한 방법</h2>
      <dl>
        <div class="ans-only"><dt>질문별 답</dt><dd>논문 __NREV__편의 초록을 AI로 읽고 정리한 글입니다. 논문 전문은 읽지 않았고 의학 전문가의 검토도 받지 않았습니다. 답에 나온 수치가 초록에 있는지는 자동으로 대조합니다.</dd></div>
        <div class="ans-only"><dt>논문 고르기</dt><dd>질문에 직접 답하는 결과가 초록에 있는 논문만 넣었습니다. __NREV__편 가운데 __NUSED__편을 답에 썼습니다. __NASIDE__편은 찜질 패드처럼 사우나 연구가 아니거나 사우나의 몫을 알 수 없어 뺐고, __NREST__편은 초록이 없거나 맞는 질문이 없어 논문 목록에만 있습니다. 방향은 저자가 초록에 쓴 결과를 따릅니다.</dd></div>
        <div><dt>빠진 연구가 있습니다</dt><dd>최근 논문 __TOTAL__편만 모으기 때문에 오래된 연구는 들어 있지 않습니다. 유명한 연구가 보이지 않을 수 있습니다.</dd></div>
        <div><dt>논문 목록</dt><dd><a href="https://pubmed.ncbi.nlm.nih.gov/" target="_blank" rel="noopener">PubMed</a>(미국 국립의학도서관)에서 매일 한 번 가져옵니다. 마지막 수집은 <time datetime="__UPDATED__">__UPDATED_KO__</time>입니다. 새 논문은 답을 다시 정리할 때까지 목록에만 실립니다.</dd></div>
        <div><dt>번역과 주제</dt><dd>제목과 초록은 기계 번역이라 틀린 곳이 있을 수 있습니다. 주제는 초록에 나온 단어로 자동 분류합니다.</dd></div>
        <div><dt>의학적 조언이 아닙니다</dt><dd>정보 제공이 목적입니다. 지병이 있거나 약을 먹고 있다면 의사와 상의하세요.</dd></div>
      </dl>
    </section>
    <section class="about grades" id="grades" tabindex="-1" aria-labelledby="h-key">
      <h2 id="h-key">등급 기준</h2>
      <p class="g-note">PubMed가 붙인 출판 유형을 그대로 1~5등급에 맞춥니다. 유형이 아직 없으면 제목과 초록의 단어로 추정해 한 단계 낮추고, 단서가 없으면 등급을 매기지 않습니다. 등급은 연구 설계만 본 것이라 효과의 크기나 결론이 옳은지를 뜻하지 않습니다.</p>
      <ul class="key">__KEY__</ul>
    </section>
    <div class="fine">
      <p>사우나 사이언스 허브</p>
      <p><a href="__REPO__" target="_blank" rel="noopener">소스 코드 (GitHub)</a></p>
    </div>
  </div>
</footer>

<script>
(function() {
  var root = document.documentElement;
  function $(id){ return document.getElementById(id); }
  function qsa(sel, el){ return Array.prototype.slice.call((el || document).querySelectorAll(sel)); }
  var grid = $('grid');
  var cards = qsa('.entry', grid), TOTAL = cards.length;
  var search = $('search'), listEl = $('list');
  var nores = $('nores'), nrH = $('nrH'), nrP = $('nrP'), nrA = $('nrA'), nrB = $('nrB');
  var shownEl = $('shown'), ofTotal = $('ofTotal'), sortSel = $('sort'), yearline = $('yearline');
  var chips = $('chips'), chipList = $('chipList'), fbadge = $('fbadge'), sheetN = $('sheetN');
  var qas = qsa('.qa'), qfind = $('qfind'), toans = $('toans'), tabA = $('tabA'), tabP = $('tabP');
  var state = { cat:'all', grp:'all', grade:'all', nw:false };
  function tab(){ return root.getAttribute('data-tab'); }
  var GRADE_NAME = {'1':'1등급','2':'2등급','3':'3등급','4':'4등급','5':'5등급','none':'등급 미상'};
  var TITLE = document.title;
  var reduceMQ = window.matchMedia ? matchMedia('(prefers-reduced-motion: reduce)') : null;
  function smooth(){ return (reduceMQ && reduceMQ.matches) ? 'auto' : 'smooth'; }
  function norm(s){ return (s||'').toLowerCase(); }
  function toInt(v){ var n=parseInt(v,10); return isNaN(n)?0:n; }
  function store(k, v){ try { localStorage.setItem(k, v); } catch(e){} }
  function headerH(){ return toInt(getComputedStyle(root).getPropertyValue('--top')) || 64; }

  // 검색 색인: 제목(한/영)·서지·초록·설계 이름 + 숨은 전체 저자명 — 한 번만 만든다
  cards.forEach(function(c){
    var cats; try { cats = JSON.parse(c.getAttribute('data-cats')||'[]'); } catch(e){ cats = []; }
    c._cats = cats;
    c._grp = c.getAttribute('data-group');
    c._grade = c.getAttribute('data-grade');
    c._year = toInt(c.getAttribute('data-year'));
    c._idx = toInt(c.getAttribute('data-idx'));
    c._rank = c._grade==='none' ? 6 : toInt(c.getAttribute('data-rank'));   // 등급 미상은 5등급 뒤로
    c._clin = toInt(c.getAttribute('data-clinical'));
    c._new = c.hasAttribute('data-new');
    var t = '';
    qsa('h3, .meta, .abs, .ev-design, .d-au, .d-src', c).forEach(function(n){ t += ' ' + n.textContent; });
    c._text = norm(t + ' ' + (c.getAttribute('data-authors')||''));
  });

  // 질문 색인: 질문·답·근거 논문 한 줄 + 숨은 낱말(고혈압, 다이어트처럼 다르게 부르는 말)
  qas.forEach(function(q){ q._text = norm(q.textContent + ' ' + (q.getAttribute('data-keys')||'')); q._head = norm(q.querySelector('.qa-t').textContent); q._q = norm(q.querySelector('h3').textContent + ' ' + (q.getAttribute('data-keys')||'')); });

  var optGrade = qsa('#gradeFilters .opt'), optCat = qsa('#catFilters .opt'), optGrp = qsa('#evFilters .opt');
  var allTags = qsa('.tag', grid);
  function labelOf(list, attr, v){
    for(var i=0;i<list.length;i++){ if(list[i].getAttribute(attr)===v) return list[i].querySelector('.o-name').textContent; }
    return v;
  }

  // 정렬: 순서가 바뀔 때만 DOM 을 다시 놓는다(걸러 낼 때는 hidden 만 바꾼다)
  var sortedMode = null;
  function byYear(a,b){ return b._year-a._year || a._idx-b._idx; }
  function ensureOrder(mode){
    if(sortedMode===mode) return;
    var all = cards.slice().sort(function(a,b){
      if(mode==='evidence') return a._rank-b._rank || byYear(a,b);
      if(mode==='clinical') return b._clin-a._clin || byYear(a,b);
      return byYear(a,b);
    });
    var frag = document.createDocumentFragment();
    all.forEach(function(c){ frag.appendChild(c); });
    grid.appendChild(frag);
    cards = all;
    sortedMode = mode;
  }

  function facet(list, attr, counts){
    list.forEach(function(b){
      var k = counts[b.getAttribute(attr)] || 0, el = b.querySelector('.cnt');
      if(el.textContent !== String(k)) el.textContent = k;
      b.classList.toggle('zero', k===0);
    });
  }

  var lastCat = null;
  function apply() {
    var raw = search.value.trim();
    var tk = norm(raw).split(/\s+/).filter(Boolean);   // 띄어 쓴 낱말은 모두 들어 있어야 한다
    var fc = { grade:{all:0}, cat:{all:0}, grp:{all:0} }, n = 0;
    cards.forEach(function(c){
      var q = !state.nw || c._new;
      for(var i=0;i<tk.length;i++){ if(c._text.indexOf(tk[i])===-1){ q = false; break; } }
      var a = state.cat==='all' || c._cats.indexOf(state.cat)!==-1;
      var g = state.grp==='all' || c._grp===state.grp;
      var r = state.grade==='all' || c._grade===state.grade;
      // 필터 옆 숫자: 다른 조건은 그대로 두고 이 항목을 골랐을 때 남는 논문 수
      if(q&&a&&g){ fc.grade.all++; fc.grade[c._grade] = (fc.grade[c._grade]||0)+1; }
      if(q&&r&&g){ fc.cat.all++; c._cats.forEach(function(x){ fc.cat[x] = (fc.cat[x]||0)+1; }); }
      if(q&&a&&r){ fc.grp.all++; fc.grp[c._grp] = (fc.grp[c._grp]||0)+1; }
      c._on = q&&a&&g&&r;
      if(c._on) n++;
    });
    ensureOrder(sortSel.value);
    var re = null;
    if(tk.length){
      re = new RegExp(tk.slice().sort(function(x,y){ return y.length-x.length; }).map(function(s){ return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }).join('|'), 'gi');
    }
    cards.forEach(function(c){
      if(c.hidden === c._on) c.hidden = !c._on;
      clearHL(c);
      if(c._on && re) highlight(c, re);
    });
    shownEl.textContent = n;
    sheetN.textContent = n;
    ofTotal.hidden = n===TOTAL;
    if(yearline) yearline.hidden = n===0;
    facet(optGrade, 'data-grade', fc.grade);
    facet(optCat, 'data-cat', fc.cat);
    facet(optGrp, 'data-group', fc.grp);
    if(lastCat !== state.cat){
      allTags.forEach(function(t){
        if(t.getAttribute('data-cat')===state.cat) t.setAttribute('aria-pressed','true'); else t.removeAttribute('aria-pressed');
      });
      lastCat = state.cat;
    }
    var nf = (state.cat!=='all'?1:0) + (state.grp!=='all'?1:0) + (state.grade!=='all'?1:0) + (state.nw?1:0);
    fbadge.hidden = !nf; fbadge.textContent = nf || '';
    renderEmpty(n, raw, nf);
    renderChips(raw);
    renderAnswers(raw, tk, n);
    syncMap();
    syncURL(raw);
  }

  // 같은 검색어를 질문에도 적용한다. 질문 → 답 → 근거 논문 설명 순으로 찾아 먼저 맞은 단계만 보여 준다
  function renderAnswers(raw, tk, papersN){
    function hits(key){ return qas.filter(function(q){ return tk.every(function(t){ return q[key].indexOf(t)!==-1; }); }); }
    var on = hits('_q');
    if(!on.length) on = hits('_head');
    if(!on.length) on = hits('_text');
    if(tk.length) root.setAttribute('data-q', ''); else root.removeAttribute('data-q');
    qas.forEach(function(q){ q.hidden = on.indexOf(q)===-1; });
    qsa('.vg').forEach(function(v){ v.hidden = !v.querySelector('.qa:not([hidden])'); });
    qnav.hidden = !!tk.length;
    qfind.hidden = !tk.length;
    if(tk.length){
      qfind.textContent = '';
      var b = document.createElement('b'); b.textContent = '“' + raw + '”';
      qfind.appendChild(b);
      qfind.appendChild(document.createTextNode(on.length ? ' 관련 답 ' + on.length + '개. ' : '에 맞는 답은 아직 없습니다. '));
      if(papersN){
        var a = document.createElement('a'); a.href = '?q=' + encodeURIComponent(raw); a.setAttribute('data-to', 'papers');
        a.textContent = '논문 목록에서 ' + papersN + '편 보기';
        qfind.appendChild(a);
      } else if(!on.length) qfind.appendChild(document.createTextNode('논문 목록에도 없습니다. 낱말을 바꿔 보세요.'));
    }
    toans.hidden = !(tk.length && on.length);
    if(!toans.hidden){
      toans.innerHTML = '<a href="./" data-to="answers"></a>';
      toans.firstChild.textContent = '이 검색어로 정리한 답 ' + on.length + '개 보기';
    }
  }

  // 결과가 없을 때: 무엇 때문에 없는지에 맞춰 풀 방법을 제안한다
  var emptyMode = '';
  function renderEmpty(n, raw, nf){
    if(!TOTAL){ return; }
    nores.hidden = n!==0;
    if(n!==0) return;
    if(raw && nf){
      emptyMode = 'both';
      nrH.textContent = '“' + raw + '”에 맞는 논문이 이 조건에는 없습니다';
      nrP.textContent = '등급·주제·설계 조건을 풀면 검색 결과가 나올 수 있습니다.';
      nrA.textContent = '필터만 풀기'; nrB.textContent = '모두 지우기'; nrB.hidden = false;
    } else if(raw){
      emptyMode = 'q';
      nrH.textContent = '“' + raw + '”에 맞는 논문이 없습니다';
      nrP.textContent = '낱말을 줄이거나 바꿔 보세요. 영어 원문도 함께 찾습니다(예: 혈압, blood pressure).';
      nrA.textContent = '검색어 지우기'; nrB.hidden = true;
    } else {
      emptyMode = 'f';
      nrH.textContent = '이 조건에 맞는 논문이 없습니다';
      nrP.textContent = '등급·주제·설계 조건 가운데 하나를 풀어 보세요.';
      nrA.textContent = '필터 초기화'; nrB.hidden = true;
    }
  }
  nrA.addEventListener('click', function(){
    if(emptyMode==='both'){ setCat('all'); setGroup('all'); setGrade('all'); state.nw=false; apply(); }
    else resetAll();
    search.focus({preventScroll:true});
  });
  nrB.addEventListener('click', function(){ resetAll(); search.focus({preventScroll:true}); });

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
  function renderChips(raw){
    chipList.textContent = '';
    if(raw) chip('“' + raw + '”', function(){ search.value=''; });
    if(state.nw) chip('새 논문', function(){ state.nw=false; });
    if(state.grade!=='all') chip(GRADE_NAME[state.grade], function(){ setGrade('all'); });
    if(state.cat!=='all') chip(state.cat, function(){ setCat('all'); });
    if(state.grp!=='all') chip(labelOf(optGrp, 'data-group', state.grp), function(){ setGroup('all'); });
    chips.hidden = !chipList.childNodes.length;
  }

  // 현재 필터/검색을 URL 쿼리에 반영 (공유용). 펼쳐 둔 논문의 #p-… 는 그 논문이 보이는 동안만 남긴다
  function queryString(raw){
    var p = new URLSearchParams();
    if(raw) p.set('q', raw);
    if(state.cat!=='all') p.set('cat', state.cat);
    if(state.grp!=='all') p.set('grp', state.grp);
    if(state.grade!=='all') p.set('grade', state.grade);
    if(state.nw) p.set('new', '1');
    if(sortSel.value!=='latest') p.set('sort', sortSel.value);
    var s = p.toString();
    return s ? '?' + s : '?view=papers';
  }
  function syncURL(raw){
    try {
      var h = location.hash;
      if(tab()==='answers'){ history.replaceState(history.state, '', location.pathname + h); return; }
      if(h){ var el = document.getElementById(h.slice(1)); if(el && el.classList.contains('entry') && (el.hidden || !el.classList.contains('open'))) h = ''; }
      history.replaceState(history.state, '', location.pathname + queryString(raw) + h);
    } catch(e){}
  }
  function setHash(id){
    try { history.replaceState(history.state, '', location.pathname + location.search + (id ? '#' + id : '')); } catch(e){}
  }

  // 검색어 강조: 텍스트 노드만 감싼다(마크업·엔티티를 건드리지 않음)
  function highlight(card, re){
    qsa('.t-link, .abs p', card).forEach(function(node){
      var walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT, null);
      var texts = [], t;
      while((t = walker.nextNode())) texts.push(t);
      texts.forEach(function(tn){
        var s = tn.nodeValue, m;
        re.lastIndex = 0; m = re.exec(s);
        if(!m) return;
        var frag = document.createDocumentFragment(), last = 0;
        while(m){
          if(!m[0].length){ re.lastIndex++; m = re.exec(s); continue; }
          frag.appendChild(document.createTextNode(s.slice(last, m.index)));
          var mk = document.createElement('mark'); mk.textContent = m[0]; frag.appendChild(mk);
          last = m.index + m[0].length; m = re.exec(s);
        }
        frag.appendChild(document.createTextNode(s.slice(last)));
        tn.parentNode.replaceChild(frag, tn);
      });
    });
    card._hl = true;
  }
  function clearHL(card){
    if(!card._hl) return;
    qsa('mark', card).forEach(function(m){
      var p=m.parentNode; if(!p) return;
      p.replaceChild(document.createTextNode(m.textContent), m); p.normalize();
    });
    card._hl = false;
  }

  var timer;
  // 검색을 시작하면 결과 목록이 화면에 보이도록 내려 준다(개요가 화면을 차지하고 있을 때만)
  var wasEmpty = !search.value;
  function revealList(){
    var el = tab()==='answers' ? $('qlist') : listEl, y = el.getBoundingClientRect().top;
    if(y > window.innerHeight * 0.5 || y < 0) el.scrollIntoView({behavior: smooth(), block:'start'});
  }
  search.addEventListener('input', function(){
    clearTimeout(timer);
    timer = setTimeout(function(){ apply(); if(wasEmpty && search.value.trim()) revealList(); wasEmpty = !search.value.trim(); }, 120);
  });
  // Enter: 답이 없는 검색어면 논문 목록으로 넘어간다
  search.addEventListener('keydown', function(e){
    if(e.key!=='Enter' || e.isComposing) return;
    clearTimeout(timer); apply();
    if(tab()==='answers' && search.value.trim() && !qas.some(function(q){ return !q.hidden; })) go('papers');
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

  function press(list, val, attr){
    list.forEach(function(x){ x.setAttribute('aria-pressed', x.getAttribute(attr)===val ? 'true' : 'false'); });
  }
  function setCat(v){ state.cat=v; press(optCat, v, 'data-cat'); }
  function setGroup(v){ state.grp=v; press(optGrp, v, 'data-group'); }
  function setGrade(v){ state.grade=v; press(optGrade, v, 'data-grade'); }
  function bind(list, attr, setter){
    list.forEach(function(b){
      b.addEventListener('click', function(){ setter(b.getAttribute(attr)); apply(); });
    });
  }
  bind(optCat, 'data-cat', setCat);
  bind(optGrp, 'data-group', setGroup);
  bind(optGrade, 'data-grade', setGrade);

  // 근거 지도: 칸 = 주제 + 등급, 주제 이름 = 그 주제 전체, 아래 합계 = 그 등급 전체 (같은 곳을 다시 누르면 해제)
  var gm = $('gm');
  var cells = qsa('.cellbtn', gm);
  var mapRows = qsa('tbody tr, tfoot tr', gm).map(function(tr){
    return qsa('th, td', tr).map(function(td){ return td.querySelector('.cellbtn'); });
  });
  cells.forEach(function(b, i){
    b.tabIndex = i===0 ? 0 : -1;   // 표 전체가 Tab 한 번, 안에서는 화살표 키로 옮긴다
    b.addEventListener('click', function(){
      if(b.getAttribute('aria-pressed')==='true'){ setCat('all'); setGrade('all'); }
      else { setCat(b.getAttribute('data-cat')); setGrade(b.getAttribute('data-grade')); setGroup('all'); }
      apply();
      listEl.scrollIntoView({behavior: smooth(), block:'start'});
    });
  });
  function roving(b){ cells.forEach(function(x){ x.tabIndex = -1; }); b.tabIndex = 0; }
  gm.addEventListener('focusin', function(e){
    var b = e.target.closest ? e.target.closest('.cellbtn') : null;
    if(b) roving(b);
  });
  gm.addEventListener('keydown', function(e){
    var b = e.target.closest ? e.target.closest('.cellbtn') : null;
    if(!b) return;
    var dr = 0, dc = 0;
    if(e.key==='ArrowRight') dc = 1; else if(e.key==='ArrowLeft') dc = -1;
    else if(e.key==='ArrowDown') dr = 1; else if(e.key==='ArrowUp') dr = -1; else return;
    var r = -1, c = -1;
    mapRows.forEach(function(row, i){ var j = row.indexOf(b); if(j!==-1){ r = i; c = j; } });
    if(r===-1) return;
    e.preventDefault();
    var rr = r+dr, cc = c+dc;
    while(rr>=0 && rr<mapRows.length && cc>=0 && cc<mapRows[rr].length){
      if(mapRows[rr][cc]){ roving(mapRows[rr][cc]); mapRows[rr][cc].focus(); return; }
      rr += dr; cc += dc;
    }
  });
  function syncMap(){
    cells.forEach(function(b){
      var on = b.getAttribute('data-cat')===state.cat && b.getAttribute('data-grade')===state.grade && state.grp==='all'
               && !(state.cat==='all' && state.grade==='all');
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  function resetAll(){
    setCat('all'); setGroup('all'); setGrade('all'); state.nw=false; search.value='';
    apply();
  }
  $('reset').addEventListener('click', function(){ resetAll(); search.focus({preventScroll:true}); });
  $('sheetReset').addEventListener('click', resetAll);

  // 알림(복사 완료 등)
  var toastEl = $('toast'), toastT;
  function toast(msg){
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    clearTimeout(toastT);
    toastT = setTimeout(function(){ toastEl.classList.remove('show'); }, 2200);
  }
  function copy(text, okMsg){
    function fallback(){
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', '');
      ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
      document.body.appendChild(ta); ta.select();
      var ok = false; try { ok = document.execCommand('copy'); } catch(e){}
      document.body.removeChild(ta);
      toast(ok ? okMsg : '복사하지 못했습니다. 주소창의 주소를 복사해 주세요.');
    }
    if(navigator.clipboard && window.isSecureContext){
      navigator.clipboard.writeText(text).then(function(){ toast(okMsg); }, fallback);
    } else fallback();
  }
  function baseURL(){ return location.href.split('#')[0].split('?')[0]; }
  $('share').addEventListener('click', function(){
    copy(baseURL() + queryString(search.value.trim()), '이 조건의 링크를 복사했습니다');
  });

  // 모바일: 아래에서 올라오는 필터 시트
  var side = $('side'), fbtn = $('fbtn'), scrim = $('scrim');
  function sheet(open, back){
    side.classList.toggle('open', open);
    scrim.classList.toggle('show', open);
    root.classList.toggle('sheet-open', open);
    fbtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    if(open){ side.setAttribute('role','dialog'); side.setAttribute('aria-modal','true'); setTimeout(function(){ var f = side.querySelector('[aria-pressed="true"]'); if(f) f.focus({preventScroll:true}); }, 50); }
    else { side.removeAttribute('role'); side.removeAttribute('aria-modal'); if(back) fbtn.focus(); }
  }
  fbtn.addEventListener('click', function(){ sheet(!side.classList.contains('open'), false); });
  $('sheetClose').addEventListener('click', function(){ sheet(false, true); });
  $('sheetDone').addEventListener('click', function(){
    sheet(false, true);
    listEl.scrollIntoView({behavior: smooth(), block:'start'});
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
  // 화면이 넓어지면 시트 상태를 푼다(필터가 옆 열로 돌아간다)
  if(window.matchMedia){
    var wide = matchMedia('(min-width:901px)');
    var onWide = function(){ if(wide.matches && side.classList.contains('open')) sheet(false, false); };
    if(wide.addEventListener) wide.addEventListener('change', onWide); else if(wide.addListener) wide.addListener(onWide);
  }

  // 공유 링크 복원: URL 쿼리에서 필터/검색/정렬 적용
  function has(list, attr, v){ for(var i=0;i<list.length;i++){ if(list[i].getAttribute(attr)===v) return true; } return false; }
  function fromURL(){
    try {
      var u = new URLSearchParams(location.search), v;
      search.value = u.get('q') || '';
      v = u.get('cat'); setCat(v && has(optCat, 'data-cat', v) ? v : 'all');
      v = u.get('grp'); setGroup(v && has(optGrp, 'data-group', v) ? v : 'all');
      v = u.get('grade'); setGrade(v && has(optGrade, 'data-grade', v) ? v : 'all');
      v = u.get('sort'); sortSel.value = v && sortSel.querySelector('option[value="'+CSS.escape(v)+'"]') ? v : 'latest';
      state.nw = u.get('new')==='1' && cards.some(function(c){ return c._new; });
    } catch(e){}
  }

  // 화면이 바뀌어도(언어·보기 전환) 읽던 논문이 제자리에 있도록 붙잡아 둔다
  function firstInView(){
    var top = headerH() + 8;
    for(var i=0;i<cards.length;i++){
      if(cards[i].hidden) continue;
      var r = cards[i].getBoundingClientRect();
      if(r.bottom > top) return r.top < window.innerHeight ? cards[i] : null;
    }
    return null;
  }
  function keepPlace(fn){
    var a = firstInView(), y = a ? a.getBoundingClientRect().top : 0;
    fn();
    if(a){ var d = a.getBoundingClientRect().top - y; if(d) window.scrollBy(0, d); }
  }

  // 언어 (한국어 <-> 원문)
  var langKo = $('langKo'), langEn = $('langEn');
  function langLabel(showingKo){ return showingKo ? '원문 초록 보기' : '한국어 번역 보기'; }
  function setLang(l, save){
    root.setAttribute('data-lang', l);
    langKo.setAttribute('aria-pressed', l==='ko' ? 'true' : 'false');
    langEn.setAttribute('aria-pressed', l==='en' ? 'true' : 'false');
    cards.forEach(function(c){ c.classList.remove('alt'); });
    qsa('.ab-lang', grid).forEach(function(b){ b.textContent = langLabel(l==='ko'); });
    if(save) store('ssh-lang', l);
  }
  setLang(root.getAttribute('data-lang')==='en' ? 'en' : 'ko', false);
  langKo.addEventListener('click', function(){ keepPlace(function(){ setLang('ko', true); }); });
  langEn.addEventListener('click', function(){ keepPlace(function(){ setLang('en', true); }); });

  // 목록 보기 (요약 <-> 제목만)
  var viewFull = $('viewFull'), viewCompact = $('viewCompact');
  function setView(v, save){
    root.setAttribute('data-view', v);
    viewFull.setAttribute('aria-pressed', v==='full' ? 'true' : 'false');
    viewCompact.setAttribute('aria-pressed', v==='compact' ? 'true' : 'false');
    if(save) store('ssh-view', v);
  }
  setView(root.getAttribute('data-view')==='compact' ? 'compact' : 'full', false);
  viewFull.addEventListener('click', function(){ keepPlace(function(){ setView('full', true); }); });
  viewCompact.addEventListener('click', function(){ keepPlace(function(){ setView('compact', true); }); });

  // 다크모드 (기본값은 시스템 설정, 누르면 저장)
  var btn = $('dark');
  function setDark(on, save){
    root.setAttribute('data-theme', on?'dark':'light');
    var lbl = on ? '라이트 모드로 바꾸기' : '다크 모드로 바꾸기';
    btn.setAttribute('aria-label', lbl); btn.title = lbl;
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    if(save) store('ssh-theme', on?'dark':'light');
  }
  setDark(root.getAttribute('data-theme')==='dark', false);
  btn.addEventListener('click', function(){ setDark(root.getAttribute('data-theme')!=='dark', true); });

  // 맨 위로
  var top = $('totop');
  var ticking = false;
  window.addEventListener('scroll', function(){
    if(ticking) return; ticking = true;
    requestAnimationFrame(function(){ top.classList.toggle('show', window.scrollY>800); spy(); ticking = false; });
  }, {passive:true});
  top.addEventListener('click', function(){
    window.scrollTo({top:0, behavior: smooth()});
    search.focus({preventScroll:true});
  });

  // 논문 펼치기: 제목이나 '자세히'를 누르면 초록 전체와 서지 정보가 열리고, 주소에 #p-<PMID> 가 남는다
  function setOpen(c, open){
    c.classList.toggle('open', open);
    var det = c.querySelector('.det'); if(det) det.hidden = !open;
    var b = c.querySelector('.abs-btn');
    if(b){ b.setAttribute('aria-expanded', open ? 'true' : 'false'); b.querySelector('.abs-lbl').textContent = open ? '접기' : '자세히'; }
    var t = c.querySelector('.t-link'); if(t) t.setAttribute('aria-expanded', open ? 'true' : 'false');
    var lb = c.querySelector('.ab-lang');
    if(lb){ lb.hidden = !open; if(!open){ c.classList.remove('alt'); lb.textContent = langLabel(root.getAttribute('data-lang')!=='en'); } }
  }
  function toggle(c){
    var open = !c.classList.contains('open');
    setOpen(c, open);
    if(open){ setHash(c.id); }
    else {
      if(location.hash==='#'+c.id) setHash('');
      if(c.getBoundingClientRect().top < headerH()) c.scrollIntoView({block:'start'});   // 긴 초록을 접으면 그 논문 머리로
    }
  }
  grid.addEventListener('click', function(e){
    var t = e.target;
    if(!t.closest) return;
    var c = t.closest('.entry');
    if(!c) return;
    var link = t.closest('.t-link');
    if(link){
      if(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return;   // 새 탭으로 열기는 그대로 둔다
      e.preventDefault(); toggle(c); return;
    }
    if(t.closest('.abs-btn')){ toggle(c); return; }
    var lb = t.closest('.ab-lang');
    if(lb){
      c.classList.toggle('alt');
      var showingKo = (root.getAttribute('data-lang')!=='en') !== c.classList.contains('alt');
      lb.textContent = langLabel(showingKo);
      return;
    }
    var tag = t.closest('.tag');
    if(tag){   // 주제 태그: 그 주제만 보기(다시 누르면 해제). 누른 논문이 화면에서 달아나지 않게 붙잡아 둔다
      var y0 = c.getBoundingClientRect().top, v = tag.getAttribute('data-cat');
      setCat(state.cat===v ? 'all' : v);
      apply();
      var y1 = c.getBoundingClientRect().top;
      if(y1!==y0) window.scrollBy(0, y1-y0);
      return;
    }
    var cp = t.closest('.cp');
    if(cp){ copy(baseURL() + '#' + cp.getAttribute('data-id'), '이 논문의 링크를 복사했습니다'); }
  });

  // #p-<PMID> 는 그 논문을, #q-<id> 는 그 답을 펼쳐 보여 준다
  function openFromHash(hash){
    var id = (hash || location.hash).slice(1), el = id && document.getElementById(id);
    if(!el) return;
    if(el.classList.contains('entry')){
      if(el.hidden){ setCat('all'); setGroup('all'); setGrade('all'); state.nw=false; search.value=''; apply(); }
      setOpen(el, true); setHash(id);
      el.classList.remove('hit'); void el.offsetWidth; el.classList.add('hit');
    } else if(el.classList.contains('qa')){
      if(el.hidden){ search.value=''; apply(); }
      openQ(el, true);
    }
    el.scrollIntoView({block:'start'});
  }

  // 질문 펼치기
  function openQ(q, open){
    q.classList.toggle('open', open);
    q.querySelector('.qd').hidden = !open;
    q.querySelector('.q-btn').setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  qas.forEach(function(q){
    q.querySelector('.q-btn').addEventListener('click', function(){
      var open = !q.classList.contains('open');
      openQ(q, open);
      if(open) setHash(q.id); else if(location.hash==='#'+q.id) setHash('');
    });
    q.querySelector('.cp').addEventListener('click', function(){ copy(baseURL() + '#' + q.id, '이 답의 링크를 복사했습니다'); });
  });

  // 화면 전환. 뒤로 가기로 보던 자리까지 돌아오도록 스크롤 위치를 기록에 남긴다
  function setTab(t){
    root.setAttribute('data-tab', t);
    [tabA, tabP].forEach(function(a){ if(a.getAttribute('data-to')===t) a.setAttribute('aria-current','page'); else a.removeAttribute('aria-current'); });
    document.title = t==='papers' ? '사우나 논문 ' + TOTAL + '편 — 사우나 사이언스 허브' : TITLE;
  }
  function wantTab(){ return root.hasAttribute('data-noans') || /[?&](view=papers|q=|cat=|grp=|grade=|sort=|new=)/.test(location.search) || /^#(p-|list)/.test(location.hash) ? 'papers' : 'answers'; }
  function push(url){
    try { history.replaceState({y: window.scrollY}, ''); history.pushState({y: 0}, '', url); return true; } catch(e){ return false; }
  }
  function go(t){
    if(tab()===t){ window.scrollTo({top:0, behavior: smooth()}); return; }
    push(location.pathname + (t==='papers' ? queryString(search.value.trim()) : ''));
    setTab(t); apply(); window.scrollTo(0, 0);
  }
  if('scrollRestoration' in history) history.scrollRestoration = 'manual';
  var saveT;
  window.addEventListener('scroll', function(){   // 새로고침해도 보던 자리로
    clearTimeout(saveT);
    saveT = setTimeout(function(){ try { history.replaceState({y: window.scrollY}, ''); } catch(e){} }, 200);
  }, {passive:true});
  function render(y){
    var hash = location.hash;   // apply 가 아직 펼치지 않은 논문의 # 를 지우므로 먼저 잡아 둔다
    setTab(wantTab()); fromURL(); apply();
    if(typeof y==='number'){
      var el = hash && document.getElementById(hash.slice(1));
      if(el && el.classList.contains('qa')) openQ(el, true);
      else if(el && el.classList.contains('entry')){ setOpen(el, true); setHash(el.id); }
      window.scrollTo(0, y);
    } else openFromHash(hash);
  }
  window.addEventListener('popstate', function(e){ render(e.state && typeof e.state.y==='number' ? e.state.y : null); });
  function plain(e){ return !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button); }
  document.addEventListener('click', function(e){
    var a = e.target.closest ? e.target.closest('a') : null;
    if(!a || !plain(e)) return;
    if(a.hasAttribute('data-to')){ e.preventDefault(); go(a.getAttribute('data-to')); return; }
    if(a.classList.contains('to-new')){ e.preventDefault(); resetAll(); state.nw = true; go('papers'); return; }
    if(a.classList.contains('to-paper') || a.classList.contains('to-q')){   // 답 <-> 근거 논문
      e.preventDefault();
      var paper = a.classList.contains('to-paper');
      push(location.pathname + (paper ? '?view=papers' : '') + a.getAttribute('href'));
      render(null);
      var el = document.getElementById(location.hash.slice(1)), f = el && el.querySelector('.t-link, .q-btn');
      if(f) f.focus({preventScroll:true});
    }
  });

  // 첫 화면 주의 문구 → 조심할 점 묶음
  qsa('.caution a').forEach(function(a){
    a.addEventListener('click', function(e){
      if(!plain(e)) return;
      e.preventDefault();
      document.getElementById('v-care').scrollIntoView({behavior: smooth(), block:'start'});
    });
  });

  // 왼쪽 묶음 목록: 지금 보고 있는 묶음 표시
  var qnav = $('qnav'), navA = qsa('a', qnav);
  navA.forEach(function(a){
    a.addEventListener('click', function(e){
      if(!plain(e)) return;
      e.preventDefault();
      document.getElementById(a.getAttribute('href').slice(1)).scrollIntoView({behavior: smooth(), block:'start'});
    });
  });
  function spy(){
    if(tab()!=='answers' || !navA.length) return;
    var cur = navA[0], line = headerH() + 80, end = window.innerHeight + window.scrollY >= $('qlist').getBoundingClientRect().bottom + window.scrollY;
    navA.forEach(function(a){ var v = document.getElementById(a.getAttribute('href').slice(1)); if(!v.hidden && v.getBoundingClientRect().top <= line) cur = a; });
    if(end) cur = navA[navA.length-1];
    navA.forEach(function(a){ if(a===cur) a.setAttribute('aria-current','true'); else a.removeAttribute('aria-current'); });
  }

  // '정리한 방법' · '등급 기준' 으로 내려가면 그 구역에 초점을 준다(스크린 리더가 이어서 읽도록)
  qsa('a[href="#how"], a[href="#grades"]').forEach(function(a){
    a.addEventListener('click', function(e){
      e.preventDefault();
      var to = document.getElementById(a.getAttribute('href').slice(1));
      to.scrollIntoView({behavior: smooth(), block:'start'});
      to.focus({preventScroll:true});
    });
  });

  var st = history.state;
  render(st && typeof st.y==='number' && st.y>0 ? st.y : null);
  spy();
})();
</script>
</body>
</html>"""


if __name__ == "__main__":
    build()
