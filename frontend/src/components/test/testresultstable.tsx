"use client";

import React from "react";
import { CheckCircle, XCircle, Clock } from "@phosphor-icons/react";

export interface TestCaseResult {
  id?: string;
  name: string;
  passed: boolean;
  input?: string;
  expected?: string;
  actual?: string;
  runtime_ms?: number;
  stderr?: string;
  error?: string;
}

interface TestResultsTableProps {
  results: TestCaseResult[] | null;
  isRunning?: boolean;
}

export function TestResultsTable({
  results,
  isRunning = false,
}: TestResultsTableProps) {
  if (isRunning) {
    return (
      <div className="flex flex-col items-center justify-center p-8 gap-3 text-slate-400">
        <div className="w-6 h-6 border-2 border-[#28B872] border-t-transparent rounded-full animate-spin" />
        <span className="text-xs font-mono">Running sandbox test cases...</span>
      </div>
    );
  }

  if (!results || results.length === 0) {
    return (
      <div className="p-8 text-center text-xs text-slate-500 font-mono">
        Click &quot;Run Public Tests&quot; to execute your solution against test cases.
      </div>
    );
  }

  const passedCount = results.filter((r) => r.passed).length;
  const allPassed = passedCount === results.length;

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between px-1">
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-slate-300">Test Cases:</span>
          <span
            className={`text-xs font-mono font-bold px-2 py-0.5 rounded ${
              allPassed
                ? "bg-[#22C55E]/10 text-[#22C55E] border border-[#22C55E]/30"
                : "bg-[#E5484D]/10 text-[#E5484D] border border-[#E5484D]/30"
            }`}
          >
            {passedCount} / {results.length} Passed
          </span>
        </div>
      </div>

      <div className="divide-y divide-[#1E222D] rounded-lg border border-[#1E222D] bg-[#0B0C0F] overflow-hidden text-xs">
        {results.map((test, idx) => (
          <div key={idx} className="p-3 flex flex-col gap-2 hover:bg-[#12141A]/60 transition-colors">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                {test.passed ? (
                  <CheckCircle size={16} className="text-[#22C55E]" weight="bold" />
                ) : (
                  <XCircle size={16} className="text-[#E5484D]" weight="bold" />
                )}
                <span className="font-semibold text-slate-200">{test.name}</span>
              </div>
              {test.runtime_ms !== undefined && (
                <div className="flex items-center gap-1 text-slate-500 font-mono text-[11px]">
                  <Clock size={12} />
                  <span>{test.runtime_ms} ms</span>
                </div>
              )}
            </div>

            {test.input && (
              <div className="grid grid-cols-2 gap-2 mt-1">
                <div className="bg-[#12141A] p-2 rounded border border-[#1E222D]">
                  <span className="text-[10px] text-slate-500 uppercase font-mono block mb-1">
                    Input
                  </span>
                  <pre className="font-mono text-slate-300 whitespace-pre-wrap break-all">
                    {test.input}
                  </pre>
                </div>
                <div className="bg-[#12141A] p-2 rounded border border-[#1E222D]">
                  <span className="text-[10px] text-slate-500 uppercase font-mono block mb-1">
                    Expected
                  </span>
                  <pre className="font-mono text-[#22C55E] whitespace-pre-wrap break-all">
                    {test.expected}
                  </pre>
                </div>
              </div>
            )}

            {!test.passed && (test.actual || test.stderr || test.error) && (
              <div className="bg-rose-950/20 border border-rose-900/30 p-2 rounded">
                <span className="text-[10px] text-rose-400 uppercase font-mono block mb-1">
                  Actual Output / Error
                </span>
                <pre className="font-mono text-rose-300 text-xs whitespace-pre-wrap break-all">
                  {test.actual || test.stderr || test.error}
                </pre>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
