"use client";

import React, { useEffect, useState, use } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import {
  Trophy,
  CheckCircle,
  Lightning,
  Clock,
  Code,
  ShieldCheck,
  ArrowLeft,
} from "@phosphor-icons/react";

export default function CandidateReportPage({
  params,
}: {
  params: Promise<{ sessionid: string }>;
}) {
  const { sessionid } = use(params);
  const [report, setReport] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.sessions
      .getReport(sessionid)
      .then((data) => setReport(data))
      .catch((err) => console.error("Error loading report", err))
      .finally(() => setLoading(false));
  }, [sessionid]);

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="w-6 h-6 border-2 border-[#28B872] border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!report) {
    return (
      <div className="flex-1 flex items-center justify-center p-6 text-xs text-slate-400">
        Scorecard not found or still computing.
      </div>
    );
  }

  const scorecard = report.scorecard || {};
  const totalScore = scorecard.total_score || 0;

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-6">
      <Link
        href="/candidate"
        className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white transition-colors"
      >
        <ArrowLeft size={14} />
        <span>Back to Candidate Dashboard</span>
      </Link>

      {/* Header Banner */}
      <div className="p-6 rounded-xl bg-[#12141A] border border-[#1E222D] flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6 shadow-xl">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
              Assessment Completed
            </span>
            <span className="text-xs text-slate-400 font-mono">
              {report.challenge?.title || "Coding Challenge"}
            </span>
          </div>
          <h1 className="text-2xl font-bold text-white">Assessment Scorecard</h1>
          <p className="text-xs text-slate-400">
            Explainable multi-dimensional performance breakdown.
          </p>
        </div>

        <div className="flex items-center gap-3 bg-[#0B0C0F] p-4 rounded-xl border border-[#1E222D]">
          <Trophy size={32} className="text-[#28B872]" weight="bold" />
          <div>
            <div className="text-3xl font-bold font-mono text-[#28B872]">
              {totalScore}
              <span className="text-base font-normal text-slate-500">/100</span>
            </div>
            <span className="text-[10px] text-slate-400 uppercase font-mono tracking-wider">
              Overall Score
            </span>
          </div>
        </div>
      </div>

      {/* 5-Dimensional Breakdown */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl bg-[#12141A] border border-[#1E222D]">
          <div className="flex items-center justify-between text-slate-400 text-xs mb-2">
            <span>Test Correctness</span>
            <CheckCircle size={16} className="text-[#22C55E]" />
          </div>
          <p className="text-xl font-bold font-mono text-white">
            {scorecard.test_cases_score || 0} / 25
          </p>
          <span className="text-[10px] text-slate-500 block mt-1">
            Pass rate on hidden + public suites
          </span>
        </div>

        <div className="p-4 rounded-xl bg-[#12141A] border border-[#1E222D]">
          <div className="flex items-center justify-between text-slate-400 text-xs mb-2">
            <span>Bug Isolation</span>
            <Code size={16} className="text-cyan-400" />
          </div>
          <p className="text-xl font-bold font-mono text-white">
            {scorecard.debug_score || 0} / 25
          </p>
          <span className="text-[10px] text-slate-500 block mt-1">
            Regression localization & fix
          </span>
        </div>

        <div className="p-4 rounded-xl bg-[#12141A] border border-[#1E222D]">
          <div className="flex items-center justify-between text-slate-400 text-xs mb-2">
            <span>Token Efficiency</span>
            <Lightning size={16} className="text-amber-400" />
          </div>
          <p className="text-xl font-bold font-mono text-white">
            {scorecard.prompt_quality_score || 0} / 25
          </p>
          <span className="text-[10px] text-slate-500 block mt-1">
            Prompt compactness & economy
          </span>
        </div>

        <div className="p-4 rounded-xl bg-[#12141A] border border-[#1E222D]">
          <div className="flex items-center justify-between text-slate-400 text-xs mb-2">
            <span>Prompt Iteration</span>
            <Clock size={16} className="text-purple-400" />
          </div>
          <p className="text-xl font-bold font-mono text-white">
            {scorecard.prompt_improvement_score || 0} / 25
          </p>
          <span className="text-[10px] text-slate-500 block mt-1">
            Turn-by-turn refinement
          </span>
        </div>
      </div>

      {/* AI Performance Feedback */}
      {scorecard.feedback && (
        <div className="p-6 rounded-xl bg-[#12141A] border border-[#1E222D] space-y-3">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <ShieldCheck size={18} className="text-[#28B872]" />
            <span>AI Feedback & Recommendations</span>
          </h2>
          <div className="text-xs text-slate-300 leading-relaxed whitespace-pre-wrap bg-[#0B0C0F] p-4 rounded-lg border border-[#1E222D]">
            {scorecard.feedback}
          </div>
        </div>
      )}
    </div>
  );
}
