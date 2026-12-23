"""질문별 답(첫 화면) — data/answers.json 을 읽어 HTML 조각을 만든다.

근거 그림은 체계적 고찰에서 쓰는 '수확 도표(harvest plot)'다. 막대 하나가 논문 한 편이고,
놓인 칸이 결과의 방향, 높이가 연구 설계 등급이다. 등급은 여기 적지 않고 research.json 에서 그때그때 읽는다
(PubMed 가 출판 유형을 뒤늦게 붙이면 막대도 따라 바뀐다). 논문이 최신 90편 밖으로 밀려나면 snapshot 의 서지로 보여 준다.
"""
import json
import os
import re
import sys
from collections import OrderedDict

from collect import refine_label
from grades import esc, grade_key_of, grade_name, grade_of, meter

ANSWERS = "data/answers.json"

# 결론 묶음(표시 순서): 키 → (제목, 옆 목록용 짧은 이름, 묶은 기준)
VERDICTS = OrderedDict([
    ("good", ("도움이 될 가능성이 있습니다", "도움 가능성", "좋은 쪽 결과가 더 많지만, 작거나 관찰만 한 연구라 확정은 아닙니다.")),
    ("mixed", ("결과가 엇갈립니다", "엇갈림", "좋아졌다는 연구와 뚜렷하지 않다는 연구가 함께 있습니다.")),
    ("none", ("효과가 뚜렷하지 않습니다", "효과 불분명", "효과를 보지 못한 연구가 더 많거나 더 탄탄합니다.")),
    ("unknown", ("아직 판단하기 이릅니다", "아직 모름", "설문, 면담, 리뷰가 많거나 짧은 실험뿐이라 결론을 내기 어렵습니다.")),
    ("how", ("하는 방법에 따라 다릅니다", "방법", "온도, 횟수, 냉탕처럼 어떻게 하느냐를 본 연구입니다.")),
    ("care", ("조심해야 합니다", "조심할 점", "해롭거나 부담이 컸다는 사례와 실험, 리뷰입니다.")),
])
_DIR = "+0-"


def load(path=ANSWERS):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[build] {path} 없음 — 질문별 답 없이 논문 목록만 만든다", file=sys.stderr)
        return None


def new_pmids(data, articles):
    """답을 정리한 뒤에 들어온 논문(아직 답에 반영되지 않았다)."""
    seen = set(data["reviewed_pmids"])
    return {a["pmid"] for a in articles} - seen


def used_in(data):
    """pmid → [(질문 id, 질문)] — 논문 카드에서 답으로 되돌아가는 링크용."""
    out = {}
    for q in data["questions"]:
        # 근거 줄에는 없고 참고 문장에서만 가리키는 논문도 되돌아갈 수 있게 함께 넣는다
        for pmid in dict.fromkeys([p["pmid"] for p in q["papers"]] + [n["pmid"] for n in q.get("notes", []) if n.get("pmid")]):
            out.setdefault(pmid, []).append((q["id"], q["q"]))
    return out


def coverage(data):
    """읽은 논문 수를 (답에 쓴 편수, 사우나 몫을 볼 수 없어 뺀 편수, 맞는 질문이 없던 편수)로 나눈다. 합은 늘 읽은 편수다."""
    read = set(data["reviewed_pmids"])
    used = read & set(used_in(data))
    aside = (read & set(data["aside"])) - used
    return len(used), len(aside), len(read - used - aside)


def _meta(pmid, data, papers):
    a = papers.get(pmid)
    if a:
        return a, refine_label(a.get("evidence"), a.get("title", ""), a.get("abstract", ""))
    a = data["snapshot"][pmid]
    return a, a["evidence"]



def _plot(q, marks):
    """수확 도표. marks = {방향: [(순위, 등급 키, 상태), …]}"""
    lanes = []
    for d, label in zip(_DIR, q["lanes"]):
        bars = "".join(
            f'<i class="g{key} f{0 if key == "none" else 6 - int(key)}{" est" if state == "est" else ""}"></i>'
            for _, key, state in sorted(marks[d]))
        n = len(marks[d])
        lanes.append(f'<span class="ln{"" if n else " z"}"><span class="bars">{bars}</span>'
                     f'<span class="ll">{esc(label)} <b>{n}</b></span></span>')
    return f'<span class="hp hp{len(lanes)}" aria-hidden="true">{"".join(lanes)}</span>'


def _paper(p, a, evidence, in_list):
    mark, rank, state = grade_of(evidence)
    key = grade_key_of(evidence)
    pmid = esc(p["pmid"])
    year = esc(a.get("year")) or "연도 미상"
    est = '<span class="g-est">추정</span>' if state == "est" else ""
    journal = re.sub(r"\s*(?:\(.*\)|=.*)$", "", a.get("journal") or "출처 미상")   # 발행지·불어 병기는 뗀다
    title = a.get("title_ko") or a.get("title", "")
    local = (f'<a class="lk to-paper" href="#p-{pmid}" aria-label="초록 보기: {esc(title)}">초록 보기</a>' if in_list else "")
    return (f'<li class="qp"><div class="qp-ev">{meter(key, state)}<span class="qp-g">{grade_name(key)}{est}</span>'
            f'<span class="qp-d">{esc(evidence.replace("(추정)", "").replace("(유형 미표기)", " · 유형 미표기"))}</span></div>'
            f'<div class="qp-b"><p class="qp-s">{esc(p["says"])}</p>'
            f'<p class="qp-m">{esc(p["who"])}<span class="dot-sep">{year}</span><span class="dot-sep qp-j" lang="en">{esc(journal)}</span></p></div>'
            f'<p class="qp-l">{local}<a class="lk" href="https://pubmed.ncbi.nlm.nih.gov/{pmid}/" target="_blank" rel="noopener" '
            f'aria-label="PubMed에서 원 논문 보기, PMID {pmid}">PubMed<svg class="ic" aria-hidden="true"><use href="#i-ext"/></svg></a></p></li>')


