"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/lib/auth-store";

export default function HomePage() {
  const router = useRouter();
  const { user, isAuthenticated } = useAuthStore();

  useEffect(() => {
    if (!isAuthenticated) {
      router.replace("/login");
    } else if (user?.role === "admin") {
      router.replace("/admin");
    } else if (user?.role === "reviewer") {
      router.replace("/reviewer");
    } else {
      router.replace("/candidate");
    }
  }, [isAuthenticated, user, router]);

  return (
    <div className="flex-1 flex items-center justify-center">
      <div className="w-6 h-6 border-2 border-[#28B872] border-t-transparent rounded-full animate-spin" />
    </div>
  );
}
