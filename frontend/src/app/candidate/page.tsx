"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import {
  Code,
  Clock,
  Play,
  CheckCircle,
  FileText,
} from "@phosphor-icons/react";

export default function CandidateDashboardPage() {
  const router = useRouter();
  const { user, isAuthenticated } = useAuthStore();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!isAuthenticated) {
      router.replace("/login");
      return;
    }

    api.candidate
      .getDashboard()
      .then((res) => setData(res))
      .catch((err) => console.error("Error loading candidate dashboard", err))
      .finally(() => setLoading(false));
  }, [isAuthenticated, router]);

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="w-6 h-6 border-2 border-[#28B872] border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  const assignedChallenges = data?.assigned_challenges || [];
  const completedSessions = data?.completed_sessions || [];

  const handleStartTest = async (challengeId: string) => {
    try {
      const session = await api.sessions.start({
        challenge_id: challengeId,
        language: "python",
      });
      router.push(`/candidate/test/${session.id}`);
    } catch (err: any) {
      alert(`Could not launch test: ${err.message}`);
    }
  };

  return (
    <div className="max-w-5xl mx-auto p-6 space-y-8">
      <div>
        <h1 className="text-xl font-bold text-white">
          Welcome back, {user?.first_name || "Candidate"}
        </h1>
        <p className="text-xs text-slate-400 mt-1">
          Review your assigned coding tests, launch assessments, or review submitted scorecards.
        </p>
      </div>

      {/* Assigned Tests */}
      <div className="space-y-4">
        <h2 className="text-sm font-semibold text-white flex items-center gap-2">
          <Code size={18} className="text-[#28B872]" />
          <span>Assigned Assessments Ready to Launch</span>
        </h2>

        {assignedChallenges.length === 0 ? (
          <div className="p-8 text-center bg-[#12141A] border border-[#1E222D] rounded-xl text-xs text-slate-400">
            No active assessments currently assigned. If you have been provided a test link, check with your administrator.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {assignedChallenges.map((ch: any) => (
              <div
                key={ch.id}
                className="p-5 rounded-xl bg-[#12141A] border border-[#1E222D] flex flex-col justify-between hover:border-slate-700 transition-colors"
              >
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                      {ch.difficulty || "Medium"}
                    </span>
                    <div className="flex items-center gap-1 text-slate-400 font-mono text-xs">
                      <Clock size={13} />
                      <span>{ch.time_limit_minutes || 60}m limit</span>
                    </div>
                  </div>
                  <h3 className="text-base font-semibold text-white">{ch.title}</h3>
                  <p className="text-xs text-slate-400 mt-1.5 line-clamp-3">
                    {ch.statement || "No description provided."}
                  </p>
                </div>

                <div className="pt-4 mt-4 border-t border-[#1E222D] flex items-center justify-between">
                  <span className="text-[11px] text-slate-500 font-mono">
                    Languages: Python, JS
                  </span>
                  <button
                    onClick={() => handleStartTest(ch.id)}
                    className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-[#28B872] text-black hover:bg-[#22a063] transition-colors"
                  >
                    <Play size={14} weight="bold" />
                    <span>Start Test</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Completed Tests */}
      {completedSessions.length > 0 && (
        <div className="space-y-4">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <CheckCircle size={18} className="text-[#22C55E]" />
            <span>Completed Assessments & Scorecards</span>
          </h2>

          <div className="divide-y divide-[#1E222D] rounded-xl bg-[#12141A] border border-[#1E222D] overflow-hidden text-xs">
            {completedSessions.map((sess: any) => (
              <div
                key={sess.id}
                className="p-4 flex items-center justify-between hover:bg-white/5 transition-colors"
              >
                <div>
                  <h4 className="font-semibold text-white">{sess.challenge?.title}</h4>
                  <p className="text-[11px] text-slate-400 font-mono mt-0.5">
                    Submitted: {new Date(sess.submitted_at || Date.now()).toLocaleDateString()} • Tokens: {sess.tokens_used?.toLocaleString() || 0}
                  </p>
                </div>

                <div className="flex items-center gap-4">
                  <div className="text-right">
                    <span className="text-xs font-mono font-bold text-[#22C55E]">
                      {sess.scorecard?.total_score || 0} / 100
                    </span>
                    <span className="block text-[10px] text-slate-500">Overall Score</span>
                  </div>
                  <button
                    onClick={() => router.push(`/candidate/report/${sess.id}`)}
                    className="flex items-center gap-1 px-2.5 py-1.5 rounded-md bg-[#181B23] border border-[#1E222D] text-slate-300 hover:text-white"
                  >
                    <FileText size={14} />
                    <span>Report</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
