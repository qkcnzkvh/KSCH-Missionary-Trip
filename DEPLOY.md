# Render 무료 서버로 배포하기

구성: 브라우저 → Render(한 컨테이너: Next.js + FastAPI) → Firebase Firestore (DB, 사진·PDF 포함)

## 준비물
- GitHub 저장소 (이 프로젝트가 올라가 있음)
- Firebase 서비스 계정 키 파일 `secrets/firebase-key.json` (이미 있음)
- Render 계정 (https://render.com, GitHub 로 가입하면 카드 불필요)

## 1. Render 에서 서비스 만들기
1. Render 대시보드 → **New +** → **Web Service** → GitHub 저장소 연결
2. 설정
   - Language: **Docker** (저장소 맨 위의 `Dockerfile` 을 자동 사용)
   - Branch: `main`
   - Instance Type: **Free**
   - Region: 가까운 곳 (Singapore 권장)
3. **Advanced → Health Check Path**: `/api/v1/health`

## 2. 환경변수 (Environment)
| 이름 | 값 |
|---|---|
| `FIREBASE_PROJECT_ID` | 내 Firebase 프로젝트 ID (콘솔 > 프로젝트 설정) |
| `GOOGLE_APPLICATION_CREDENTIALS` | `/etc/secrets/firebase-key.json` |
| `JWT_SECRET` | 긴 랜덤 문자열 (로컬 `.env` 와 같은 값 써도 됨) |
| `GEMINI_API_KEY` | Gemini 키 |
| `GEMINI_MODEL` | `gemini-3.5-flash` |
| `ADMIN_PHONE` / `ADMIN_PASSWORD` / `ADMIN_NAME` | 마스터 계정 (비밀번호 4자리 숫자) |
| `TIMEZONE` | `Asia/Seoul` |

`DEMO_*` 는 넣지 마세요(운영에서는 비워 둡니다).

## 3. 서비스 계정 키 넣기 (환경변수 한 줄)
여러 줄 파일을 붙여 넣다가 깨지는 일을 피하려고 키를 base64 한 줄로 넣습니다.

```bash
base64 -i secrets/firebase-key.json | tr -d '\n' | pbcopy
```

복사한 값을 Render 환경변수 `FIREBASE_KEY_B64` 에 붙여 넣습니다. (이 방식이면 `GOOGLE_APPLICATION_CREDENTIALS` 와 Secret File 은 필요 없습니다.)

### (대안) Secret File
Environment → **Secret Files** → Add
- Filename: `firebase-key.json`
- Contents: `secrets/firebase-key.json` 파일의 내용을 붙여 넣기 (Render 화면에만 붙여 넣으세요)

## 4. 배포 후 확인
- `https://<서비스이름>.onrender.com/api/v1/health` → `{"status":"ok","database":"ok"}`
- 마스터 전화번호/비밀번호로 로그인

## 5. 무료 서버의 잠자기 막기
무료 서비스는 15분 동안 요청이 없으면 꺼지고, 다시 켜질 때 30초~1분 걸립니다.
UptimeRobot(무료)에서 **HTTP monitor** 를 만들어 `.../api/v1/health` 를 5분마다 호출하면 깨어 있습니다.

## 6. Firebase 무료(Spark) 한도
읽기 하루 5만 · 쓰기 하루 2만 · 저장 1GiB. 넘으면 그날은 DB 가 멈춥니다.
- 사진은 한 장 900KB 이하로 자동 압축되어 저장되고, PDF 는 5MB 이하만 올릴 수 있습니다.
- 팀원 정보는 서버 메모리에 30초 캐시해 읽기를 줄입니다.
