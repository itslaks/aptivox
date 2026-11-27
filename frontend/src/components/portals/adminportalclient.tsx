"use client";

import React, { useState } from "react";
import { api } from "@/lib/api";
import {
  Users,
  Code,
  PaperPlaneTilt,
  Plus,
  CheckCircle,
} from "@phosphor-icons/react";

interface AdminPortalClientProps {
  overview: any;
}

export function AdminPortalClient({ overview: initialOverview }: AdminPortalClientProps) {
  const [overview, setOverview] = useState(initialOverview);
  const [activeTab, setActiveTab] = useState<"overview" | "reviewers" | "challenges" | "assignments">("overview");

  // Reviewer form
  const [revEmail, setRevEmail] = useState("");
  const [revFirstName, setRevFirstName] = useState("");
  const [revLastName, setRevLastName] = useState("");
  const [revSuccess, setRevSuccess] = useState(false);

  // Challenge form
  const [chTitle, setChTitle] = useState("");
  const [chStatement, setChStatement] = useState("");
  const [chDifficulty, setChDifficulty] = useState("medium");
  const [chStarterCode, setChStarterCode] = useState("def solution():\n    pass\n");
  const [chSuccess, setChSuccess] = useState(false);

  // Assignment form
  const [assignChallengeId, setAssignChallengeId] = useState("");
  const [assignEmails, setAssignEmails] = useState("");
  const [assignSuccess, setAssignSuccess] = useState(false);

  const handleCreateReviewer = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.admin.createReviewer({
        email: revEmail,
        first_name: revFirstName,
        last_name: revLastName,
      });
      setRevSuccess(true);
      setRevEmail("");
      setRevFirstName("");
      setRevLastName("");
      const updated = await api.admin.getOverview();
      setOverview(updated);
      setTimeout(() => setRevSuccess(false), 3000);
    } catch (err: any) {
      alert(`Error creating reviewer: ${err.message}`);
    }
  };

  const handleCreateChallenge = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.admin.createChallenge({
        title: chTitle,
        statement: chStatement,
        difficulty: chDifficulty,
        starter_code: { python: chStarterCode },
        languages: ["python"],
        public_tests: [{ name: "Case 1", input: "1", expected: "1" }],
      });
      setChSuccess(true);
      setChTitle("");
      setChStatement("");
      const updated = await api.admin.getOverview();
      setOverview(updated);
      setTimeout(() => setChSuccess(false), 3000);
    } catch (err: any) {
      alert(`Error creating challenge: ${err.message}`);
    }
  };

  const handleCreateAssignment = async (e: React.FormEvent) => {
    e.preventDefault();
    const emails = assignEmails
      .split(/[\n,]/)
      .map((e) => e.trim())
      .filter(Boolean);
    if (!emails.length) return;

    try {
      await api.admin.createAssignment({
        challenge_id: assignChallengeId || overview?.challenges?.[0]?.id,
        candidate_emails: emails,
      });
      setAssignSuccess(true);
      setAssignEmails("");
      const updated = await api.admin.getOverview();
      setOverview(updated);
      setTimeout(() => setAssignSuccess(false), 3000);
    } catch (err: any) {
      alert(`Error assigning tests: ${err.message}`);
    }
  };

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#1E222D] pb-4">
        <div>
          <h1 className="text-xl font-bold text-white">Administrator Console</h1>
          <p className="text-xs text-slate-400">
            Manage assessment challenges, candidate assignments, and reviewer accounts.
          </p>
        </div>

        <div className="flex items-center gap-1.5 bg-[#12141A] p-1 rounded-lg border border-[#1E222D] text-xs">
          <button
            onClick={() => setActiveTab("overview")}
            className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
              activeTab === "overview" ? "bg-[#28B872] text-black" : "text-slate-400 hover:text-white"
            }`}
          >
            Overview
          </button>
          <button
            onClick={() => setActiveTab("challenges")}
            className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
              activeTab === "challenges" ? "bg-[#28B872] text-black" : "text-slate-400 hover:text-white"
            }`}
          >
            Challenges
          </button>
          <button
            onClick={() => setActiveTab("assignments")}
            className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
              activeTab === "assignments" ? "bg-[#28B872] text-black" : "text-slate-400 hover:text-white"
            }`}
          >
            Bulk Assign
          </button>
          <button
            onClick={() => setActiveTab("reviewers")}
            className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
              activeTab === "reviewers" ? "bg-[#28B872] text-black" : "text-slate-400 hover:text-white"
            }`}
          >
            Reviewers
          </button>
        </div>
      </div>

      {activeTab === "overview" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="p-4 rounded-xl bg-[#12141A] border border-[#1E222D]">
              <div className="flex items-center justify-between text-slate-400 text-xs mb-2">
                <span>Total Challenges</span>
                <Code size={18} className="text-[#28B872]" />
              </div>
              <p className="text-2xl font-bold font-mono text-white">
                {overview?.challenges?.length || 0}
              </p>
            </div>
            <div className="p-4 rounded-xl bg-[#12141A] border border-[#1E222D]">
              <div className="flex items-center justify-between text-slate-400 text-xs mb-2">
                <span>Active Reviewers</span>
                <Users size={18} className="text-amber-400" />
              </div>
              <p className="text-2xl font-bold font-mono text-white">
                {overview?.reviewers?.length || 0}
              </p>
            </div>
            <div className="p-4 rounded-xl bg-[#12141A] border border-[#1E222D]">
              <div className="flex items-center justify-between text-slate-400 text-xs mb-2">
                <span>Candidate Sessions</span>
                <PaperPlaneTilt size={18} className="text-cyan-400" />
              </div>
              <p className="text-2xl font-bold font-mono text-white">
                {overview?.sessions_count || 0}
              </p>
            </div>
          </div>

          <div className="p-5 rounded-xl bg-[#12141A] border border-[#1E222D]">
            <h2 className="text-sm font-semibold text-white mb-4">Published Challenges</h2>
            <div className="divide-y divide-[#1E222D] text-xs">
              {(overview?.challenges || []).map((ch: any) => (
                <div key={ch.id} className="py-3 flex items-center justify-between">
                  <div>
                    <p className="font-semibold text-slate-200">{ch.title}</p>
                    <p className="text-slate-500 font-mono text-[11px] mt-0.5">
                      Difficulty: {ch.difficulty} • Limit: {ch.time_limit_minutes || 60}m
                    </p>
                  </div>
                  <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                    Active
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === "challenges" && (
        <div className="p-6 rounded-xl bg-[#12141A] border border-[#1E222D] max-w-2xl">
          <h2 className="text-sm font-semibold text-white mb-4 flex items-center gap-2">
            <Plus size={16} className="text-[#28B872]" />
            <span>Create Assessment Challenge</span>
          </h2>

          <form onSubmit={handleCreateChallenge} className="space-y-4 text-xs">
            <div>
              <label className="block text-slate-400 mb-1 font-medium">Challenge Title</label>
              <input
                required
                type="text"
                value={chTitle}
                onChange={(e) => setChTitle(e.target.value)}
                placeholder="e.g. Invert Binary Tree"
                className="w-full px-3 py-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg text-slate-200 focus:outline-hidden focus:border-[#28B872]"
              />
            </div>

            <div>
              <label className="block text-slate-400 mb-1 font-medium">Problem Statement</label>
              <textarea
                required
                rows={4}
                value={chStatement}
                onChange={(e) => setChStatement(e.target.value)}
                placeholder="Describe the task, constraints, input and output formats..."
                className="w-full px-3 py-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg text-slate-200 focus:outline-hidden focus:border-[#28B872]"
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-slate-400 mb-1 font-medium">Difficulty</label>
                <select
                  value={chDifficulty}
                  onChange={(e) => setChDifficulty(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg text-slate-200 focus:outline-hidden focus:border-[#28B872]"
                >
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-slate-400 mb-1 font-medium">Starter Code (Python)</label>
              <textarea
                rows={4}
                value={chStarterCode}
                onChange={(e) => setChStarterCode(e.target.value)}
                className="w-full font-mono text-[11px] px-3 py-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg text-slate-200 focus:outline-hidden focus:border-[#28B872]"
              />
            </div>

            {chSuccess && (
              <div className="flex items-center gap-1.5 text-xs text-[#22C55E]">
                <CheckCircle size={16} weight="bold" />
                <span>Challenge created successfully!</span>
              </div>
            )}

            <button
              type="submit"
              className="px-4 py-2 font-semibold text-black bg-[#28B872] hover:bg-[#22a063] rounded-lg transition-colors"
            >
              Save Challenge
            </button>
          </form>
        </div>
      )}

      {activeTab === "assignments" && (
        <div className="p-6 rounded-xl bg-[#12141A] border border-[#1E222D] max-w-2xl">
          <h2 className="text-sm font-semibold text-white mb-4">Bulk Assign Test to Candidates</h2>
          <form onSubmit={handleCreateAssignment} className="space-y-4 text-xs">
            <div>
              <label className="block text-slate-400 mb-1 font-medium">Select Challenge</label>
              <select
                value={assignChallengeId}
                onChange={(e) => setAssignChallengeId(e.target.value)}
                className="w-full px-3 py-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg text-slate-200 focus:outline-hidden focus:border-[#28B872]"
              >
                {(overview?.challenges || []).map((ch: any) => (
                  <option key={ch.id} value={ch.id}>
                    {ch.title} ({ch.difficulty})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-slate-400 mb-1 font-medium">
                Candidate Emails (one per line or comma-separated)
              </label>
              <textarea
                required
                rows={4}
                value={assignEmails}
                onChange={(e) => setAssignEmails(e.target.value)}
                placeholder="alice@example.com&#10;bob@example.com"
                className="w-full px-3 py-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg text-slate-200 font-mono text-xs focus:outline-hidden focus:border-[#28B872]"
              />
            </div>

            {assignSuccess && (
              <div className="flex items-center gap-1.5 text-xs text-[#22C55E]">
                <CheckCircle size={16} weight="bold" />
                <span>Tests assigned successfully!</span>
              </div>
            )}

            <button
              type="submit"
              className="px-4 py-2 font-semibold text-black bg-[#28B872] hover:bg-[#22a063] rounded-lg transition-colors"
            >
              Assign Assessments
            </button>
          </form>
        </div>
      )}

      {activeTab === "reviewers" && (
        <div className="p-6 rounded-xl bg-[#12141A] border border-[#1E222D] max-w-2xl">
          <h2 className="text-sm font-semibold text-white mb-4">Add Reviewer Account</h2>
          <form onSubmit={handleCreateReviewer} className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-slate-400 mb-1 font-medium">First Name</label>
                <input
                  required
                  type="text"
                  value={revFirstName}
                  onChange={(e) => setRevFirstName(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg text-slate-200 focus:outline-hidden focus:border-[#28B872]"
                />
              </div>
              <div>
                <label className="block text-slate-400 mb-1 font-medium">Last Name</label>
                <input
                  required
                  type="text"
                  value={revLastName}
                  onChange={(e) => setRevLastName(e.target.value)}
                  className="w-full px-3 py-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg text-slate-200 focus:outline-hidden focus:border-[#28B872]"
                />
              </div>
            </div>

            <div>
              <label className="block text-slate-400 mb-1 font-medium">Reviewer Email</label>
              <input
                required
                type="email"
                value={revEmail}
                onChange={(e) => setRevEmail(e.target.value)}
                className="w-full px-3 py-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg text-slate-200 focus:outline-hidden focus:border-[#28B872]"
              />
            </div>

            {revSuccess && (
              <div className="flex items-center gap-1.5 text-xs text-[#22C55E]">
                <CheckCircle size={16} weight="bold" />
                <span>Reviewer account created!</span>
              </div>
            )}

            <button
              type="submit"
              className="px-4 py-2 font-semibold text-black bg-[#28B872] hover:bg-[#22a063] rounded-lg transition-colors"
            >
              Add Reviewer
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
