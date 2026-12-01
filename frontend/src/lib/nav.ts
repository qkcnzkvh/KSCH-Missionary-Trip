import type { ComponentType } from "react";
import {
  CheckIcon,
  DocIcon,
  HomeIcon,
  MegaphoneIcon,
  PhotoIcon,
  SparkIcon,
  UsersIcon,
  UserIcon,
} from "@/components/Icons";

// 메뉴 정의. 기능이 추가될 때 여기에 한 줄씩 추가합니다.
export type NavItem = {
  href: string;
  label: string;
  icon: ComponentType<{ className?: string }>;
  masterOnly?: boolean; // 마스터에게만 보이는 메뉴
};

export const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "홈", icon: HomeIcon },
  { href: "/notices", label: "공지", icon: MegaphoneIcon },
  { href: "/education", label: "교육", icon: PhotoIcon },
  { href: "/assistant", label: "도우미", icon: SparkIcon },
];

// 모바일 하단 탭바에는 5개까지만, 내 정보는 상단 프로필 버튼으로 이동
export const PROFILE_ITEM: NavItem = { href: "/me", label: "내 정보", icon: UserIcon };

// 관리자에게만 보이는 메뉴 (PC 사이드바 + 모바일은 '내 정보' 화면의 관리 메뉴)
export const ADMIN_NAV_ITEMS: NavItem[] = [
  { href: "/admin/members", label: "회원 관리", icon: UsersIcon, masterOnly: true },
  { href: "/admin/attendance", label: "출석 현황", icon: CheckIcon },
  { href: "/admin/absences", label: "불참 확인", icon: DocIcon },
  { href: "/admin/assistant", label: "AI 교육자료", icon: SparkIcon },
];

// 로그인 없이 접근 가능한 경로
export const PUBLIC_PATHS = ["/login", "/signup"];
