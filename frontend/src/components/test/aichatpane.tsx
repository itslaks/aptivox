"use client";

import React, { useState, useRef, useEffect } from "react";
import { api } from "@/lib/api";
import { TokenMeter } from "./tokenmeter";
import {
  Robot,
  PaperPlaneTilt,
  Copy,
  Check,
  Lightning,
} from "@phosphor-icons/react";

export interface AIChatMessage {
  id?: string;
  role: "user" | "assistant" | "system";
  content: string;
  tokens_used?: number;
  code_snippet?: string;
}

interface AIChatPaneProps {
  sessionId: string;
  tokensUsed: number;
  onApplyCode?: (code: string) => void;
  onTokensUpdated?: (newTotal: number) => void;
}

export function AIChatPane({
  sessionId,
  tokensUsed,
  onApplyCode,
  onTokensUpdated,
}: AIChatPaneProps) {
  const [messages, setMessages] = useState<AIChatMessage[]>([
    {
      role: "assistant",
      content:
        "Hello! I am your AI coding assistant for this assessment. You can ask me for hints, edge-case explanations, or code reviews. Keep in mind: your prompt economy and refinement will factor into your scorecard!",
    },
  ]);
  const [input, setInput] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim() || isSending) return;
    const promptText = input.trim();
    setInput("");

    const userMessage: AIChatMessage = {
      role: "user",
      content: promptText,
    };
    setMessages((prev) => [...prev, userMessage]);
    setIsSending(true);

    try {
      const res = await api.ai.prompt(sessionId, { prompt: promptText });
      const assistantMessage: AIChatMessage = {
        role: "assistant",
        content: res.response || res.message || "No response received",
        tokens_used: res.tokens_used,
        code_snippet: res.code_snippet,
      };
      setMessages((prev) => [...prev, assistantMessage]);
      if (res.total_tokens !== undefined && onTokensUpdated) {
        onTokensUpdated(res.total_tokens);
      } else if (res.tokens_used && onTokensUpdated) {
        onTokensUpdated(tokensUsed + res.tokens_used);
      }
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `⚠️ Failed to get AI response: ${err.message || "Network error"}`,
        },
      ]);
    } finally {
      setIsSending(false);
    }
  };

  const copyCode = (code: string, idx: number) => {
    navigator.clipboard.writeText(code);
    setCopiedIndex(idx);
    setTimeout(() => setCopiedIndex(null), 2000);
  };

  return (
    <div className="flex flex-col h-full bg-[#12141A]">
      <div className="p-3 border-b border-[#1E222D]">
        <TokenMeter tokensUsed={tokensUsed} />
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.map((msg, i) => (
          <div
            key={i}
            className={`flex gap-3 text-xs leading-relaxed ${
              msg.role === "user" ? "justify-end" : "justify-start"
            }`}
          >
            {msg.role !== "user" && (
              <div className="w-6 h-6 rounded-md bg-[#28B872]/20 text-[#28B872] flex items-center justify-center shrink-0 mt-0.5">
                <Robot size={15} />
              </div>
            )}

            <div
              className={`max-w-[85%] rounded-lg p-3 ${
                msg.role === "user"
                  ? "bg-[#28B872]/15 text-slate-100 border border-[#28B872]/30"
                  : "bg-[#0B0C0F] text-slate-200 border border-[#1E222D]"
              }`}
            >
              <div className="whitespace-pre-wrap">{msg.content}</div>

              {msg.code_snippet && (
                <div className="mt-2.5 rounded border border-[#1E222D] bg-[#12141A] p-2 relative group">
                  <div className="flex items-center justify-between pb-1 mb-1 border-b border-[#1E222D] text-[10px] text-slate-400 font-mono">
                    <span>Generated Code</span>
                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => copyCode(msg.code_snippet!, i)}
                        className="hover:text-white flex items-center gap-1"
                      >
                        {copiedIndex === i ? (
                          <Check size={12} className="text-[#22C55E]" />
                        ) : (
                          <Copy size={12} />
                        )}
                        <span>{copiedIndex === i ? "Copied" : "Copy"}</span>
                      </button>
                      {onApplyCode && (
                        <button
                          onClick={() => onApplyCode(msg.code_snippet!)}
                          className="text-[#28B872] hover:underline"
                        >
                          Insert
                        </button>
                      )}
                    </div>
                  </div>
                  <pre className="font-mono text-[11px] text-emerald-400 overflow-x-auto">
                    {msg.code_snippet}
                  </pre>
                </div>
              )}

              {msg.tokens_used && (
                <div className="mt-1 text-[10px] font-mono text-slate-500 flex items-center gap-1">
                  <Lightning size={11} />
                  <span>+{msg.tokens_used} tokens</span>
                </div>
              )}
            </div>
          </div>
        ))}

        {isSending && (
          <div className="flex gap-2 items-center text-xs text-slate-400">
            <Robot size={15} className="text-[#28B872] animate-pulse" />
            <span className="font-mono">Thinking...</span>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="p-3 border-t border-[#1E222D] bg-[#0B0C0F]">
        <div className="flex items-center gap-2 bg-[#12141A] rounded-lg border border-[#1E222D] px-3 py-1.5 focus-within:border-[#28B872]">
          <input
            type="text"
            placeholder="Ask AI assistant (Ctrl+Shift+L)..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
            className="w-full bg-transparent text-xs text-slate-200 placeholder-slate-500 focus:outline-hidden"
          />
          <button
            onClick={handleSend}
            disabled={!input.trim() || isSending}
            className="p-1 text-[#28B872] hover:text-[#22a063] disabled:text-slate-600 transition-colors"
          >
            <PaperPlaneTilt size={16} weight="bold" />
          </button>
        </div>
        <div className="flex items-center justify-between mt-1.5 px-1 text-[10px] text-slate-500 font-mono">
          <span>AI interactions affect scoring</span>
          <span>Press Enter to send</span>
        </div>
      </div>
    </div>
  );
}
