"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import { ReviewerPortalClient } from "@/components/portals/reviewerportalclient";

export default function ReviewerPage() {
  const router = useRouter();
  const { user, isAuthenticated } = useAuthStore();
  const [sessions, setSessions] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!isAuthenticated) {
      router.replace("/login");
      return;
    }
    if (user && user.role !== "reviewer" && user.role !== "admin") {
      router.replace("/candidate");
      return;
    }

    api.reviewer
      .getSessions()
      .then((data) => setSessions(data || []))
      .catch((err) => console.error("Error loading reviewer sessions", err))
      .finally(() => setLoading(false));
  }, [isAuthenticated, user, router]);

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="w-6 h-6 border-2 border-[#28B872] border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  return <ReviewerPortalClient initialSessions={sessions} />;
}
