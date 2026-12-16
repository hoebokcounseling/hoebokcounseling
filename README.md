# 회복상담교육 뉴스 — 설치·운영 안내

뉴스와이어 보도자료를 분야별로 하루 2건씩 자동으로 싣는 인터넷신문 홈페이지입니다.
호스팅비는 0원(GitHub + Cloudflare Pages 무료)이고, 도메인 값만 듭니다.

## 어떻게 돌아가나

1. GitHub가 하루 5번(한국 시간 06·10·14·18·22시) 자동으로 뉴스와이어 RSS를 확인합니다.
2. 분야마다 그날 2건이 찰 때까지 새 보도자료를 `data/articles.json`에 추가합니다.
3. `site/` 폴더에 홈페이지를 새로 만들어 저장합니다.
4. Cloudflare Pages가 바뀐 내용을 알아채고 홈페이지에 반영합니다.

사람이 할 일은 **교육원 소식**을 가끔 올리는 것뿐입니다.

| 메뉴 | 가져오는 곳 |
|---|---|
| 상담·심리 | 뉴스와이어 건강·사회·교육·전체 중 상담 관련 단어가 들어간 것 |
| 교육·진로 | 뉴스와이어 교육 |
| 사회·복지 | 뉴스와이어 사회 |
| IT·디지털 | 뉴스와이어 IT |
| 교육원 소식 | 관리자 화면에서 직접 작성 |

보도자료는 RSS가 주는 제목·요약·썸네일만 싣고, 기사마다 출처 표시와 **원문 전체 보기** 링크를 붙입니다. 내용은 고치지 않습니다.

---

## 처음 한 번만 하는 설정

### 1. GitHub에 올리기
1. github.com 가입 → 오른쪽 위 **+** → **New repository**
2. 이름 예: `hoebok-news` → **Create repository**
3. **uploading an existing file** 을 눌러 이 폴더의 파일을 모두 끌어다 놓고 **Commit changes**
4. 저장소 첫 화면에 `.github` 폴더와 `.pages.yml` 파일이 보이는지 확인하세요.
   점(.)으로 시작하는 파일은 컴퓨터에서 숨김 파일이라 빠지는 경우가 있습니다.
   빠졌다면 **Add file → Create new file** 에서 이름 칸에 `.github/workflows/update.yml` 을 적고 내용을 붙여 넣으세요(`.pages.yml` 도 같은 방법).

### 2. 자동 업데이트 첫 실행
1. 저장소 위쪽 **Actions** 탭 → 사용 허락 버튼이 나오면 누르기
2. 왼쪽 **자동 업데이트** → **Run workflow** → 초록 버튼
3. 1분쯤 뒤 초록 체크가 뜨면 `site/` 폴더가 생깁니다.
   빨간 X가 뜨고 push 권한 오류가 보이면: **Settings → Actions → General → Workflow permissions → Read and write permissions** 로 바꾸고 다시 실행

### 3. Cloudflare Pages로 공개
1. dash.cloudflare.com 가입 → **Workers & Pages** → **Create** → **Pages** 탭 → **Connect to Git**
2. GitHub 연결 → `hoebok-news` 선택
3. 빌드 설정
   - Framework preset: **None**
   - Build command: **비워 두기**
   - Build output directory: **site**
4. **Save and Deploy** → `○○○.pages.dev` 주소로 홈페이지가 열립니다.

### 4. 도메인 연결
1. 도메인 구입(신문 등록 서류에 '도메인 등록 확인증'이 필요합니다)
2. Cloudflare Pages 프로젝트 → **Custom domains** → 도메인 입력 → 안내대로 연결
3. GitHub에서 `config.json` 을 열어 `"site_url"` 을 새 주소로 바꾸기(예: `https://hoebok.kr`)

### 5. 관리자 화면(교육원 소식·하단 등록정보)
1. app.pagescms.org 접속 → **Sign in with GitHub**
2. `hoebok-news` 저장소 선택
3. 왼쪽 메뉴
   - **교육원 소식**: 새 글 쓰기·사진 올리기·숨기기
   - **하단 등록정보**: 신문 등록증이 나오면 등록번호, 발행인 등을 채우기
4. 저장하면 1~2분 뒤 홈페이지에 반영됩니다.

---

## 자주 바꿀 만한 것 (`config.json`)

| 항목 | 뜻 |
|---|---|
| `per_category_per_day` | 분야별 하루 최대 건수 (기본 2) |
| `home_per_category` | 첫 화면 분야별로 보여 줄 건수 (기본 4) |
| `keep_per_category` | 분야별로 보관할 최대 건수 (기본 300, 넘으면 오래된 것부터 지움) |
| `categories[].keywords` | 이 단어가 들어간 보도자료만 가져옴 (비우면 전부) |
| `exclude_keywords` | 이 단어가 들어간 보도자료는 어느 분야에도 싣지 않음 |

## 문제가 생기면
- **새 기사가 안 올라옴**: Actions 탭에서 최근 실행 기록 확인. 자동 실행이 꺼져 있으면 다시 켜고 **Run workflow**
- **특정 기사를 내리고 싶음**: `data/articles.json` 에서 그 기사 덩어리를 지우고 저장 → Actions에서 **Run workflow**
- **뉴스와이어에서 삭제·수정 요청이 옴**: 약관상 24시간 안에 따라야 합니다. 위 방법으로 바로 내리세요.

## 꼭 지킬 것
- 뉴스와이어 이용약관: 보도자료는 고치지 않고, 출처와 원문 링크를 표시합니다. **상업적 목적의 이용은 뉴스와이어의 사전 동의가 필요**하므로 운영 전에 뉴스와이어(02-737-3600)에 문의하세요.
- 다른 언론사 기사는 싣지 않습니다(저작권 침해).
