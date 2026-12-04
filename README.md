# 교회 선교팀 통합 관리 웹 서비스

공지·모임·출석·오늘의 선교(교육 자료)를 한 곳에서 관리하는 모바일 우선 웹 서비스입니다. 화면은 한국어입니다.

![Next.js](https://img.shields.io/badge/Next.js-frontend-000000?logo=nextdotjs&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Firestore](https://img.shields.io/badge/Firestore-DB-FFCA28?logo=firebase&logoColor=black)
![Render](https://img.shields.io/badge/Render-무료%20배포%20완료-46E3B7)

> 이 저장소는 코드와 구조만 공개합니다. 실제 팀원 정보·출석 기록·비밀키는 포함하지 않으며, 로컬 실행 시에는 가상의 데모 데이터가 만들어집니다.

## 목차

[실행](#실행-방법-docker-필요) · [데이터베이스](#데이터베이스-firebase-firestore) · [계정과 등급](#계정) · [디자인](#디자인-기준) · [테스트](#테스트) · [구조](#구조) · [보안](#보안공개-시-주의)

문서: [설계(DESIGN.md)](DESIGN.md) · [배포(DEPLOY.md)](DEPLOY.md) · [프로젝트 개요 (HTML)](https://htmlpreview.github.io/?https://github.com/qkcnzkvh/KSCH-Missionary-Trip/blob/main/docs/overview.html)

## 실행 방법 (Docker 필요)

```bash
cp .env.example .env      # 최초 1회 (JWT_SECRET, ADMIN_PASSWORD 는 꼭 바꾸세요)
docker compose up --build
```

| 용도 | 주소 |
|---|---|
| 프론트엔드 | http://localhost:3000 |
| 백엔드 API 문서 | http://localhost:8001/docs |
| 상태 확인 | http://localhost:8001/api/v1/health |

- 호스트 포트는 8001입니다. (8000은 다른 프로그램과 충돌할 수 있어 변경, 컨테이너 내부 포트는 8000)
- 종료: `docker compose down`

## 데이터베이스 (Firebase Firestore)

데이터는 **Firestore** 에 저장합니다. 화면은 DB에 직접 접근하지 않고, 모든 읽기·쓰기와 권한 검사는 FastAPI 서버가 합니다.
사진 파일도 Firestore 에 저장합니다. (무료 호스팅은 재시작하면 디스크가 비워지기 때문입니다. 사진은 한 장 900KB 이하로 자동 압축)

- **로컬 개발(기본):** `docker compose up` 이 Firestore 에뮬레이터를 함께 켭니다. 프로젝트 ID 는 `ksch-dev`.
  에뮬레이터는 **재시작하면 데이터가 비워지고** 데모 데이터가 다시 만들어집니다. (테스트는 별도 프로젝트 `ksch-test` 를 써서 개발 데이터를 건드리지 않습니다)
- **실제 Firebase 에 연결:**
  1. Firebase 콘솔에서 프로젝트를 만들고 Firestore 를 **프로덕션 모드**로 활성화합니다.
  2. 프로젝트 설정 → 서비스 계정 → "새 비공개 키 생성" 으로 받은 JSON 을 `secrets/firebase-key.json` 에 둡니다. (git 에 올리지 마세요. 채팅·메일에 붙여넣지 마세요)
  3. `.env` 에 `FIREBASE_PROJECT_ID=<프로젝트 ID>` 를 넣고 실행합니다.
     ```bash
     docker compose -f docker-compose.yml -f docker-compose.firebase.yml up -d --force-recreate backend
     ```
  4. 보안 규칙(클라이언트 직접 접근 전체 차단)과 색인을 배포합니다. (Firebase CLI 필요)
     ```bash
     cd firebase && firebase deploy --only firestore --project <프로젝트 ID>
     ```
- 무료 요금제(Spark)는 하루 읽기 5만 건 제한이 있습니다. 출석부·출석 현황처럼 여러 문서를 읽는 화면이 많으면 Blaze 요금제가 필요할 수 있습니다.

## 계정

로그인은 **전화번호 + 비밀번호**입니다.

| 계정 | 전화번호 | 비밀번호 |
|---|---|---|
| 최상위 관리자 | `.env` 의 `ADMIN_PHONE` | `.env` 의 `ADMIN_PASSWORD` |
| 데모 팀원 | `.env` 의 `DEMO_PHONE` | `.env` 의 `DEMO_PASSWORD` (숫자 4자리) |
| 데모 관리자 | `.env` 의 `DEMO_ADMIN_PHONE` | `.env` 의 `DEMO_ADMIN_PASSWORD` (숫자 4자리) |

- 전화번호·비밀번호 값은 `.env.example` 의 예시를 참고해 직접 정하세요. 예시 값을 운영에 그대로 쓰지 마세요.
- 서버 시작 시 계정이 없으면 자동 생성됩니다.
- 로그인 화면의 **"팀원 데모로 체험하기" / "관리자 데모로 체험하기"** 버튼으로 한 번에 로그인할 수 있습니다.
- 데모 계정과 샘플 공지·모임·출석 기록은 `DEMO_PHONE` / `DEMO_PASSWORD` 가 설정된 경우에만 만들어집니다.
  **실제 운영 환경에서는 `DEMO_*` 값을 모두 비워 두세요.** (비우면 데모 버튼도 사라집니다)
  특히 관리자 데모 계정은 모든 관리 기능을 쓸 수 있고 로그인 화면에 안내되므로 운영에서 켜 두면 위험합니다.
- `.env` 를 바꾼 뒤에는 `docker compose up -d --force-recreate backend` 로 컨테이너를 다시 만들어야 반영됩니다.
- 새로 가입한 팀원은 마스터 이상이 `/admin/members` 에서 승인해야 로그인할 수 있습니다.

### 등급

| 등급 | 할 수 있는 일 |
|---|---|
| 팀원 | 공지·모임·오늘의 선교 보기 |
| 중간 관리자 | 모임·공지·오늘의 선교 관리, 오늘·예정 모임 출석 체크 |
| 마스터 | 팀원 승인·등급 변경, 전화번호 열람, 지난 모임 출석 수정 |
| 관리자(owner) | 마스터의 모든 권한. 출석부·출석 현황에서는 숨겨지며, 웹에서는 지정·변경할 수 없고 서버 시작 시 `ADMIN_PHONE` 계정에만 부여됩니다 |

### 팀원 명단 미리 등록

출석 기록을 먼저 옮겨 두고 싶을 때는 이름만 있는 명단을 올릴 수 있습니다. (`backend/scripts/import_attendance.py`, 기본은 확인만 하는 dry-run이고 `--apply`를 붙여야 저장합니다)
같은 이름으로 가입하면 기존 기록이 연결되고, 마스터가 승인하면 사용할 수 있습니다. 입력 JSON 파일은 개인정보이므로 저장소에 올리지 않습니다.

## 디자인 기준

[frontend-craft](https://github.com/nattergabriel/frontend-craft) 의 점검 기준을 따릅니다.
터치 영역 44px 이상, 글자 14px 이상(입력창 16px), 본문 대비 4.5:1 이상, 키보드 포커스 표시,
상태는 색과 글자를 함께 사용. 공통 컴포넌트는 `frontend/src/components/ui.tsx` 에서 관리합니다.

## 오늘의 선교 사진

사진은 Firestore에 저장합니다(위 데이터베이스 항목 참고). 업로드 시 JPEG/PNG/WebP만 허용하고, 위치정보(EXIF)는 제거하며 긴 변 2000px로 줄이고 한 장 900KB 이하로 압축합니다.
로컬 개발용 `uploads_data` 볼륨은 `docker compose down -v` 로 지우면 함께 삭제됩니다.

## 테스트

```bash
docker compose exec backend pytest -q
```

## 구조

```
backend/   FastAPI (app/core 설정·보안, app/db Firestore 저장소, app/schemas, app/routers 기능별 API, app/services, tests)
frontend/  Next.js (src/app 페이지, src/components, src/lib)
docker-compose.yml  firestore(에뮬레이터) / backend / frontend
firebase/            Firestore 보안 규칙·색인 (실제 Firebase 배포용)
docker-compose.firebase.yml  실제 Firebase 에 연결할 때 쓰는 설정
```

## 보안·공개 시 주의

- `.env`, `secrets/` 는 `.gitignore` 에 들어 있습니다. 비밀키를 커밋하거나 채팅·메일에 붙여넣지 마세요.
- 운영 환경에서는 `JWT_SECRET` 을 긴 랜덤 문자열로 바꾸고 `DEMO_*` 를 비워 두세요.
- 취약점을 발견하면 공개 이슈 대신 저장소 소유자에게 비공개로 알려 주세요.
