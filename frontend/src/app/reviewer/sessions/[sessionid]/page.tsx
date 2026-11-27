"use client";

import React, { useEffect, useState, use } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import {
  ArrowLeft,
  ShieldCheck,
  Warning,
  Code,
  Robot,
} from "@phosphor-icons/react";

export default function ReviewerSessionDetailPage({
  params,
}: {
  params: Promise<{ sessionid: string }>;
}) {
  const { sessionid } = use(params);
  const [session, setSession] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.reviewer
      .getSession(sessionid)
      .then((data) => setSession(data))
      .catch((err) => console.error("Error loading session details", err))
      .finally(() => setLoading(false));
  }, [sessionid]);

  if (loading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="w-6 h-6 border-2 border-[#28B872] border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!session) {
    return (
      <div className="flex-1 flex items-center justify-center p-6 text-xs text-slate-400">
        Session not found.
      </div>
    );
  }

  const logs = session.integrity_logs || [];
  const promptTurns = session.prompt_turns || [];

  return (
    <div className="max-w-6xl mx-auto p-6 space-y-6">
      <Link
        href="/reviewer"
        className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white transition-colors"
      >
        <ArrowLeft size={14} />
        <span>Back to Reviewer Dashboard</span>
      </Link>

      <div className="p-6 rounded-xl bg-[#12141A] border border-[#1E222D] flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-amber-500/10 text-amber-400 border border-amber-500/30">
            Session Inspection
          </span>
          <h1 className="text-xl font-bold text-white mt-1.5">
            {session.candidate?.first_name} {session.candidate?.last_name}
          </h1>
          <p className="text-xs text-slate-400 font-mono">
            {session.candidate?.email} • Challenge: {session.challenge?.title}
          </p>
        </div>

        <div className="text-right">
          <div className="text-2xl font-bold font-mono text-[#28B872]">
            {session.scorecard?.total_score || 0} / 100
          </div>
          <span className="text-[11px] text-slate-400">Total Scorecard</span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Proctoring Timeline & Flags */}
        <div className="p-5 rounded-xl bg-[#12141A] border border-[#1E222D] space-y-4">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <ShieldCheck size={18} className="text-[#28B872]" />
            <span>Proctoring Audit Trail ({logs.length} events)</span>
          </h2>

          <div className="space-y-2 max-h-96 overflow-y-auto">
            {logs.length === 0 ? (
              <p className="text-xs text-slate-500 p-4 text-center">
                Clean session audit trail. No flags recorded.
              </p>
            ) : (
              logs.map((log: any, idx: number) => (
                <div
                  key={idx}
                  className="p-3 rounded-lg bg-[#0B0C0F] border border-[#1E222D] flex items-start gap-2.5 text-xs"
                >
                  <Warning
                    size={16}
                    className={
                      log.severity === "high" || log.event_type === "tab_switch"
                        ? "text-[#E5484D] shrink-0 mt-0.5"
                        : "text-amber-400 shrink-0 mt-0.5"
                    }
                  />
                  <div className="flex-1">
                    <div className="flex items-center justify-between font-mono text-[11px]">
                      <span className="font-semibold text-slate-200">
                        {log.event_type}
                      </span>
                      <span className="text-slate-500">
                        {new Date(log.created_at || Date.now()).toLocaleTimeString()}
                      </span>
                    </div>
                    {log.details && (
                      <pre className="text-[10px] text-slate-400 font-mono mt-1 break-all whitespace-pre-wrap">
                        {JSON.stringify(log.details)}
                      </pre>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* AI Prompt History */}
        <div className="p-5 rounded-xl bg-[#12141A] border border-[#1E222D] space-y-4">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Robot size={18} className="text-cyan-400" />
            <span>AI Interaction Log ({promptTurns.length} turns)</span>
          </h2>

          <div className="space-y-3 max-h-96 overflow-y-auto">
            {promptTurns.length === 0 ? (
              <p className="text-xs text-slate-500 p-4 text-center">
                Candidate did not send prompts to the AI assistant.
              </p>
            ) : (
              promptTurns.map((turn: any, idx: number) => (
                <div
                  key={idx}
                  className="p-3 rounded-lg bg-[#0B0C0F] border border-[#1E222D] space-y-2 text-xs"
                >
                  <div className="flex items-center justify-between text-[11px] text-slate-500 font-mono">
                    <span>Turn #{turn.turn_index || idx + 1}</span>
                    <span>{turn.tokens_used || 0} tokens</span>
                  </div>
                  <div className="bg-[#12141A] p-2 rounded text-slate-300">
                    <span className="text-[10px] text-slate-500 uppercase block font-mono">
                      Candidate Prompt:
                    </span>
                    {turn.prompt}
                  </div>
                  {turn.assistant_response && (
                    <div className="bg-[#12141A] p-2 rounded text-slate-400 text-[11px]">
                      <span className="text-[10px] text-slate-500 uppercase block font-mono">
                        AI Output:
                      </span>
                      <div className="line-clamp-4">{turn.assistant_response}</div>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Submitted Code View */}
      {session.code_state && (
        <div className="p-5 rounded-xl bg-[#12141A] border border-[#1E222D] space-y-2">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Code size={18} className="text-[#28B872]" />
            <span>Final Submitted Code</span>
          </h2>
          <pre className="p-4 rounded-lg bg-[#0B0C0F] border border-[#1E222D] font-mono text-xs text-slate-200 overflow-x-auto">
            {session.code_state}
          </pre>
        </div>
      )}
    </div>
  );
}
