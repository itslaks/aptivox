"use client";

import React, { useEffect, useState, use } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { PretestChecks } from "@/components/proctor/pretestchecks";
import { CandidateTestWorkspace } from "@/components/test/candidatetestworkspace";

export default function CandidateTestPage({
  params,
}: {
  params: Promise<{ sessionid: string }>;
}) {
  const { sessionid } = use(params);
  const router = useRouter();
  const [session, setSession] = useState<any>(null);
  const [checksCompleted, setChecksCompleted] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.sessions
      .get(sessionid)
      .then((data) => {
        setSession(data);
        if (data.status === "submitted" || data.status === "scored") {
          router.replace(`/candidate/report/${sessionid}`);
        }
      })
      .catch((err) => {
        alert(`Session not found or expired: ${err.message}`);
        router.replace("/candidate");
      })
      .finally(() => setLoading(false));
  }, [sessionid, router]);

  const handleChecksDone = async () => {
    try {
      await api.sessions.activate(sessionid);
      setChecksCompleted(true);
    } catch {
      setChecksCompleted(true);
    }
  };

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="w-6 h-6 border-2 border-[#28B872] border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!checksCompleted && session?.status === "pending") {
    return (
      <div className="flex-1 flex items-center justify-center p-6">
        <PretestChecks onComplete={handleChecksDone} />
      </div>
    );
  }

  return <CandidateTestWorkspace session={session} />;
}
