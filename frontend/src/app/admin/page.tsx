"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import { AdminPortalClient } from "@/components/portals/adminportalclient";

export default function AdminPage() {
  const router = useRouter();
  const { user, isAuthenticated } = useAuthStore();
  const [overview, setOverview] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!isAuthenticated) {
      router.replace("/login");
      return;
    }
    if (user && user.role !== "admin") {
      router.replace("/candidate");
      return;
    }

    api.admin
      .getOverview()
      .then((data) => setOverview(data))
      .catch((err) => console.error("Error loading admin overview", err))
      .finally(() => setLoading(false));
  }, [isAuthenticated, user, router]);

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="w-6 h-6 border-2 border-[#28B872] border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  return <AdminPortalClient overview={overview} />;
}
