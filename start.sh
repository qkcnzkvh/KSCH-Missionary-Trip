#!/bin/sh
# 백엔드(내부 8000)를 띄우고, 준비되면 프런트를 PORT(기본 10000)로 엽니다. 하나라도 죽으면 컨테이너를 종료해 재시작되게 합니다.
cd /app/backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 &
API_PID=$!

cd /app/web
HOSTNAME=0.0.0.0 PORT="${PORT:-10000}" node server.js &
WEB_PID=$!

trap 'kill $API_PID $WEB_PID 2>/dev/null' TERM INT
while kill -0 $API_PID 2>/dev/null && kill -0 $WEB_PID 2>/dev/null; do sleep 2; done
kill $API_PID $WEB_PID 2>/dev/null
exit 1
