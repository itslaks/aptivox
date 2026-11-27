"use client";

import React from "react";

interface SplitPaneProps {
  left: React.ReactNode;
  right: React.ReactNode;
  splitPercent?: number;
}

export function SplitPane({
  left,
  right,
  splitPercent = 55,
}: SplitPaneProps) {
  return (
    <div className="flex-1 flex flex-col lg:flex-row w-full h-full overflow-hidden">
      <div
        className="flex-1 flex flex-col border-b lg:border-b-0 lg:border-r border-[#1E222D] overflow-hidden"
        style={{ flexBasis: `${splitPercent}%` }}
      >
        {left}
      </div>
      <div
        className="flex-1 flex flex-col overflow-hidden bg-[#0B0C0F]"
        style={{ flexBasis: `${100 - splitPercent}%` }}
      >
        {right}
      </div>
    </div>
  );
}
