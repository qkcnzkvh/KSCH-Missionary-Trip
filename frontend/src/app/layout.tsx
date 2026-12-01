import type { Metadata, Viewport } from "next";
import { Noto_Sans_KR, Urbanist } from "next/font/google";
import AppShell from "@/components/AppShell";
import { AuthProvider } from "@/lib/auth";
import "./globals.css";

// 영문·숫자는 Urbanist, 한글은 Noto Sans KR
const urbanist = Urbanist({ subsets: ["latin"], variable: "--font-urbanist" });
const noto = Noto_Sans_KR({ subsets: ["latin"], preload: false, variable: "--font-noto" });

// 번역 확장·자동 번역이 화면 글자를 바꾸면 React 가 서버 화면과 달라졌다고 경고하므로 번역을 막습니다.
export const metadata: Metadata = {
  title: "선교팀 관리",
  other: { google: "notranslate" },
  // 홈 화면에 추가하면 앱처럼 전체 화면으로 열립니다. (iOS)
  appleWebApp: { capable: true, title: "열방을향해", statusBarStyle: "default" },
  formatDetection: { telephone: false },
};
export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#F0EAE3",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko" translate="no" suppressHydrationWarning className={`${urbanist.variable} ${noto.variable}`}>
      <body suppressHydrationWarning className="font-sans">
        <AuthProvider>
          <AppShell>{children}</AppShell>
        </AuthProvider>
      </body>
    </html>
  );
}
