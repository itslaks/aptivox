"use client";

import React, { useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import {
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import {
  DownloadSimple,
  MagnifyingGlass,
  CheckCircle,
  Warning,
  Eye,
} from "@phosphor-icons/react";

interface ReviewerPortalClientProps {
  initialSessions: any[];
}

export function ReviewerPortalClient({
  initialSessions,
}: ReviewerPortalClientProps) {
  const [sessions, setSessions] = useState(initialSessions);
  const [search, setSearch] = useState("");
  const [filterFlags, setFilterFlags] = useState(false);

  // Score override state
  const [overrideModal, setOverrideModal] = useState<any | null>(null);
  const [overrideComponent, setOverrideComponent] = useState("prompt_quality");
  const [overrideScore, setOverrideScore] = useState(20);
  const [overrideReason, setOverrideReason] = useState("");

  const filteredSessions = sessions.filter((s) => {
    const candidateName = `${s.candidate?.first_name || ""} ${s.candidate?.last_name || ""} ${s.candidate?.email || ""}`.toLowerCase();
    const matchesSearch = candidateName.includes(search.toLowerCase());
    const matchesFlag = filterFlags ? (s.integrity_flags_count || 0) > 0 : true;
    return matchesSearch && matchesFlag;
  });

  // Chart data: Token Spend vs Total Score
  const chartData = sessions.map((s) => ({
    name: `${s.candidate?.first_name || "Candidate"} ${s.candidate?.last_name || ""}`,
    tokens: s.tokens_used || 0,
    score: s.scorecard?.total_score || 0,
  }));

  const handleOverrideSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!overrideModal) return;

    try {
      await api.reviewer.overrideScore(overrideModal.id, {
        component: overrideComponent,
        score: Number(overrideScore),
        reason: overrideReason,
      });
      const updated = await api.reviewer.getSessions();
      setSessions(updated);
      setOverrideModal(null);
      setOverrideReason("");
    } catch (err: any) {
      alert(`Override error: ${err.message}`);
    }
  };

  return (
    <div className="max-w-7xl mx-auto p-6 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#1E222D] pb-4">
        <div>
          <h1 className="text-xl font-bold text-white">Reviewer Dashboard</h1>
          <p className="text-xs text-slate-400">
            Inspect AI assistance efficiency, proctoring integrity records, and score breakdowns.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <a
            href={api.reviewer.exportUrl()}
            download
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg bg-[#181B23] border border-[#1E222D] text-slate-200 hover:text-white hover:border-slate-600 transition-colors"
          >
            <DownloadSimple size={16} />
            <span>Export Excel</span>
          </a>
        </div>
      </div>

      {/* Analytics Scatter Chart */}
      <div className="p-5 rounded-xl bg-[#12141A] border border-[#1E222D]">
        <h2 className="text-sm font-semibold text-white mb-1">
          Token Spend vs. Score Correlation
        </h2>
        <p className="text-xs text-slate-400 mb-4">
          Candidates clustering in the top-left quadrant demonstrated maximum prompt efficiency.
        </p>

        <div className="w-full h-64">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 10, right: 20, bottom: 20, left: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E222D" />
              <XAxis
                type="number"
                dataKey="tokens"
                name="Tokens Used"
                stroke="#64748B"
                fontSize={11}
                unit=" tok"
              />
              <YAxis
                type="number"
                dataKey="score"
                name="Score"
                stroke="#64748B"
                fontSize={11}
                unit=" pts"
                domain={[0, 100]}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#0B0C0F",
                  borderColor: "#1E222D",
                  borderRadius: "8px",
                  fontSize: "12px",
                }}
              />
              <Scatter name="Candidates" data={chartData} fill="#28B872" />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Candidate Sessions Table */}
      <div className="p-5 rounded-xl bg-[#12141A] border border-[#1E222D] space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg px-3 py-1.5 w-full sm:w-72">
            <MagnifyingGlass size={16} className="text-slate-400" />
            <input
              type="text"
              placeholder="Search candidate name or email..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full bg-transparent text-xs text-slate-200 placeholder-slate-500 focus:outline-hidden"
            />
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setFilterFlags((prev) => !prev)}
              className={`flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg border transition-colors ${
                filterFlags
                  ? "bg-amber-500/10 border-amber-500/30 text-amber-300"
                  : "bg-[#0B0C0F] border-[#1E222D] text-slate-400 hover:text-white"
              }`}
            >
              <Warning size={14} />
              <span>Flagged Proctor Events</span>
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#1E222D] text-slate-400 font-mono">
                <th className="py-2.5 px-3">Candidate</th>
                <th className="py-2.5 px-3">Challenge</th>
                <th className="py-2.5 px-3">Tokens</th>
                <th className="py-2.5 px-3">Proctor Flags</th>
                <th className="py-2.5 px-3">Final Score</th>
                <th className="py-2.5 px-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E222D]">
              {filteredSessions.map((s) => (
                <tr key={s.id} className="hover:bg-[#181B23]/50 transition-colors">
                  <td className="py-3 px-3">
                    <p className="font-semibold text-slate-200">
                      {s.candidate?.first_name} {s.candidate?.last_name}
                    </p>
                    <p className="text-slate-500 font-mono text-[11px]">{s.candidate?.email}</p>
                  </td>
                  <td className="py-3 px-3 text-slate-300">
                    {s.challenge?.title || "Coding Challenge"}
                  </td>
                  <td className="py-3 px-3 font-mono text-slate-300">
                    {(s.tokens_used || 0).toLocaleString()}
                  </td>
                  <td className="py-3 px-3">
                    {(s.integrity_flags_count || 0) > 0 ? (
                      <span className="inline-flex items-center gap-1 text-[11px] font-mono font-semibold text-amber-400 bg-amber-500/10 border border-amber-500/30 px-2 py-0.5 rounded">
                        <Warning size={12} />
                        {s.integrity_flags_count} flags
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-[11px] font-mono text-[#22C55E] bg-[#22C55E]/10 border border-[#22C55E]/30 px-2 py-0.5 rounded">
                        <CheckCircle size={12} />
                        Clean
                      </span>
                    )}
                  </td>
                  <td className="py-3 px-3 font-mono font-bold text-sm">
                    {s.scorecard?.total_score !== undefined ? (
                      <span
                        className={
                          s.scorecard.total_score >= 70
                            ? "text-[#22C55E]"
                            : s.scorecard.total_score >= 50
                            ? "text-[#E5A00D]"
                            : "text-[#E5484D]"
                        }
                      >
                        {s.scorecard.total_score} / 100
                      </span>
                    ) : (
                      <span className="text-slate-500 font-normal">Pending</span>
                    )}
                  </td>
                  <td className="py-3 px-3 text-right">
                    <div className="flex items-center justify-end gap-2">
                      <Link
                        href={`/reviewer/sessions/${s.id}`}
                        className="p-1.5 rounded-md bg-[#181B23] border border-[#1E222D] text-slate-300 hover:text-white transition-colors"
                        title="View Session Details"
                      >
                        <Eye size={15} />
                      </Link>
                      <button
                        onClick={() => setOverrideModal(s)}
                        className="px-2 py-1 text-[11px] font-medium rounded-md bg-[#28B872]/15 text-[#28B872] border border-[#28B872]/30 hover:bg-[#28B872]/25 transition-colors"
                      >
                        Override
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Override Modal */}
      {overrideModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4">
          <div className="w-full max-w-md bg-[#12141A] border border-[#1E222D] rounded-xl shadow-2xl p-6 text-xs text-slate-200">
            <h3 className="text-sm font-bold text-white mb-1">
              Override Component Score
            </h3>
            <p className="text-slate-400 mb-4">
              Candidate: {overrideModal.candidate?.first_name} {overrideModal.candidate?.last_name}
            </p>

            <form onSubmit={handleOverrideSubmit} className="space-y-4">
              <div>
                <label className="block text-slate-400 mb-1 font-medium">Scoring Component</label>
                <select
                  value={overrideComponent}
                  onChange={(e) => setOverrideComponent(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg text-slate-200 focus:outline-hidden focus:border-[#28B872]"
                >
                  <option value="prompt_quality">Prompt Quality & Clarity</option>
                  <option value="prompt_improvement">Prompt Iteration & Refinement</option>
                  <option value="test_cases">Test Case Correctness</option>
                  <option value="debug">Bug Isolation & Regression Fix</option>
                </select>
              </div>

              <div>
                <label className="block text-slate-400 mb-1 font-medium">New Score (0 - 25)</label>
                <input
                  type="number"
                  min="0"
                  max="25"
                  step="0.5"
                  value={overrideScore}
                  onChange={(e) => setOverrideScore(Number(e.target.value))}
                  className="w-full px-3 py-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg text-slate-200 focus:outline-hidden focus:border-[#28B872]"
                />
              </div>

              <div>
                <label className="block text-slate-400 mb-1 font-medium">Justification / Reason</label>
                <textarea
                  required
                  rows={3}
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  placeholder="Explain why this score adjustment is justified..."
                  className="w-full px-3 py-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg text-slate-200 focus:outline-hidden focus:border-[#28B872]"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setOverrideModal(null)}
                  className="px-3 py-1.5 rounded-lg border border-[#1E222D] text-slate-400 hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 font-semibold text-black bg-[#28B872] hover:bg-[#22a063] rounded-lg transition-colors"
                >
                  Apply Override
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
