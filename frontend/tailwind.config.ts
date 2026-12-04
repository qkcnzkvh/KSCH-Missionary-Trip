import type { Config } from "tailwindcss";

// 디자인 토큰: Dribbble "freud v2" 팔레트 기반 (따뜻한 베이지 + 브라운 + 로즈 포인트)
const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        cream: "#F0EAE3", // 앱 배경
        brand: {
          DEFAULT: "#895C37", // 주요 버튼·강조
          dark: "#694B2B",
          deep: "#53301C", // 제목 텍스트
        },
        // 글자색은 배경(흰색·베이지) 위에서 대비 4.5:1 이상이 되도록 시안 값보다 조금 진하게 조정
        sand: "#B9ACA8", // 구분선 전용 (글자에는 사용 금지)
        taupe: "#75605A", // 보조 텍스트 (시안 #9C857F → 대비 2.9 였음)
        hint: "#84706A", // 입력창 예시 문구
        rose: "#A5463C", // 경고·알림 (시안 #BC6157 → 대비 4.2 였음)
      },
      fontFamily: {
        sans: ["var(--font-urbanist)", "var(--font-noto)", "system-ui", "sans-serif"],
      },
      // 글자 크기 단계: 화면마다 임의 값을 쓰지 않고 이 이름만 씁니다 (본문 16px 기준, 14px 미만 금지).
      fontSize: { note: "15px", lead: "19px", heading: "24px", display: "28px" },
      borderRadius: { card: "20px" },
      boxShadow: { card: "0 2px 12px rgba(83, 48, 28, 0.06)" },
    },
  },
  plugins: [],
};

export default config;
