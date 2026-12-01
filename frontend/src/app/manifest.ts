import type { MetadataRoute } from "next";

// 홈 화면에 추가했을 때 브라우저 주소창·뒤로가기·공유 막대 없이 앱처럼 열리게 합니다 (display: standalone).
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "열방을향해",
    short_name: "열방을향해",
    description: "교회 선교팀 공지·모임·출석·교육 자료",
    start_url: "/",
    scope: "/",
    display: "standalone",
    orientation: "portrait",
    lang: "ko",
    background_color: "#F0EAE3",
    theme_color: "#F0EAE3",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
