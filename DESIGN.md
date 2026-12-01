> 참고: 이 문서는 초기 설계안입니다. 현재 구현은 DB 로 Firebase Firestore 를 쓰고, AI 도우미(LLM) 기능은 제거했으며 그 자리에 '사역' 화면이 있습니다. 최신 내용은 README.md 와 docs/overview.html 을 따릅니다.

# 교회 선교팀 통합 관리 웹 서비스 — 설계안 (v0.1)

> 이 문서는 **설계 제안**입니다. 승인 후 기능별로 단계 개발합니다.

## 1. 기술 스택 제안

| 영역 | 선택 | 이유 |
|---|---|---|
| 프론트엔드 | Next.js (React + TypeScript) + Tailwind CSS | 반응형 UI 빠르게 구현, 모바일/PC 대응 |
| 백엔드 | FastAPI (Python) | 자동 API 문서(Swagger), OpenAI 연동·RAG 구현 용이 |
| DB | PostgreSQL + pgvector | 영구 저장 + AI 자료 검색(임베딩)을 한 DB에서 처리 |
| ORM/마이그레이션 | SQLAlchemy + Alembic | 스키마 변경 이력 관리 |
| 인증 | JWT (httpOnly 쿠키) + bcrypt 해시 | XSS로부터 토큰 보호 |
| AI | OpenAI API (채팅 + 임베딩) | 서버에서만 호출, 키는 환경변수 |
| 개발 환경 | Docker Compose (db, backend, frontend) | 한 명령으로 실행 |

> 초기 단계 단순화를 원하면 DB를 SQLite로 시작하고 AI 단계에서 PostgreSQL로 전환할 수도 있습니다(비추천: 이중 작업).

## 2. 시스템 구조

```
[브라우저: PC/모바일]
      │ HTTPS
[Next.js 프론트엔드]  ── 화면, 폼, 라우트 가드(UX용)
      │ REST API (JSON, 쿠키 인증)
[FastAPI 백엔드]
  ├─ routers/     (auth, users, notices, meetings, attendance, absences, education, ai, admin)
  ├─ services/    비즈니스 로직 (권한·상태 규칙)
  ├─ models/      SQLAlchemy 모델
  ├─ schemas/     요청/응답 검증 (Pydantic)
  ├─ core/        설정(env), 보안, 의존성(get_current_user, require_admin)
  └─ ai/          청킹, 임베딩, 검색, 프롬프트, OpenAI 클라이언트
      │
[PostgreSQL + pgvector]        [OpenAI API]
```

원칙
- **권한 검증은 백엔드 의존성(`require_admin`)으로 강제**. 프론트 가드는 UX 용도일 뿐.
- 기능별 모듈 분리(라우터/서비스/모델이 기능 단위로 대응) → 기능 추가 시 모듈만 추가.
- 비밀값(`OPENAI_API_KEY`, `JWT_SECRET`, `DATABASE_URL`)은 `.env`, 저장소에는 `.env.example`만.

## 3. 데이터베이스 설계

### users
`id, email(unique), password_hash, name, phone, role(member|admin), status(pending|active|disabled), created_at`

### notices / notice_reads
- notices: `id, title, content, is_pinned, author_id→users, created_at, updated_at`
- notice_reads: `id, notice_id, user_id, read_at` — unique(notice_id, user_id) → 공지 확인 여부

### meetings / attendances
- meetings: `id, title, date, start_time, location, description, created_by`
- attendances: `id, meeting_id, user_id, status(present|late|absent), note, checked_by, checked_at` — unique(meeting_id, user_id)

### absence_requests
`id, user_id, meeting_id(nullable), absence_date, reason, status(submitted|confirmed), confirmed_by, created_at`

### education_posts / education_photos / education_checks  (교육 자료: 영상이 아니라 **사진**)
- education_posts: `id, title, description, created_by, created_at`
- education_photos: `id, post_id, file_name, content_type, size, sort_order` — 한 교육 자료에 사진 여러 장
- education_checks: `id, post_id, user_id, checked_at` — unique(post_id, user_id) → 팀원의 "확인 완료" 여부
  (사진 파일은 서버 디스크(Docker 볼륨)에 저장하고 DB 에는 파일 정보만 저장. 로그인한 사용자만 볼 수 있도록 API 를 거쳐 제공)

### AI 관련
- ai_documents: `id, title, source_type(notice|meeting|manual), source_id, content, is_active, created_at` — 관리자가 등록한 자료 + 공지/모임에서 자동 동기화
- ai_chunks: `id, document_id, chunk_text, embedding vector(1536)`
- ai_chat_logs: `id, user_id, question, answer, grounded(bool), sources(json), created_at`
- ai_settings: `key, value` (예: 유사도 임계값, 모델명, 서비스 on/off)

## 4. 페이지 구성 (반응형: 모바일 하단 탭 / PC 사이드바)

**공통**: `/login`, `/signup`

**팀원**
- `/` 홈(최근 공지, 다음 모임, 미확인 공지 수)
- `/notices`, `/notices/[id]` (열람 시 확인 처리)
- `/meetings` (모임 일정, 내 출석 상태)
- `/absences`, `/absences/new` (불참 제출/내역)
- `/education` (교육 사진 목록·상세, 확인 완료 체크)
- `/assistant` (AI 도우미 채팅)
- `/me` (내 정보 수정)

