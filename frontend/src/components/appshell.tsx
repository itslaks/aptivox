"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { useRouter, usePathname } from "next/navigation";
import { useAuthStore } from "@/lib/auth-store";
import { BlurhashAvatar } from "./blurhashavatar";
import { SafeMenu } from "./safemenu";
import { AptivoxLogo } from "./aptivox-logo";
import {
  Code,
  ShieldCheck,
  UserGear,
  SignOut,
  Command,
} from "@phosphor-icons/react";

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, isAuthenticated, logout, initialize } = useAuthStore();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    initialize();
  }, [initialize]);

  const fullName = user
    ? `${user.first_name || ""} ${user.last_name || ""}`.trim() || user.email
    : "";

  const roleBadgeColors: Record<string, string> = {
    admin: "bg-purple-500/10 text-purple-400 border-purple-500/30",
    reviewer: "bg-amber-500/10 text-amber-400 border-amber-500/30",
    candidate: "bg-emerald-500/10 text-emerald-400 border-emerald-500/30",
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#0B0C0F] text-[#F1F5F9]">
      <header className="sticky top-0 z-40 h-14 border-b border-[#1E222D] bg-[#0B0C0F]/90 backdrop-blur-md px-4 sm:px-6 flex items-center justify-between">
        <div className="flex items-center gap-6">
          <Link href="/" className="flex items-center gap-2.5 group">
            <AptivoxLogo
              size={28}
              className="group-hover:scale-105 transition-transform drop-shadow-[0_0_8px_rgba(20,184,166,0.35)]"
            />
            <div className="flex items-baseline gap-1.5">
              <span className="font-bold text-base tracking-tight text-white">
                Aptivox
              </span>
              <span className="text-[10px] uppercase font-mono tracking-wider text-emerald-400 font-semibold">
                AI Assessor
              </span>
            </div>
          </Link>

          {isAuthenticated && user && (
            <nav className="hidden md:flex items-center gap-1 text-sm font-medium">
              <Link
                href="/candidate"
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md transition-colors ${
                  pathname.startsWith("/candidate")
                    ? "bg-[#181B23] text-white"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                <Code size={16} />
                <span>Candidate</span>
              </Link>

              {(user.role === "reviewer" || user.role === "admin") && (
                <Link
                  href="/reviewer"
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md transition-colors ${
                    pathname.startsWith("/reviewer")
                      ? "bg-[#181B23] text-white"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  <ShieldCheck size={16} />
                  <span>Reviewer</span>
                </Link>
              )}

              {user.role === "admin" && (
                <Link
                  href="/admin"
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md transition-colors ${
                    pathname.startsWith("/admin")
                      ? "bg-[#181B23] text-white"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  <UserGear size={16} />
                  <span>Admin</span>
                </Link>
              )}
            </nav>
          )}
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => {
              window.dispatchEvent(
                new KeyboardEvent("keydown", { key: "k", metaKey: true })
              );
            }}
            className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 text-xs text-slate-400 bg-[#12141A] border border-[#1E222D] rounded-md hover:border-slate-700 transition-colors"
          >
            <Command size={14} />
            <span>Search</span>
            <kbd className="px-1 py-0.5 text-[10px] bg-black/40 rounded border border-white/10 font-mono">
              ⌘K
            </kbd>
          </button>

          {isAuthenticated && user ? (
            <SafeMenu
              trigger={
                <div className="flex items-center gap-2.5 p-1 rounded-full hover:bg-white/5 transition-colors">
                  <BlurhashAvatar
                    name={fullName}
                    blurhash={user.blurhash}
                    size={30}
                  />
                  <div className="hidden lg:flex flex-col text-left">
                    <span className="text-xs font-medium text-slate-200 leading-tight">
                      {fullName}
                    </span>
                    <span
                      className={`text-[10px] uppercase font-mono px-1.5 py-0.2 rounded border w-fit mt-0.5 ${
                        roleBadgeColors[user.role] || ""
                      }`}
                    >
                      {user.role}
                    </span>
                  </div>
                </div>
              }
            >
              <div className="px-3 py-2 border-b border-[#1E222D]">
                <p className="text-xs font-semibold text-white">{fullName}</p>
                <p className="text-[11px] text-slate-400 font-mono truncate">
                  {user.email}
                </p>
              </div>
              <div className="p-1">
                <button
                  onClick={() => {
                    logout();
                    router.push("/login");
                  }}
                  className="w-full flex items-center gap-2 px-3 py-2 text-xs text-rose-400 hover:bg-rose-500/10 rounded-md transition-colors"
                >
                  <SignOut size={16} />
                  <span>Sign out</span>
                </button>
              </div>
            </SafeMenu>
          ) : (
            <Link
              href="/login"
              className="px-3 py-1.5 text-xs font-semibold rounded-md bg-[#28B872] text-black hover:bg-[#22a063] transition-colors"
            >
              Sign In
            </Link>
          )}
        </div>
      </header>

      <main className="flex-1 flex flex-col">{children}</main>
    </div>
  );
}
