"use client";

import React, { useState, useEffect, useRef } from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { AIChatPane } from "./aichatpane";
import { TestResultsTable, TestCaseResult } from "./testresultstable";
import { ProctorMonitor } from "../proctor/proctormonitor";
import { SplitPane } from "./splitpane";
import {
  Play,
  PaperPlaneRight,
  Clock,
  Bug,
  Code,
  ChatCircleText,
  ArrowsCounterClockwise,
} from "@phosphor-icons/react";

// Dynamically import Monaco Editor to avoid SSR errors
const Editor = dynamic(() => import("@monaco-editor/react"), { ssr: false });

interface CandidateTestWorkspaceProps {
  session: any;
}

export function CandidateTestWorkspace({
  session: initialSession,
}: CandidateTestWorkspaceProps) {
  const router = useRouter();
  const [session, setSession] = useState(initialSession);
  const [code, setCode] = useState(
    initialSession?.code_state ||
      initialSession?.challenge?.starter_code?.[initialSession?.language || "python"] ||
      ""
  );
  const [language, setLanguage] = useState(initialSession?.language || "python");
  const [tokensUsed, setTokensUsed] = useState(initialSession?.tokens_used || 0);
  const [testResults, setTestResults] = useState<TestCaseResult[] | null>(
    initialSession?.test_results || null
  );
  const [isRunningTests, setIsRunningTests] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [activeTab, setActiveTab] = useState<"ai" | "tests">("ai");
  const [remainingSeconds, setRemainingSeconds] = useState(
    initialSession?.remaining_seconds || 3600
  );
  const [bugInjected, setBugInjected] = useState(
    initialSession?.status === "bug_injected" || initialSession?.bug_injected || false
  );

  const autosaveTimerRef = useRef<NodeJS.Timeout | null>(null);

  // Timer countdown
  useEffect(() => {
    const timer = setInterval(() => {
      setRemainingSeconds((prev: number) => {
        if (prev <= 1) {
          clearInterval(timer);
          handleSubmit();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  // Autosave code debounce
  useEffect(() => {
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    autosaveTimerRef.current = setTimeout(async () => {
      try {
        await api.sessions.autosave(session.id, {
          code,
          language,
        });
      } catch (e) {
        console.error("Autosave failed", e);
      }
    }, 3000);

    return () => {
      if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    };
  }, [code, language, session.id]);

  const handleRunTests = async () => {
    setIsRunningTests(true);
    setActiveTab("tests");
    try {
      const res = await api.sessions.runTests(session.id, { code, language });
      setTestResults(res.results || []);
      if (res.bug_injected) {
        setBugInjected(true);
      }
    } catch (err: any) {
      alert(`Test execution error: ${err.message}`);
    } finally {
      setIsRunningTests(false);
    }
  };

  const handleSubmit = async () => {
    if (!confirm("Are you sure you want to submit your final assessment?")) return;
    setIsSubmitting(true);
    try {
      await api.sessions.submit(session.id);
      router.push(`/candidate/report/${session.id}`);
    } catch (err: any) {
      alert(`Submission error: ${err.message}`);
      setIsSubmitting(false);
    }
  };

  const formatTime = (secs: number) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m.toString().padStart(2, "0")}:${s.toString().padStart(2, "0")}`;
  };

  return (
    <div className="flex flex-col h-[calc(100vh-3.5rem)] overflow-hidden bg-[#0B0C0F]">
      {/* Top action bar */}
      <div className="h-12 border-b border-[#1E222D] bg-[#12141A] px-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-xs font-semibold text-white truncate max-w-xs">
            {session.challenge?.title || "Coding Assessment"}
          </span>
          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-[#181B23] border border-[#1E222D] text-slate-400">
            {language}
          </span>
        </div>

        {bugInjected && (
          <div className="flex items-center gap-1.5 px-2.5 py-1 bg-amber-500/15 border border-amber-500/40 rounded-full text-[11px] font-semibold text-amber-300 animate-pulse">
            <Bug size={14} weight="bold" />
            <span>Bug Injected! Isolate and fix the regression</span>
          </div>
        )}

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5 text-xs font-mono px-2.5 py-1 bg-[#0B0C0F] border border-[#1E222D] rounded-md text-slate-200">
            <Clock size={14} className="text-[#28B872]" />
            <span>{formatTime(remainingSeconds)}</span>
          </div>

          <ProctorMonitor sessionId={session.id} />

          <button
            onClick={handleRunTests}
            disabled={isRunningTests}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-md bg-[#181B23] border border-[#1E222D] text-slate-200 hover:text-white hover:border-slate-600 transition-colors"
          >
            <Play size={14} className="text-[#28B872]" weight="bold" />
            <span>{isRunningTests ? "Running..." : "Run Tests"}</span>
          </button>

          <button
            onClick={handleSubmit}
            disabled={isSubmitting}
            className="flex items-center gap-1.5 px-3.5 py-1.5 text-xs font-semibold rounded-md bg-[#28B872] text-black hover:bg-[#22a063] transition-colors"
          >
            <PaperPlaneRight size={14} weight="bold" />
            <span>{isSubmitting ? "Submitting..." : "Submit"}</span>
          </button>
        </div>
      </div>

      {/* Main split workspace */}
      <SplitPane
        left={
          <div className="flex flex-col h-full bg-[#0B0C0F]">
            <div className="flex items-center justify-between px-4 py-2 border-b border-[#1E222D] text-xs text-slate-400">
              <span className="font-mono text-[11px]">solution.{language === "python" ? "py" : "js"}</span>
              <button
                onClick={() => {
                  if (confirm("Reset code to starter template?")) {
                    setCode(session.challenge?.starter_code?.[language] || "");
                  }
                }}
                className="flex items-center gap-1 hover:text-white transition-colors"
                title="Reset code"
              >
                <ArrowsCounterClockwise size={13} />
                <span>Reset</span>
              </button>
            </div>
            <div className="flex-1">
              <Editor
                height="100%"
                theme="vs-dark"
                language={language === "python" ? "python" : "javascript"}
                value={code}
                onChange={(val: string | undefined) => setCode(val || "")}
                options={{
                  fontSize: 13,
                  fontFamily: "var(--font-jetbrains-mono, monospace)",
                  minimap: { enabled: false },
                  scrollBeyondLastLine: false,
                  automaticLayout: true,
                }}
              />
            </div>
          </div>
        }
        right={
          <div className="flex flex-col h-full bg-[#12141A]">
            <div className="flex border-b border-[#1E222D] text-xs">
              <button
                onClick={() => setActiveTab("ai")}
                className={`flex items-center gap-1.5 px-4 py-2.5 font-medium transition-colors border-b-2 ${
                  activeTab === "ai"
                    ? "border-[#28B872] text-[#28B872] bg-white/5"
                    : "border-transparent text-slate-400 hover:text-white"
                }`}
              >
                <ChatCircleText size={16} />
                <span>AI Assistant</span>
              </button>

              <button
                onClick={() => setActiveTab("tests")}
                className={`flex items-center gap-1.5 px-4 py-2.5 font-medium transition-colors border-b-2 ${
                  activeTab === "tests"
                    ? "border-[#28B872] text-[#28B872] bg-white/5"
                    : "border-transparent text-slate-400 hover:text-white"
                }`}
              >
                <Code size={16} />
                <span>Test Cases {testResults && `(${testResults.filter((t) => t.passed).length}/${testResults.length})`}</span>
              </button>
            </div>

            <div className="flex-1 overflow-hidden">
              {activeTab === "ai" ? (
                <AIChatPane
                  sessionId={session.id}
                  tokensUsed={tokensUsed}
                  onTokensUpdated={setTokensUsed}
                  onApplyCode={(snippet) => setCode((prev: string) => prev + "\n\n" + snippet)}
                />
              ) : (
                <div className="p-4 h-full overflow-y-auto">
                  <TestResultsTable
                    results={testResults}
                    isRunning={isRunningTests}
                  />
                </div>
              )}
            </div>
          </div>
        }
      />
    </div>
  );
}