**관리자** (`/admin/*`)
- `/admin/members` 회원 승인·권한·비활성화
- `/admin/notices` 작성/수정/삭제 + 확인 현황
- `/admin/meetings` 모임 생성, `/admin/meetings/[id]/attendance` 출석 체크
- `/admin/attendance` 출석 현황 통계
- `/admin/absences` 불참 사유 확인
- `/admin/education` 사진 업로드·관리 + 확인 현황
- `/admin/ai` 자료 관리, 질문 로그, 설정

## 5. API 목록 (`/api/v1`)

**Auth/Users**
- POST `/auth/signup`, `/auth/login`, `/auth/logout` · GET `/auth/me`
- PATCH `/users/me` · POST `/users/me/password`
- (관리자) GET `/admin/users`, PATCH `/admin/users/{id}` (role/status)

**Notices**
- GET `/notices`, GET `/notices/{id}`, POST `/notices/{id}/read`
- (관리자) POST `/notices`, PATCH/DELETE `/notices/{id}`, GET `/admin/notices/{id}/reads`

**Meetings/Attendance**
- GET `/meetings`, GET `/meetings/{id}`, GET `/attendance/me`
- (관리자) POST `/meetings`, PATCH/DELETE `/meetings/{id}`
- (관리자) PUT `/meetings/{id}/attendance` (일괄 저장), GET `/admin/attendance/summary`

**Absences**
- POST `/absences`, GET `/absences/me`, DELETE `/absences/{id}` (미확인 건만)
- (관리자) GET `/admin/absences`, PATCH `/admin/absences/{id}/confirm`

**Education (사진)**
- GET `/education`, GET `/education/{id}`, GET `/education/photos/{photo_id}` (사진 파일), PUT `/education/{id}/check` (확인 완료)
- (관리자) POST `/education` (사진 업로드, multipart), PATCH/DELETE `/education/{id}`, GET `/admin/education/{id}/checks`
- 업로드 보안: 허용 형식(JPEG·PNG·WebP)만, 파일당·요청당 용량 제한, 저장 파일명은 서버가 새로 생성

**AI**
- POST `/ai/chat` (질문 → 답변 + 근거 출처)
- (관리자) GET/POST/PATCH/DELETE `/admin/ai/documents`, POST `/admin/ai/reindex`, GET `/admin/ai/logs`, GET/PUT `/admin/ai/settings`

## 6. AI 선교팀 도우미 동작 방식 (RAG)

1. 질문 임베딩 → `ai_chunks`에서 유사 청크 top-k 검색
2. 최고 유사도가 임계값 미만 → **LLM 호출 없이** "등록된 자료에서 확인되지 않습니다. 선교팀 담당자에게 문의해 주세요." 반환
3. 임계값 이상 → 검색된 자료만 컨텍스트로 제공, 시스템 프롬프트로 "자료에 없는 내용은 답하지 말고 확인 필요라고 안내" 강제, 답변에 출처 표시
4. 모든 질문/답변 `ai_chat_logs` 기록(관리자 점검용)
- 팀원이 읽을 수 있는 자료만 검색 대상으로 제한(개인정보·출석 데이터는 AI 자료에 포함하지 않음)

## 7. 보안 기본 사항
- 비밀번호 bcrypt, 로그인 시도 제한(rate limit), CORS 제한, 입력 검증
- 팀원은 **본인 데이터만** 조회/수정 (백엔드에서 user_id 강제)
- 관리자 API는 전부 `require_admin`
- AI 호출은 백엔드 전용, 질문 길이·호출 횟수 제한

## 8. 개발 단계 계획

| 단계 | 내용 |
|---|---|
| 0 | 프로젝트 골격, Docker Compose, DB 연결, 공통 레이아웃 |
| 1 | 회원/인증/권한 + 관리자 회원 관리 |
| 2 | 공지사항 + 확인 여부 |
| 3 | 모임·출석 관리 |
| 4 | 불참 사유 제출/확인 |
| 5 | 교육 사진 (업로드·열람·확인 완료) |
| 6 | AI 선교팀 도우미 (RAG) |
| 7 | 다듬기: 반응형 점검, 보안 점검, 배포 가이드 |

각 단계 종료 시 변경 파일, 구현 내용, 실행 방법, 테스트 방법을 정리합니다.

## 9. 확인이 필요한 사항
1. 회원가입 방식: 즉시 가입 vs **관리자 승인 후 활성화**(교회 내부용이면 승인제 권장)
2. 첫 관리자 계정: 환경변수/시드 스크립트로 생성(권장)
3. 교육 사진 확인 완료: 팀원이 "확인 완료" 버튼을 누르는 방식으로 충분한지 (사진 한 묶음에 여러 장 가능)
4. 배포 계획: 로컬/내부 PC, 클라우드(예: Vercel+Railway), 미정 중 무엇인지
5. 이 기술 스택(Next.js + FastAPI + PostgreSQL)으로 진행해도 되는지
