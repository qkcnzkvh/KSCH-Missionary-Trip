// 보안 헤더: 다른 사이트가 이 앱을 액자(iframe)로 감싸 클릭을 가로채는 것, 파일 종류 추측, 불필요한 권한 사용을 막습니다.
// Next 는 화면을 그리려고 인라인 스크립트를 쓰므로 script-src 에 'unsafe-inline' 이 필요합니다. (개발 모드는 eval 도 필요)
const isDev = process.env.NODE_ENV !== "production";
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "connect-src 'self'",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "object-src 'none'",
].join("; ");
const securityHeaders = [
  { key: "Content-Security-Policy", value: csp },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=()" },
];

/** @type {import('next').NextConfig} */
const nextConfig = {
  devIndicators: false, // 개발 모드 표시가 모바일 하단 탭을 가리지 않도록
  compress: false, // AI 답변(SSE)이 모아졌다 한꺼번에 나가지 않고 바로 흘러가도록
  // 배포(Docker)에서는 서버 실행에 필요한 파일만 묶어서 가볍게 만듭니다.
  output: process.env.NEXT_STANDALONE ? "standalone" : undefined,
  // 브라우저는 같은 도메인(/api/...)으로 호출하고, Next 가 백엔드로 전달합니다.
  // → CORS 불필요, 인증 쿠키를 same-origin 으로 안전하게 사용 가능
  async headers() {
    return [
      { source: "/:path*", headers: securityHeaders },
      // 스토리보드 정적 그림: 같은 파일을 다시 받지 않도록 브라우저가 하루 보관(이후 1주일은 먼저 보여 주고 뒤에서 갱신)
      { source: "/storyboard/:path*", headers: [{ key: "Cache-Control", value: "public, max-age=86400, stale-while-revalidate=604800" }] },
    ];
  },
  async rewrites() {
    const backend = process.env.BACKEND_URL || "http://localhost:8000";
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