def _question(q, data, papers):
    marks = {d: [] for d in _DIR}
    rows = {d: [] for d in _DIR}
    for p in q["papers"]:
        a, ev = _meta(p["pmid"], data, papers)
        _, rank, state = grade_of(ev)
        key = grade_key_of(ev)
        order = 6 if key == "none" else rank
        marks[p["dir"]].append((order, key, state))
        rows[p["dir"]].append((order, -int(a.get("year") or 0), _paper(p, a, ev, p["pmid"] in papers)))
    total = len(q["papers"])
    counts = ", ".join(f"{label} {len(marks[d])}편" for d, label in zip(_DIR, q["lanes"]))
    lanes = "".join(
        f'<section class="qlane"><h4>{esc(label)} <span>{len(rows[d])}편</span></h4>'
        f'<ul>{"".join(x[2] for x in sorted(rows[d]))}</ul></section>'
        for d, label in zip(_DIR, q["lanes"]) if rows[d])
    notes = []
    for n in q["notes"]:
        ref = ""
        if n.get("pmid"):
            href = f'#p-{n["pmid"]}' if n["pmid"] in papers else f'https://pubmed.ncbi.nlm.nih.gov/{n["pmid"]}/'
            cls = "to-paper" if n["pmid"] in papers else "ext"
            ref = f' <a class="{cls}" href="{esc(href)}">근거 논문</a>'
        notes.append(f'<li>{esc(n["text"])}{ref}</li>')
    notes_html = f'<ul class="qnotes" aria-label="알아 둘 점">{"".join(notes)}</ul>' if notes else ""
    qid = esc(q["id"])
    return (f'<article class="qa" id="q-{qid}" data-keys="{esc(q.get("keys"))}">'
            f'<div class="qa-h"><div class="qa-t"><h3><button type="button" class="q-btn" aria-expanded="false" aria-controls="qd-{qid}">{esc(q["q"])}</button></h3>'
            f'<p class="q-a">{esc(q["answer"])}</p></div>'
            f'{_plot(q, marks)}<span class="sr">논문 {total}편: {esc(counts)}</span>'
            f'<svg class="ic chev" aria-hidden="true"><use href="#i-chev"/></svg></div>'
            f'<div class="qd" id="qd-{qid}" hidden>{notes_html}{lanes}'
            f'<p class="qd-f"><button type="button" class="lk cp" data-q="q-{qid}"><svg class="ic" aria-hidden="true"><use href="#i-link"/></svg>이 답 링크 복사</button></p></div>'
            f'</article>')


def render(data, papers):
    """질문 목록 HTML. papers = {pmid: research.json 의 논문}"""
    out = []
    for v, (title, _, rule) in VERDICTS.items():
        qs = [q for q in data["questions"] if q["verdict"] == v]
        if not qs:
            continue
        out.append(f'<section class="vg" id="v-{v}" aria-labelledby="vh-{v}"><div class="vg-h"><h2 id="vh-{v}">{esc(title)}</h2>'
                   f'<p>{esc(rule)}</p></div>{"".join(_question(q, data, papers) for q in qs)}</section>')
    return "\n".join(out)


def render_nav(data):
    items = []
    for v, (_, short, _) in VERDICTS.items():
        n = sum(q["verdict"] == v for q in data["questions"])
        if n:
            items.append(f'<li><a href="#v-{v}">{esc(short)}<span class="cnt">{n}</span></a></li>')
    return f'<ul>{"".join(items)}</ul>'


def refresh(data, articles, reviewed_on=None):
    """답에 쓴 논문의 서지(snapshot)를 지금 목록에서 다시 뽑는다. 목록에서 빠진 논문은 남겨 둔 것을 그대로 쓴다.

    reviewed_on 을 주면 지금 목록까지 읽고 정리했다는 뜻으로 기준일과 읽은 논문 목록도 바꾼다.
    """
    papers = {a["pmid"]: a for a in articles}
    snap = {}
    for pmid in sorted(used_in(data)):
        a = papers.get(pmid)
        if a:
            snap[pmid] = {k: a.get(k) for k in ("title", "title_ko", "journal", "year")}
            snap[pmid]["evidence"] = refine_label(a.get("evidence"), a.get("title", ""), a.get("abstract", ""))
        elif pmid in data["snapshot"]:
            snap[pmid] = data["snapshot"][pmid]
        else:
            raise SystemExit(f"[answers] {pmid} 는 논문 목록에 없어 답에 쓸 수 없습니다")
    data["snapshot"] = snap
    if reviewed_on:
        data["reviewed_on"], data["reviewed_pmids"] = reviewed_on, [a["pmid"] for a in articles]
    return data


def main(argv):
    data = load()
    if data is None:
        raise SystemExit(1)
    with open("data/research.json", encoding="utf-8") as f:
        articles = json.load(f)["articles"]
    waiting = new_pmids(data, articles)
    refresh(data, articles, argv[1] if len(argv) == 2 and argv[0] == "--reviewed" else None)
    with open(ANSWERS + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(ANSWERS + ".tmp", ANSWERS)
    print(f"[answers] 서지 {len(data['snapshot'])}편 갱신 · 정리 뒤 들어온 논문 {len(waiting)}편: {' '.join(sorted(waiting)) or '없음'}")


if __name__ == "__main__":
    main(sys.argv[1:])
