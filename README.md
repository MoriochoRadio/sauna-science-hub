<img src="docs/readme/banner.png" width="100%" alt="사우나 사이언스 허브 — 사우나 질문에 PubMed 논문으로 답하는 사이트. 1인 개인 프로젝트, 2026.07 ~ 12, AI 코딩 도구로 구현, 의학적 조언 아님. 질문 21개 · 논문 90편(2026-12-23 정리, 답에 쓴 논문 68편), 예약 실행 167회 중 166회 성공(2026-07-09 ~ 12-23), 서버 · API 키 없음(GitHub Actions + Pages). 오른쪽에는 사이트 첫 화면">

<div align="center">

[![Daily Update](https://github.com/MoriochoRadio/sauna-science-hub/actions/workflows/daily.yml/badge.svg)](https://github.com/MoriochoRadio/sauna-science-hub/actions/workflows/daily.yml) ![Python](https://img.shields.io/badge/Python-3.11_표준_라이브러리-3776AB?logo=python&logoColor=white) ![PubMed](https://img.shields.io/badge/PubMed-E--utilities-326599) ![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-하루_한_번_예약-2088FF?logo=githubactions&logoColor=white) ![GitHub Pages](https://img.shields.io/badge/GitHub_Pages-정적_사이트-222222?logo=githubpages&logoColor=white)

**바로 보기 → [moriochoradio.github.io/sauna-science-hub](https://moriochoradio.github.io/sauna-science-hub/)**

**한국어** | [English](README.en.md)

</div>

> [!IMPORTANT]
> 혼자 만든 개인 프로젝트입니다. 의학적 조언이 아니라 정보 제공이 목적이고, 질문별 답은 AI가 논문 초록(요약문)만 읽고 정리한 글이라 논문 전문 확인과 의학 전문가의 검토를 거치지 않았습니다. 코드와 답은 AI 코딩 도구로 만들었으며(2026-08 이후 내 계정 커밋 22개에 Claude 공동 작성 표시), 내가 한 일과 AI가 한 일은 [아래](#ai와-나눈-일)에 나눠 적었습니다.

## 한눈에 보기

<table>
<tr><th width="110" align="left">기획 의도</th><td>사우나가 정말 몸에 좋은지, 질문마다 어떤 논문이 어느 쪽 결과를 냈고 그 연구가 얼마나 탄탄한지 한 화면에서 보자</td></tr>
<tr><th align="left">기간 · 인원</th><td>2026.07 ~ 12 · 1인 · 개인 프로젝트 (내 계정으로 커밋한 날은 7일, 그 사이에는 예약 작업이 하루 한 번 실행)</td></tr>
<tr><th align="left">기술</th><td>Python 3.11(표준 라이브러리만) · PubMed E-utilities · unittest · GitHub Actions · GitHub Pages</td></tr>
<tr><th align="left">내 역할</th><td><b>주제와 요구사항을 정함 · AI 코딩 도구가 만든 변경을 실행해 확인한 뒤 반영 · GitHub Pages 배포 설정</b></td></tr>
<tr><th align="left">주요 결과</th><td>질문 <b>21개</b>의 답에 논문 <b>68편</b>을 연결 (2026-12-23 정리, 최신 90편 가운데)<br>예약 실행 <b>167회 중 166회 성공</b> (2026-07-09 ~ 12-23, GitHub Actions 실행 기록)<br>서버와 API 키 없이 수집 · 번역 · 빌드 · 배포를 워크플로 하나로 돌림 (예약은 하루 한 번)</td></tr>
</table>

<p align="center">
<a href="#1-왜-만들었나">왜 만들었나</a> ·
<a href="#2-무엇을-하나">무엇을 하나</a> ·
<a href="#3-어떻게-만들었나">어떻게 만들었나</a> ·
<a href="#4-결과와-한계">결과와 한계</a> ·
<a href="#5-리뷰">리뷰</a> ·
<a href="#코드와-실행">코드와 실행</a>
</p>

## 1. 왜 만들었나

건강 정보는 연구 설계에 따라 믿을 수 있는 정도가 크게 다릅니다. 사우나도 같은 질문에 좋아졌다는 논문과 뚜렷하지 않다는 논문이 함께 있고, 논문은 PubMed(미국 국립의학도서관의 의학 논문 검색 서비스)에 영어로 계속 새로 올라옵니다.

| 문제 | 지금은 | 이 프로젝트는 |
|---|---|---|
| **근거의&nbsp;무게** | 참가자를 무작위로 나눠 비교한 실험(무작위 대조 시험)인지 설문 조사인지 알려면 논문마다 찾아봐야 함 | PubMed가 논문마다 붙인 출판 유형(무작위 대조 시험 · 관찰 연구 · 리뷰 등)으로 1 ~ 5등급을 매겨 표시(1등급이 가장 탄탄한 설계). 키워드로 추정한 등급은 "추정"으로 구분 |
| **엇갈리는&nbsp;결과** | 같은 질문의 논문을 모아 결과의 방향을 직접 견줘야 함 | 질문마다 좋아짐 · 뚜렷하지 않음 · 나빠짐 칸에 논문을 막대로 세워 한눈에 비교 |
| **언어와&nbsp;최신성** | 초록이 영어이고 새 논문이 계속 나옴 | 하루 한 번 최신 90편을 다시 모으고 제목 · 초록을 한국어로 기계번역, 원문도 함께 표시 |

## 2. 무엇을 하나

PubMed에서 모은 사우나 논문 최신 90편이 들어가고, 질문 21개의 답과 근거 논문 목록이 한 페이지짜리 사이트로 나옵니다. 답에 붙은 막대 하나가 논문 한 편이고, 놓인 칸은 결과의 방향, 높이는 연구 설계 등급입니다.

<img src="docs/readme/screens.png" width="100%" alt="배포된 사이트를 휴대폰 폭으로 캡처한 화면 세 장(2026-12-24). 1 질문별 답: '사우나, 정말 몸에 좋을까?' 제목 아래 주의 문구(술을 마셨다면 하지 마세요…)와 결론별 묶음(도움 가능성 2 · 엇갈림 5 · 효과 불분명 3…), 첫 질문 '심장병이 있는 사람에게 도움이 되나?'와 막대(좋아짐 3 · 뚜렷하지 않음 2 · 나빠짐 0). 2 답을 펼치면: '혈압이 내려가나?'의 답과 막대(내려감 6 · 뚜렷하지 않음 5 · 올라감 2), 근거 논문마다 등급 · 대상 · 한 줄 요약 · PubMed 링크. 3 논문 목록: 논문 90편, 한국어/원문 · 요약/제목만 전환, 4등급 리뷰와 1등급 무작위 대조 시험 카드">

| 쓰는 사람 | 할 수 있는 일 |
|---|---|
| **사우나가 궁금한 사람** | "혈압이 내려가나?" 같은 질문 21개를 결론별로 훑고, 답을 펼쳐 근거 논문과 PubMed 원문까지 확인 |
| **논문을 직접 보려는 사람** | 최신 90편을 검색하고 주제 · 근거 등급 · 연구 설계로 걸러 번역 초록과 원문을 봄. 걸러 본 조건은 주소로 공유 |
| **저장소를 고치는 사람** | 새 논문이 들어오면 `data/answers.json`에 근거 한 줄을 더하고, 테스트로 초록과 대조한 뒤 다시 빌드 |

## 3. 어떻게 만들었나

수집부터 배포까지는 GitHub Actions 워크플로 하나가 하루 한 번 예약으로 돌립니다. 질문별 답은 자동으로 바뀌지 않고, AI가 초록을 읽어 정리한 내용을 내 계정으로 커밋할 때만 바뀝니다. 답의 근거 줄 116개마다 초록에서 그대로 따온 문구를 붙여 두었고, 테스트가 그 문구와 답에 나온 숫자가 초록에 실제로 있는지 대조합니다.

```mermaid
flowchart LR
    P[PubMed<br/>E-utilities] --> C[수집 · 관련성 필터<br/>collect.py]
    C --> G[근거 등급 · 주제<br/>자동 분류]
    G --> T[한국어 번역<br/>캐시 우선]
    T --> B[정적 사이트 생성<br/>build.py]
    R[주제 · 요구사항<br/>정하기] --> A[질문별 답 21개<br/>AI 정리 · 초록 대조 테스트]
    A --> V[확인 뒤 반영<br/>내 계정 커밋]
    V --> B
    B --> D[GitHub Pages<br/>실행마다 배포]
    classDef mine fill:#FFFFFF,stroke:#C8322B,stroke-width:3px,color:#C8322B
    classDef plain fill:#FFFFFF,stroke:#9AA0A8,stroke-width:1px,color:#2B3038
    class R,V mine
    class P,C,G,T,B,A,D plain
```

<p align="center"><sub>빨간 굵은 테두리 = 내가 정하거나 확인해 반영한 단계 · 회색 = AI 코딩 도구로 만든 자동 단계와 AI가 정리한 내용</sub></p>

### AI와 나눈 일

| | 맡은 일 |
|---|---|
| **AI&nbsp;코딩&nbsp;도구** | 수집기 · 사이트 생성기 · 워크플로 · 테스트 코드, 화면 개편, 초록 90편을 읽고 질문별 답 정리, 문서 초안. 내 계정 커밋 27개 중 22개(2026-08 이후)에 Claude 공동 작성 표시가 있고, 처음 5개(2026-07)에 쓴 도구 이름은 기록에 없음 |
| **나** | 주제와 요구사항을 정함, AI가 만든 변경을 실행해 확인한 뒤 반영, GitHub Pages 배포 설정 |

<table>
<tr><th width="70" align="left">상황</th><td><code>sauna</code>라는 낱말로 검색하다 보니 초록에 장소나 수단으로 한 번 나올 뿐인 논문이 섞였습니다. 2026-11-16 기준으로 실려 있던 90편 중 <b>28편</b>이 사우나 연구가 아니었습니다(성 행동 조사 · 격투기 감량 설문 · 약어 SAUNA 등).</td></tr>
<tr><th align="left">한 일</th><td>검색식에 무관한 주제를 빼는 조건을 넣고, 수집 뒤에 제목 → 색인어 → 초록 순서로 관련성을 판정하는 단계를 더했습니다. 150편을 검색해 거른 뒤 최신 90편만 싣고, 판정 규칙은 테스트로 고정했습니다(AI 코딩 도구로 작성).</td></tr>
<tr><th align="left">결과</th><td>2026-12-23 실행에서는 검색된 150편 중 <b>25편을 걸러</b> 90편을 실었습니다. 걸러진 논문의 번호와 이유는 실행 로그에 남습니다.</td></tr>
</table>

## 4. 결과와 한계

| 항목 | 결과 |
|---|---|
| 수집 | 최신 150편 검색 → 사우나 연구가 아닌 25편 제외 → **90편** 게시 (2026-12-23 실행 로그) |
| 질문별 답 | 질문 **21개** · 답에 쓴 논문 **68편**(근거 줄에 66편 · 참고 문장에만 2편) · 사우나 연구가 아니거나 사우나의 몫을 알 수 없어 뺀 9편 · 목록에만 둔 13편 (2026-12-23 정리) |
| 자동 실행 | 예약 실행 167회 중 **166회 성공** (2026-07-09 ~ 12-23의 168일, 2026-12-03 하루는 GitHub 예약이 실행되지 않음). 실패 1회는 2026-11-05 PubMed 서버 오류(HTTP 500)였고, 그 뒤 재시도와 기존 데이터 유지를 넣음 |
| 번역 | 키가 필요 없는 Google 번역의 비공식 주소(gtx)를 씀. 요청 제한 대응을 넣은 2026-11-16의 예약 실행부터 12-23까지 실행 40회(예약 37 · push 3) 가운데 새 번역이 필요했던 13회 중 9회는 요청 제한(HTTP 429)으로 다음 실행에 미룸. 2026-12-24 기준 제목 3편 · 초록 1편은 원문으로 표시 |
| 테스트 | 57개(수집기 34 · 질문별 답 23). 내 계정의 마지막 커밋(2026-12-23)에서는 모두 통과했고, 그 뒤 PubMed가 초록 한 편의 표기를 고쳐 2026-12-24 기준 1개 실패 |

> [!WARNING]
> **한계** — 질문별 답은 AI가 초록만 읽고 정리한 글이며, 논문 전문을 읽지 않았고 의학 전문가의 검토를 받지 않았습니다. 최신 90편만 모으므로 그보다 오래된 연구는 들어 있지 않습니다. 등급은 연구 설계만 본 것이라 효과의 크기나 결론이 옳은지를 뜻하지 않고, 90편 중 29편은 등급 미상 · 20편은 키워드로 추정한 등급입니다(2026-12-23 수집분). 번역은 공식 API를 거치지 않아 요청 제한에 걸리면 원문으로 나오고, 번역 품질을 확인하는 단계는 없습니다. 테스트는 예약 워크플로에 들어 있지 않아, 초록이 바뀌어 답과 어긋나도 자동으로 알려 주지 않습니다.

## 5. 리뷰

번역이나 수집이 일부 실패해도 멈추지 않고 **원문 표시나 기존 데이터로 대신해 예약 실행마다 결과를 내보내는 방식**을 익혔습니다. 예약 작업이 커밋하는 저장소에서는 내 push와 부딪히지 않도록 예약 작업이 push하기 직전에 `git pull --rebase --autostash`가 필요하다는 것도 배웠습니다.

**다시 한다면** 초록 대조 테스트를 예약 워크플로에 넣어, PubMed 쪽 초록이 바뀌어 답의 근거 문구와 어긋나면 그날 알 수 있게 하겠습니다.

## 코드와 실행

| 위치 | 내용 |
|---|---|
| [`scripts/collect.py`](scripts/collect.py) | PubMed 수집(공개 조회 API인 E-utilities) · 관련성 필터 · 근거 등급과 주제 분류 · 번역 캐시 |
| [`scripts/build.py`](scripts/build.py) · [`answers.py`](scripts/answers.py) · [`grades.py`](scripts/grades.py) | 정적 사이트 생성 · 질문별 답과 막대 · 등급표 |
| [`data/`](data/) | `research.json`(최신 90편) · `translations.json`(번역 캐시) · `answers.json`(질문별 답, 예약 작업은 건드리지 않음) |
| [`tests/`](tests/) | 수집기 34개 · 질문별 답 23개 (네트워크 불필요) |
| [`.github/workflows/daily.yml`](.github/workflows/daily.yml) | 하루 한 번 예약(push · 수동 실행도 가능): 수집 → 빌드 → 데이터 커밋 → 배포 |
| [`index.html`](index.html) | 빌드 결과물. 이 파일이 그대로 사이트 |

```bash
python -m unittest discover -s tests   # 테스트 57개 (네트워크 불필요, 2026-12-24 기준 1개 실패 — 4절 참고)
python scripts/build.py                # data/ 로 index.html 다시 만들기
python scripts/collect.py              # PubMed 수집 + 번역 (인터넷 필요, data/ 를 덮어씀)
```

Python 3만 있으면 되고(워크플로는 3.11), 외부 패키지와 API 키는 필요 없습니다. 테스트와 빌드는 2026-12-24에 Python 3.12로 돌려 확인했고, 수집은 GitHub Actions 실행 기록으로 확인했습니다.

## 더 보기

| 문서 | 내용 |
|---|---|
| [프로젝트&nbsp;기록&nbsp;전체](docs/프로젝트_기록.md) | 이전 README 전체 (기능 표 · 동작 구조 · 기술 선택 Q&A · 파일 구조 · 배운 점) |
| [질문별&nbsp;답&nbsp;고치기](docs/프로젝트_기록.md#질문별-답-고치기) | `data/answers.json`을 고치는 순서. 그 파일 첫머리의 설명이 가리키는 절 |
| [기술&nbsp;선택&nbsp;Q&A](docs/프로젝트_기록.md#왜-이렇게-만들었나--기술-선택-qa) | 정적 사이트 · GitHub Actions · PubMed · 키 없는 번역 · 표준 라이브러리를 고른 이유 |
| [정리한&nbsp;방법](https://moriochoradio.github.io/sauna-science-hub/#how) | 사이트에 적어 둔 답 정리 방법과 등급 기준 |

<sub>논문 정보와 초록: PubMed(미국 국립의학도서관) E-utilities · 한국어 제목과 초록은 기계번역 · 정보 제공이 목적이며 의학적 조언이 아님 · 코드 [MIT License](LICENSE) · [가져온 자료의 조건](THIRD_PARTY_NOTICES.md)</sub>
