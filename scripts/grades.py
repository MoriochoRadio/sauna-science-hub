"""근거 등급 규칙과 근거 막대 — build.py(논문 목록)와 answers.py(질문별 답)가 함께 쓴다."""
import html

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
    "증례 보고": 5, "증례 보고(추정)": 5, "사설·논평": 5, "서신": 5,
    "연구 프로토콜": 5, "원저(유형 미표기)": 5, "동물 실험(추정)": 5, "기타": 5,
}
# 등급을 매기지 않는 라벨 — 설계를 알 수 없거나, 사람을 대상으로 한 결과가 아니다(정렬상으로만 5급 취급)
UNRATED = {"연구 프로토콜", "원저(유형 미표기)", "동물 실험(추정)", "기타"}

# 등급 기준 (EVIDENCE_RANK 와 같은 기준). 키 "none" = 등급 미상
# (키, 해당 연구 설계, 쉬운 말 풀이)
GRADE_KEY = [
    ("1", "무작위 대조 시험(RCT) · 메타분석", "참가자를 무작위로 나눠 비교한 실험, 여러 연구를 합쳐 다시 분석한 연구"),
    ("2", "대조 임상시험 · 체계적 문헌고찰", "대조군과 비교한 시험, 기준을 정해 놓고 연구를 모아 검토한 글"),
    ("3", "임상시험 · 코호트 · 환자-대조 연구", "대조군 없는 시험, 사람들을 오래 따라가거나 환자와 비교한 연구"),
    ("4", "리뷰 · 관찰 연구 · 단면 연구", "한 시점에 조사하거나 지켜본 연구, 일반 리뷰"),
    ("5", "증례 보고 · 논평 · 서신", "환자 한두 명의 사례, 전문가 의견"),
    ("none", "출판 유형 미표기 · 동물 실험 · 연구 프로토콜", "PubMed에 연구 유형이 아직 없는 논문, 사람이 대상이 아닌 실험, 결과가 나오기 전의 계획서"),
]
GRADE_KEYS = [k for k, _, _ in GRADE_KEY]


def esc(s):
    """본문·속성 겸용 이스케이프(따옴표 포함 — 제목의 " 가 속성을 끊지 않도록)."""
    return html.escape(str(s or ""), quote=True)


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
