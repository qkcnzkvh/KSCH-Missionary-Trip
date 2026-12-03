"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { BellIcon, ChevronRightIcon } from "@/components/Icons";
import PageTransition from "@/components/PageTransition";
import { LoadingText } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ADMIN_NAV_ITEMS, NAV_ITEMS, PROFILE_ITEM, PUBLIC_PATHS } from "@/lib/nav";
import { NOTICES_CHANGED } from "@/lib/notices";
import { isMaster, isStaff } from "@/lib/roles";

// 하단 탭의 첫 화면에는 뒤로 가기가 없고, 그 밖의 모든 화면에는 상단 왼쪽에 뒤로 가기를 보여줍니다.
// (홈 화면에 추가한 앱 모드에서는 브라우저 뒤로 가기 버튼이 없기 때문입니다)
const TAB_ROOTS = ["/", "/notices", "/education", "/ministries", "/me"];
// 이전 화면 기록이 없을 때(바로 열었을 때) 돌아갈 곳
function fallbackBack(pathname: string): string {
  if (pathname === "/absences/new") return "/absences";
  if (pathname.startsWith("/admin/education")) return "/education";
  if (pathname.startsWith("/admin/notices")) return "/notices";
  if (pathname.startsWith("/admin/ministries")) return "/ministries";
  if (pathname.startsWith("/ministries")) return "/ministries";
  if (pathname.startsWith("/admin")) return "/me";
  if (pathname.startsWith("/absences") || pathname.startsWith("/attendance")) return "/me";
  return "/";
}

// 모바일 우선: 상단 바 + 하단 탭바 / md 이상(PC): 사이드바 + 중앙 컨텐츠
export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, loading } = useAuth();
  const [unread, setUnread] = useState(0);

  // 안 읽은 공지 수: 화면을 이동할 때, 그리고 공지가 바뀌었다는 알림을 받을 때 갱신
  useEffect(() => {
    if (!user) return;
    const load = () =>
      api<{ count: number }>("/notices/unread-count")
        .then((r) => setUnread(r.count))
        .catch(() => setUnread(0));
    load();
    window.addEventListener(NOTICES_CHANGED, load);
    return () => window.removeEventListener(NOTICES_CHANGED, load);
  }, [user, pathname]);

  const isPublic = PUBLIC_PATHS.includes(pathname);
  // 홈에 모임(달력)이 합쳐졌으므로 모임 상세 화면에서도 홈 탭을 강조합니다.
  const isActive = (href: string) =>
    href === "/" ? pathname === "/" || pathname.startsWith("/meetings") : pathname.startsWith(href);

  // 화면 이동 편의용 가드입니다. 실제 권한 검증은 백엔드 API 가 수행합니다.
  useEffect(() => {
    if (loading) return;
    if (!user && !isPublic) router.replace("/login");
    if (user && isPublic) router.replace("/");
    if (user && pathname.startsWith("/admin") && !isStaff(user)) router.replace("/");
    if (user && pathname.startsWith("/admin/members") && !isMaster(user)) router.replace("/");
  }, [loading, user, isPublic, pathname, router]);

  // 로그인/가입 화면: 메뉴 없이 중앙 카드
  if (isPublic) {
    return (
      <main id="main" className="mx-auto min-h-screen w-full max-w-md px-5 py-10">
        {children}
      </main>
    );
  }

  // 인증 확인 중이거나 리다이렉트 대기 중
  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <LoadingText />
      </div>
    );
  }

  // 상단 바 왼쪽에 뒤로 가기 화살표를 보여줄 화면 (알림 버튼과 같은 줄)
  const showBack = !TAB_ROOTS.includes(pathname);
  const goBack = () => {
    if (window.history.length > 1) router.back();
    else router.push(fallbackBack(pathname));
  };
  const adminItems = ADMIN_NAV_ITEMS.filter((i) => !i.masterOnly || isMaster(user));
  const sideItems = [...NAV_ITEMS, ...(isStaff(user) ? adminItems : []), PROFILE_ITEM];
  // 모바일 하단 탭: 내 정보 · 공지 · 홈 · 교육 · 사역 (출석은 내 정보 화면의 메뉴에서, PC 사이드바에는 모두 표시)
  const byHref = (h: string) => NAV_ITEMS.find((i) => i.href === h)!;
  const tabItems = [PROFILE_ITEM, byHref("/notices"), byHref("/"), ...NAV_ITEMS.filter((i) => !["/", "/notices", "/attendance"].includes(i.href))];

  return (
    <div className="min-h-screen md:flex">
      {/* 키보드 사용자를 위한 본문 바로가기 (포커스될 때만 보임) */}
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-full focus:bg-brand focus:px-4 focus:py-3 focus:text-white"
      >
        본문으로 건너뛰기
      </a>

      {/* PC 사이드바 */}
      <aside className="hidden md:flex md:w-60 md:flex-col md:gap-1 md:p-6">
        <div className="mb-8 text-xl font-bold">선교팀</div>
        <nav aria-label="주 메뉴" className="flex flex-col gap-1">
          {sideItems.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={isActive(href) ? "page" : undefined}
              className={`flex min-h-11 items-center gap-3 rounded-full px-4 text-base font-semibold ${
                isActive(href) ? "bg-brand text-white" : "text-taupe hover:bg-white/60"
              }`}
            >
              <Icon className="h-5 w-5" />
              {label}
            </Link>
          ))}
        </nav>
      </aside>

      <div className="mx-auto w-full max-w-md md:max-w-2xl md:flex-1 md:py-6">
        {/* 모바일 상단 바 */}
        <header className="flex items-center justify-between px-5 pb-2 pt-4 md:hidden">
          {showBack ? (
            <button
              type="button"
              onClick={goBack}
              aria-label="뒤로 가기"
              className="flex h-11 w-11 items-center justify-center rounded-full bg-white shadow-card"
            >
              <ChevronRightIcon className="h-5 w-5 rotate-180 text-brand" />
            </button>
          ) : (
            <div className="h-11 w-11" aria-hidden="true" />
          )}
          <div className="text-base font-bold">선교팀</div>
          <Link
            href="/notices"
            aria-label={unread > 0 ? `공지사항, 안 읽은 공지 ${unread}개` : "공지사항"}
            className="relative flex h-11 w-11 items-center justify-center rounded-full bg-white shadow-card"
          >
            <BellIcon className="h-5 w-5 text-brand" />
            {unread > 0 && (
              <span
                aria-hidden="true"
                className="absolute -right-0.5 -top-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-rose px-1 text-xs font-bold text-white"
              >
                {unread > 9 ? "9+" : unread}
              </span>
            )}
          </Link>
        </header>

        <main id="main" className="overflow-x-clip px-5 pb-28 pt-2 md:px-0 md:pb-8">
          <PageTransition>{children}</PageTransition>
        </main>
      </div>

      {/* 모바일 하단 탭바 */}
      <nav
        aria-label="주 메뉴"
        className="safe-bottom fixed inset-x-0 bottom-0 z-10 border-t border-sand/50 bg-white/95 backdrop-blur md:hidden"
      >
        <ul className="mx-auto flex max-w-md">
          {tabItems.map(({ href, label, icon: Icon }) => (
            <li key={href} className="flex-1">
              <Link
                href={href}
                aria-current={isActive(href) ? "page" : undefined}
                className={`flex min-h-14 flex-col items-center justify-center gap-0.5 text-[13px] font-semibold ${
                  isActive(href) ? "text-brand" : "text-taupe"
                }`}
              >
                <Icon className="h-6 w-6" />
                {label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  );
}
