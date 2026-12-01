/** @type {import('next').NextConfig} */
const nextConfig = {
  devIndicators: false, // 개발 모드 표시가 모바일 하단 탭을 가리지 않도록
  // 브라우저는 같은 도메인(/api/...)으로 호출하고, Next 가 백엔드로 전달합니다.
  // → CORS 불필요, 인증 쿠키를 same-origin 으로 안전하게 사용 가능
  async rewrites() {
    const backend = process.env.BACKEND_URL || "http://localhost:8000";
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
