"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { LoadingText } from "@/components/ui";

// 모임 화면은 홈에 합쳐졌습니다. 예전 주소로 들어오면 홈으로 보냅니다.
export default function MeetingsRedirect() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/");
  }, [router]);
  return <LoadingText />;
}
