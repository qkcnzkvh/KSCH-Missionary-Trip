"use client";

import { useCallback, useEffect, useState } from "react";

// 화면마다 브라우저 탭 제목을 현재 위치에 맞게 바꿉니다.
export function usePageTitle(title: string | null | undefined) {
  useEffect(() => {
    if (title) document.title = `${title} · 선교팀`;
  }, [title]);
}

// 탭·필터 같은 화면 상태를 주소(?key=value)에 보관합니다.
// → 새로고침해도 유지되고, 링크로 그대로 공유할 수 있습니다.
export function useQueryState(key: string, fallback: string): [string, (v: string) => void] {
  const [value, setValue] = useState(fallback);

  useEffect(() => {
    const v = new URLSearchParams(window.location.search).get(key);
    if (v) setValue(v);
  }, [key]);

  const set = useCallback(
    (v: string) => {
      setValue(v);
      const url = new URL(window.location.href);
      if (v === fallback) url.searchParams.delete(key);
      else url.searchParams.set(key, v);
      window.history.replaceState(null, "", url);
    },
    [key, fallback],
  );

  return [value, set];
}
