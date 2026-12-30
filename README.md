# 채용공고 모니터링 (삼성 · SK · LG · 현대차 · 기아차 · 한화 · 네이버 · 카카오)

여러 기업 채용 페이지를 매일 자동으로 크롤링하고, **검색어에 맞는 공고만** 한곳에 모아
아이폰 등 어디서나 웹으로 볼 수 있는 도구입니다.

현재 지원 포털: **삼성, SK, LG, 현대차, 기아차, 한화, 네이버, 카카오** (두나무는 추후 추가 예정)

## 구조

```
job-crawler/
├── config.json                 # ⭐ 검색어/대상 회사 설정 (여기만 편집)
├── requirements.txt
├── crawler/                    # 파이썬 크롤러
│   ├── utils.py                # 설정 로드, 검색어 매칭, 병합, 마감 공고 삭제, 저장
│   ├── crawler_sk.py           # SK (JSON API)
│   ├── crawler_samsung.py      # 삼성 (HTML 파싱)
│   ├── crawler_lg.py           # LG (JSON API, 세션 쿠키)
│   ├── crawler_hyundai.py      # 현대차 (JSON API)
│   ├── crawler_kia.py          # 기아차 (JSON API)
│   ├── crawler_hanwha.py       # 한화 (JSON API, rcRecruit/search-rcrt)
│   ├── crawler_naver.py        # 네이버 (JSON API)
│   ├── crawler_kakao.py        # 카카오 (JSON API, 직군별 조회)
│   └── run.py                  # 실행 진입점 (검색어 필터, 실패 처리)
├── docs/                       # 대시보드 (GitHub Pages가 이 폴더를 서빙)
│   ├── index.html
│   ├── css/style.css
│   ├── js/main.js
│   └── data/jobs.json          # 크롤러가 생성하는 결과 데이터
└── .github/workflows/crawl.yml # 매일 자동 크롤링
```

## 1. 검색어 설정 (config.json)

코드를 건드리지 않고 이 파일만 수정하면 됩니다.

```json
{
  "keywords": ["회계", "세무", "재무"],   // 수집할 검색어. []로 비우면 전체 수집
  "keyword_match": "any",                 // "any"=하나라도 포함 / "all"=모두 포함
  "case_sensitive": false,                // 대소문자 구분 여부
  "companies": {                          // 끌 회사는 false
    "samsung": true, "sk": true,
    "lg": true, "hyundai": true, "kia": true,
    "hanwha": true, "naver": true, "kakao": true
  },
  "max_pages": 5,                         // 회사별 최대 크롤링 페이지 수
  "delete_after_days": 3,                 // 마감일로부터 이 일수가 지나면 자동 삭제
  "output_path": "docs/data/jobs.json"    // 결과 저장 위치 (변경 불필요)
}
```

> 검색어는 **크롤링 시점**에 제목에 적용됩니다. 매칭되는 공고만 저장되므로
> 데이터가 가볍게 유지되고 대시보드가 빠릅니다.

**중복 판별과 자동 삭제**

- 공고는 제목이 아니라 **채용 사이트의 공고 고유번호**로 구분합니다. 같은 제목의 재공고는
  새 공고로 추가되고, 기존 공고의 제목·마감일이 바뀌면 최신 값으로 갱신됩니다.
- 마감일 + 3일까지 보관하고 그다음 날 수집 때 삭제합니다. (예: 7/31 마감 → 8/3까지 보관, 8/4 삭제)
- 마감일이 없는 상시채용 공고는 자동 삭제되지 않습니다.

## 2. 로컬에서 실행 / 미리보기

```bash
pip install -r requirements.txt

# 크롤링 (docs/data/jobs.json 생성·갱신)
python -m crawler.run

# 대시보드 미리보기 → 브라우저에서 http://127.0.0.1:8000
cd docs
python -m http.server 8000
```

## 3. 클라우드 자동실행 + 아이폰에서 보기 (무료)

GitHub만 있으면 **비용 없이** 매일 자동 크롤링 + 아이폰 조회가 됩니다.

1. **GitHub에 저장소 생성 후 이 폴더를 push**
2. **Actions 활성화**: 저장소 `Actions` 탭에서 워크플로 사용 허용
   - 매일 오전 9시(KST) 자동 실행, `Run workflow` 버튼으로 수동 실행도 가능
   - 실행되면 `docs/data/jobs.json`이 자동 갱신·커밋됩니다
3. **GitHub Pages 활성화**: `Settings → Pages`
   - Source: `Deploy from a branch`
   - Branch: `main` / 폴더: `/docs` 선택 후 저장
4. 잠시 후 발급되는 주소(`https://<사용자명>.github.io/<저장소명>/`)를
   **아이폰 사파리 즐겨찾기 또는 홈 화면에 추가**하면 끝.

> 확인완료·책갈피 상태는 보는 기기(브라우저)에 저장됩니다.

## 4. 수집 실패 알림

회사 하나가 실패해도 나머지 회사의 공고는 정상적으로 저장되고, 실패는 두 곳에서 알려줍니다.

- **GitHub 메일**: 자동 실행이 '실패'로 표시되고 GitHub가 메일을 보냅니다.
  메일이 오지 않으면 GitHub `Settings → Notifications → Actions` 설정을 확인하세요.
- **대시보드 상단 경고**: 실패한 회사와 사유를 표시합니다. 48시간 넘게 갱신되지 않은 경우
  (자동 실행 자체가 멈춘 경우)에도 표시합니다.

> 접속 실패뿐 아니라 **받은 공고가 0건**일 때도 알립니다. 실제로 공고가 없는 날일 수도 있으니
> 해당 채용 사이트를 한 번 확인해 보세요.

## 5. 새 포털 추가 방법 (두나무 등)

1. `crawler/crawler_<회사>.py` 생성 — 기존 `crawler_sk.py`(API) 또는
   `crawler_samsung.py`(HTML)를 복사해 응답 구조에 맞게 수정
   - `crawl(config)`는 공고를 한 건씩 `yield` (해석하지 못한 건은 `None`)
   - 표준 형식: `{id, source_id, company, title, url, posted_date, end_date}`
   - `source_id`는 채용 사이트의 공고 고유번호, `id`는 `make_job_id(회사, 고유번호)`로 생성
   - 검색어 필터·중복 제거·오류 처리는 `run.py`가 하므로 예외를 잡지 말고 그대로 둠
2. `crawler/run.py`의 `CRAWLERS` 딕셔너리에 모듈을 한 줄 등록
3. `config.json`의 `companies`에 회사 키 추가
4. `docs/index.html`의 회사 필터 `<option>`과 `docs/js/main.js`의
   `getCompanyBadgeClass` 매핑에 회사 추가 (배지 색은 `style.css`에 정의)
