# 배포용: 프런트(Next.js)와 백엔드(FastAPI)를 한 컨테이너로 실행합니다. (Render 무료 서버용)
#   브라우저 → Next(PORT) → /api/* 를 같은 컨테이너의 FastAPI(8000)로 전달

# 1) 프런트 빌드
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend/ ./
ENV NEXT_STANDALONE=1 BACKEND_URL=http://127.0.0.1:8000 NEXT_TELEMETRY_DISABLED=1
RUN npm run build

# 2) 실행 이미지: 파이썬 + node 실행 파일
FROM python:3.12-slim
WORKDIR /app
COPY --from=web /usr/local/bin/node /usr/local/bin/node
COPY backend/requirements.txt ./backend/
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ ./backend/
COPY --from=web /web/.next/standalone ./web
COPY --from=web /web/.next/static ./web/.next/static
COPY --from=web /web/public ./web/public
COPY start.sh ./
# 보안: 서버를 root 가 아닌 일반 사용자로 실행합니다. (프로그램에 결함이 있어도 컨테이너 전체 권한을 주지 않기 위함)
RUN useradd --system --uid 10001 --home-dir /app app && chown -R app:app /app
USER app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 COOKIE_SECURE=true
CMD ["sh", "start.sh"]
