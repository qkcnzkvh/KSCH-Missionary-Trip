"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect } from "react";
import { LoadingText } from "@/components/ui";

// 스토리보드는 이제 사역 화면(/ministries/[id])에서 설명보다 먼저 보입니다. 예전 주소로 들어오면 그곳으로 보냅니다.
export default function MinistryStoryboardRedirect() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  useEffect(() => {
    router.replace(`/ministries/${id}`);
  }, [id, router]);
  return <LoadingText />;
}
