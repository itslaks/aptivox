"use client";

import React from "react";

interface BlurhashAvatarProps {
  name: string;
  blurhash?: string | null;
  size?: number;
  className?: string;
}

export function BlurhashAvatar({
  name,
  size = 36,
  className = "",
}: BlurhashAvatarProps) {
  const initials = name
    ? name
        .split(" ")
        .map((n) => n[0])
        .slice(0, 2)
        .join("")
        .toUpperCase()
    : "U";

  // Generate a deterministic gradient color based on name
  let hash = 0;
  for (let i = 0; i < (name || "").length; i++) {
    hash = name.charCodeAt(i) + ((hash << 5) - hash);
  }
  const hue = Math.abs(hash) % 360;

  return (
    <div
      className={`inline-flex items-center justify-center rounded-full font-medium text-xs border border-white/10 select-none overflow-hidden ${className}`}
      style={{
        width: size,
        height: size,
        background: `linear-gradient(135deg, hsl(${hue}, 40%, 25%), hsl(${(hue + 45) % 360}, 50%, 15%))`,
        color: "#F1F5F9",
      }}
      title={name}
    >
      <span>{initials}</span>
    </div>
  );
}
