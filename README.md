# 배당락사이클연구소 — GitHub Pages 자동 동기화 패키지

Google Sheets(`배당락사이클연구소 연구 데이터베이스`)의 최신 데이터를 매주 **일요일 02:00 KST**에 자동으로 `data.js`로 갱신하여 GitHub Pages 대시보드에 반영하는 정적 배포 패키지입니다.

## 포함된 파일

- `index.html` — 반응형 한국어 대시보드 (`./data.js`의 `window.DB_DATA` 사용)
- `data.js` — 초기 생성된 연구 데이터 파일 (2020-01-02 ~ 최신 거래일, 배당이력 25건 등)
- `scripts/sync_sheet.py` — 외부 패키지 없이 Python 3 표준 라이브러리만으로 공개 시트 CSV를 읽어 `data.js`를 갱신하는 스크립트
- `.github/workflows/sync.yml` — 매주 일요일 02:00 KST(토요일 17:00 UTC) 자동 실행 + 수동 실행(`workflow_dispatch`) 워크플로
- `README.md` — 배포 및 자동 동기화 설정 안내

---

## 4단계 설치 가이드

### 1단계: Google Sheet 공개 읽기 설정
1. [배당락사이클연구소 연구 데이터베이스](https://docs.google.com/spreadsheets/d/17n6Je1q_XR_PfhKAs_CaawG0Rwmvt3UfMpACo__bOY0/edit)를 엽니다.
2. 오른쪽 위 **공유** 버튼을 클릭합니다.
3. **일반 액세스**를 **링크가 있는 모든 사용자** → 권한은 **뷰어(Viewer)**로 변경한 뒤 **완료**를 누릅니다.
   > ⚠️ **편집자**가 아니라 반드시 **뷰어**로 설정하세요. GitHub Actions가 시트를 읽기만 합니다.

### 2단계: 무료 Public GitHub 저장소 생성 및 파일 업로드
1. GitHub에 로그인하고 **New repository**를 클릭합니다.
2. 저장소 이름(예: `dividend-cycle-lab`)을 입력하고 **Public**으로 선택한 뒤 **Create repository**를 누릅니다.
3. 압축을 푼 폴더 안의 파일들을 모두 저장소에 업로드합니다.
   - **중요**: `.github/workflows/sync.yml`과 `scripts/sync_sheet.py`의 **폴더 경로가 그대로 유지**되어야 합니다.
   - **웹 업로드(추천 방법)**:
     - `index.html`, `data.js`, `README.md`는 드래그 앤 드롭으로 바로 업로드합니다.
     - `.github/workflows/sync.yml`은 숨김 폴더(`.github`)라 브라우저 드래그 앤 드롭에서 빠질 수 있으므로, 저장소 상단 **Add file → Create new file**에서 파일명 칸에 `.github/workflows/sync.yml`을 직접 입력하고 내용을 붙여 넣어 커밋하면 가장 안전합니다.
     - `scripts/sync_sheet.py` 역시 **Add file → Create new file**에서 `scripts/sync_sheet.py`를 입력하거나 폴더째 업로드합니다.
   - Git 명령어를 사용할 경우 저장소 루트에서 모든 파일(`.github/` 포함)을 그대로 커밋·푸시하면 됩니다.

### 3단계: GitHub Pages 활성화
1. 저장소의 **Settings** → 왼쪽 메뉴 **Pages**로 이동합니다.
2. **Build and deployment** → **Source**를 **Deploy from a branch**로 선택합니다.
3. **Branch**를 **`main`** / **`/ (root)`**로 선택하고 **Save**를 클릭합니다.
4. 1~2분 뒤 상단에 표시되는 주소(`https://<아이디>.github.io/<저장소이름>/`)로 대시보드를 열 수 있습니다.

### 4단계: GitHub Actions 쓰기 권한 활성화 및 최초 실행 확인
1. 저장소의 **Settings** → 왼쪽 메뉴 **Actions** → **General**로 이동합니다.
2. 화면 아래쪽 **Workflow permissions**에서 **Read and write permissions**를 선택하고 **Save**를 클릭합니다.
3. 저장소 상단 **Actions** 탭 → 왼쪽 **Sync Google Sheet to data.js** 워크플로를 선택합니다.
4. 오른쪽 **Run workflow** → 초록색 **Run workflow** 버튼을 눌러 수동 실행이 성공(녹색 체크)하는지 확인합니다.
   - 이후 매주 **일요일 02:00 KST**마다 자동으로 `data.js`가 변경되었을 때만 커밋·푸시되며, GitHub Pages도 자동 재배포됩니다.

---

## 참고 사항
- `scripts/sync_sheet.py`는 Google Sheet를 절대 수정하지 않습니다(읽기 전용).
- 시트의 `일별주가`, `배당이력`, `연구현황`, `과거패턴분석`, `반등전략_ABCD` 탭을 읽어 `data.js`를 생성합니다.
- 로컬에서 직접 테스트하려면 아래 명령어를 실행하세요:
  ```bash
  python3 scripts/sync_sheet.py --output data.js
  ```
