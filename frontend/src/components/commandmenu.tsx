"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/lib/auth-store";
import {
  MagnifyingGlass,
  Code,
  ShieldCheck,
  UserGear,
  SignOut,
  X,
} from "@phosphor-icons/react";

export function CommandMenu() {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const router = useRouter();
  const { user, logout } = useAuthStore();

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((prev) => !prev);
      }
      if (e.key === "Escape") {
        setOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  if (!open) return null;

  const actions = [
    {
      title: "Candidate Portal",
      icon: <Code size={18} className="text-[#28B872]" />,
      path: "/candidate",
      role: ["candidate", "admin", "reviewer"],
    },
    {
      title: "Reviewer Console",
      icon: <ShieldCheck size={18} className="text-amber-400" />,
      path: "/reviewer",
      role: ["reviewer", "admin"],
    },
    {
      title: "Admin Dashboard",
      icon: <UserGear size={18} className="text-purple-400" />,
      path: "/admin",
      role: ["admin"],
    },
  ];

  const filtered = actions.filter((action) => {
    if (user && !action.role.includes(user.role)) return false;
    return action.title.toLowerCase().includes(search.toLowerCase());
  });

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-24 bg-black/60 backdrop-blur-xs">
      <div className="w-full max-w-lg bg-[#12141A] border border-[#1E222D] rounded-xl shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-100">
        <div className="flex items-center px-4 py-3 border-b border-[#1E222D]">
          <MagnifyingGlass size={20} className="text-slate-400 mr-2" />
          <input
            autoFocus
            type="text"
            placeholder="Type a command or jump to..."
            className="w-full bg-transparent text-sm text-slate-100 placeholder-slate-500 focus:outline-hidden"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button
            onClick={() => setOpen(false)}
            className="text-slate-400 hover:text-white"
          >
            <X size={18} />
          </button>
        </div>

        <div className="p-2 max-h-80 overflow-y-auto">
          {filtered.length === 0 ? (
            <p className="p-4 text-center text-xs text-slate-500">
              No matching shortcuts found.
            </p>
          ) : (
            filtered.map((item) => (
              <button
                key={item.path}
                onClick={() => {
                  setOpen(false);
                  router.push(item.path);
                }}
                className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm text-slate-200 hover:bg-[#181B23] hover:text-white transition-colors"
              >
                {item.icon}
                <span>{item.title}</span>
              </button>
            ))
          )}

          {user && (
            <div className="border-t border-[#1E222D] mt-2 pt-2">
              <button
                onClick={() => {
                  setOpen(false);
                  logout();
                  router.push("/login");
                }}
                className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm text-rose-400 hover:bg-rose-500/10 transition-colors"
              >
                <SignOut size={18} />
                <span>Log Out</span>
              </button>
            </div>
          )}
        </div>

        <div className="px-4 py-2 bg-[#0B0C0F] border-t border-[#1E222D] flex items-center justify-between text-[11px] text-slate-500">
          <span>Navigate with ⌘K / Ctrl+K</span>
          <span>ESC to close</span>
        </div>
      </div>
    </div>
  );
}
