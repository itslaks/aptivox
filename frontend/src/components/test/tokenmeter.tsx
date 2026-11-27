"use client";

import React from "react";
import { Lightning, WarningCircle } from "@phosphor-icons/react";

interface TokenMeterProps {
  tokensUsed: number;
  tokenBudget?: number;
  amberPercent?: number;
  redPercent?: number;
}

export function TokenMeter({
  tokensUsed,
  tokenBudget = 10000,
  amberPercent = 70,
  redPercent = 90,
}: TokenMeterProps) {
  const percent = Math.min(100, Math.round((tokensUsed / tokenBudget) * 100));

  let colorClass = "bg-[#28B872]";
  let textClass = "text-[#28B872]";
  let isWarning = false;

  if (percent >= redPercent) {
    colorClass = "bg-[#E5484D]";
    textClass = "text-[#E5484D]";
    isWarning = true;
  } else if (percent >= amberPercent) {
    colorClass = "bg-[#E5A00D]";
    textClass = "text-[#E5A00D]";
    isWarning = true;
  }

  return (
    <div className="flex flex-col gap-1.5 p-2.5 rounded-lg bg-[#0B0C0F] border border-[#1E222D] text-xs">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5 font-medium text-slate-300">
          <Lightning size={14} className={textClass} weight="bold" />
          <span>AI Token Spend</span>
        </div>
        <div className="flex items-center gap-1 font-mono">
          <span className={`font-semibold ${textClass}`}>
            {tokensUsed.toLocaleString()}
          </span>
          <span className="text-slate-500">/ {tokenBudget.toLocaleString()}</span>
        </div>
      </div>

      <div className="w-full h-1.5 bg-[#181B23] rounded-full overflow-hidden relative">
        <div
          className={`h-full transition-all duration-300 rounded-full ${colorClass}`}
          style={{ width: `${percent}%` }}
        />
      </div>

      {isWarning && (
        <div className="flex items-center gap-1 text-[11px] text-[#E5A00D] mt-0.5">
          <WarningCircle size={13} weight="bold" />
          <span>
            {percent >= redPercent
              ? "High token consumption! Prompt efficiently to save score."
              : "Approaching token warning threshold."}
          </span>
        </div>
      )}
    </div>
  );
}
