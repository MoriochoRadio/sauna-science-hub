"""질문별 답(data/answers.json) 검사 — 답이 초록에 없는 말을 하지 않는지 대조한다.  네트워크 불필요."""
import json
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import answers as ans  # noqa: E402
import collect as c    # noqa: E402


def load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


DATA = load("answers.json")
PAPERS = {a["pmid"]: a for a in load("research.json")["articles"]}
_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
          "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
          "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
          "seventy": 70, "eighty": 80, "ninety": 90}


def numbers(text):
    """글에 나오는 수의 집합. 초록의 영어 수 표기(Twenty-eight)와 천 단위 쉼표(1,907)도 숫자로 읽는다."""
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    out = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)}
    for tens, unit in re.findall(r"\b([a-z]+)(?:-([a-z]+))?\b", text.lower()):
        if tens in _WORDS:
            out.add(float(_WORDS[tens]))
            if unit in _WORDS and _WORDS[tens] >= 20:
                out.add(float(_WORDS[tens] + _WORDS[unit]))
    return out


class AnswersTraceTest(unittest.TestCase):
    """논문이 아직 research.json 에 있을 때만 대조한다(최신 90편 밖으로 밀려난 논문은 정리 당시 이미 대조했다)."""

    def cites(self):
        for q in DATA["questions"]:
            for p in q["papers"]:
                if p["pmid"] in PAPERS:
                    yield q, p, PAPERS[p["pmid"]]

    def test_trace_is_verbatim_from_the_abstract(self):
        for q, p, a in self.cites():
            with self.subTest(q=q["id"], pmid=p["pmid"]):
                self.assertIn(p["trace"], a["abstract"])

    def test_every_number_is_in_the_paper(self):
        for q, p, a in self.cites():
            with self.subTest(q=q["id"], pmid=p["pmid"]):
                src = numbers(a["title"] + " " + a["abstract"])
                self.assertEqual(numbers(p["says"] + " " + p["who"]) - src, set())

    def test_note_numbers_are_in_the_paper(self):
        for q in DATA["questions"]:
            for n in q["notes"]:
                if n.get("pmid") in PAPERS:
                    with self.subTest(q=q["id"], note=n["text"]):
                        a = PAPERS[n["pmid"]]
                        self.assertEqual(numbers(n["text"]) - numbers(a["abstract"]), set())

    def test_answer_numbers_come_from_its_papers(self):
        for q in DATA["questions"]:
            cited = " ".join(p["says"] + " " + p["who"] for p in q["papers"])
            with self.subTest(q=q["id"]):
                self.assertEqual(numbers(q["answer"]) - numbers(cited), set())


class AnswersShapeTest(unittest.TestCase):
    def test_ids_are_unique_and_url_safe(self):
        ids = [q["id"] for q in DATA["questions"]]
        self.assertEqual(len(ids), len(set(ids)))
        for i in ids:
            self.assertRegex(i, r"^[a-z][a-z-]+$")

    def test_no_paper_counted_twice_in_one_answer(self):
        for q in DATA["questions"]:
            pm = [p["pmid"] for p in q["papers"]]
            self.assertEqual(len(pm), len(set(pm)), q["id"])

    def test_verdict_follows_the_papers(self):
        """결론 묶음은 근거 그림과 어긋나면 안 된다."""
        for q in DATA["questions"]:
            n = {d: sum(p["dir"] == d for p in q["papers"]) for d in "+0-"}
            with self.subTest(q=q["id"], n=n):
                self.assertIn(q["verdict"], ans.VERDICTS)
                if q["verdict"] == "good":
                    self.assertGreater(n["+"], n["0"] + n["-"])
                elif q["verdict"] == "none":
                    self.assertLess(n["+"], n["0"] + n["-"])
                elif q["verdict"] == "mixed":
                    self.assertGreater(n["+"], 0)
                    self.assertGreater(n["0"] + n["-"], 0)
                self.assertTrue(all(p["dir"] in "+0-"[:len(q["lanes"])] for p in q["papers"]))

    def test_every_cited_paper_has_a_snapshot(self):
        cited = {p["pmid"] for q in DATA["questions"] for p in q["papers"]}
        cited |= {n["pmid"] for q in DATA["questions"] for n in q["notes"] if n.get("pmid")}
        self.assertEqual(cited - set(DATA["snapshot"]), set())


    def test_caution_names_the_people_at_risk(self):
        """펼치지 않아도 보이는 주의 문구에서 이 네 가지가 빠지면 안 된다."""
        for word in ("술", "임신", "어린이", "심장병"):
            self.assertIn(word, DATA["caution"])

    def test_coverage_adds_up_to_the_papers_read(self):
        self.assertEqual(sum(ans.coverage(DATA)), len(DATA["reviewed_pmids"]))


class RefreshTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(json.dumps(DATA))
        self.pmid = "38836690"   # 고친 규칙으로 등급이 낮아진 논문

    def test_snapshot_keeps_the_corrected_grade(self):
        """목록에서 빠진 뒤에도 틀렸던 옛 등급으로 돌아가지 않아야 한다."""
        for pmid, s in DATA["snapshot"].items():
            if pmid in PAPERS:
                a = PAPERS[pmid]
                self.assertEqual(s["evidence"], c.refine_label(a["evidence"], a["title"], a["abstract"]), pmid)

    def test_paper_that_left_the_list_keeps_its_snapshot(self):
        before = self.data["snapshot"][self.pmid]
        ans.refresh(self.data, [a for a in PAPERS.values() if a["pmid"] != self.pmid])
        self.assertEqual(self.data["snapshot"][self.pmid], before)
        self.assertEqual(self.data["reviewed_on"], DATA["reviewed_on"])

    def test_unknown_paper_is_refused(self):
        self.data["questions"][0]["papers"][0]["pmid"] = "1"
        with self.assertRaises(SystemExit):
            ans.refresh(self.data, list(PAPERS.values()))

    def test_reviewed_date_marks_the_whole_list_as_read(self):
        ans.refresh(self.data, list(PAPERS.values()), "2027-01-01")
        self.assertEqual(self.data["reviewed_on"], "2027-01-01")
        self.assertEqual(ans.new_pmids(self.data, PAPERS.values()), set())


class RenderTest(unittest.TestCase):
    def test_paper_that_left_the_list_links_to_pubmed_only(self):
        html_doc = ans.render(DATA, {})
        self.assertIn("https://pubmed.ncbi.nlm.nih.gov/38410962/", html_doc)
        self.assertNotIn('href="#p-38410962"', html_doc)

    def test_paper_in_the_list_links_to_its_card(self):
        a = {"pmid": "38410962", "title": "t", "abstract": "", "evidence": "코호트 연구", "year": "2024", "journal": "J"}
        self.assertIn('href="#p-38410962"', ans.render(DATA, {"38410962": a}))

    def test_paper_cited_only_in_a_note_can_go_back(self):
        used = ans.used_in(DATA)
        for q in DATA["questions"]:
            for pmid in [p["pmid"] for p in q["papers"]] + [n["pmid"] for n in q["notes"] if n.get("pmid")]:
                self.assertEqual([i for i, _ in used[pmid]].count(q["id"]), 1, (q["id"], pmid))

    def test_new_papers_are_those_not_reviewed(self):
        arts = [{"pmid": "1"}, {"pmid": DATA["reviewed_pmids"][0]}]
        self.assertEqual(ans.new_pmids(DATA, arts), {"1"})


class DesignGuessTest(unittest.TestCase):
    def test_future_trials_are_not_this_paper(self):
        self.assertEqual(c.guess_design("Sauna and fitness: a prospective study",
                                        "These results warrant replication in randomized controlled trials."),
                         "코호트 연구(추정)")
        self.assertEqual(c.guess_design("Sauna in heart failure",
                                        "Peak VO2 improved. A controlled randomized trial is currently being planned."),
                         c.UNTYPED)

    def test_own_randomisation_still_counts(self):
        self.assertEqual(c.guess_design("Sauna and mood", "Participants were randomly assigned to sauna or rest."),
                         "무작위 시험(추정)")

    def test_cross_sectional_area_is_not_a_design(self):
        self.assertEqual(c.guess_design("Heat and muscle", "Fibre cross-sectional area was measured."), c.UNTYPED)

    def test_animal_and_case_reports_are_named(self):
        self.assertEqual(c.guess_design("Heat and protein", "Eight-week-old male mice were randomized."),
                         "동물 실험(추정)")
        self.assertEqual(c.guess_design("Heat acclimation: a case study", ""), "증례 보고(추정)")

    def test_review_title_names_the_stronger_type(self):
        self.assertEqual(c.refine_label("리뷰", "Sauna: a systematic review", ""), "체계적 문헌고찰(추정)")
        self.assertEqual(c.refine_label("리뷰", "Sauna: a narrative review", ""), "리뷰")
        self.assertEqual(c.refine_label("무작위 대조 시험(RCT)", "Sauna", ""), "무작위 대조 시험(RCT)")


if __name__ == "__main__":
    unittest.main()
