"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { AptivoxLogo } from "@/components/aptivox-logo";
import { EnvelopeSimple, ArrowRight, Sparkle } from "@phosphor-icons/react";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [devOtp, setDevOtp] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email) return;
    setLoading(true);
    setDevOtp(null);

    try {
      const res = await api.auth.sendOtp(email.trim().toLowerCase());
      if (res.dev_otp) {
        setDevOtp(res.dev_otp);
      }
      router.push(`/verify?email=${encodeURIComponent(email.trim().toLowerCase())}`);
    } catch (err: any) {
      alert(`Sign in error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative flex-1 flex items-center justify-center p-6 overflow-hidden bg-[#080A0F]">
      {/* Animated ambient gradient orbs */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-28 -left-24 w-96 h-96 rounded-full bg-emerald-500/20 blur-[120px] animate-float-orb"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-28 -right-24 w-[28rem] h-[28rem] rounded-full bg-cyan-500/20 blur-[130px] animate-float-orb-delayed"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[34rem] h-[34rem] rounded-full bg-indigo-500/10 blur-[150px]"
      />

      {/* Animated gradient border wrapper */}
      <div className="relative w-full max-w-md p-[1px] rounded-2xl bg-gradient-to-br from-emerald-400/50 via-cyan-400/30 to-indigo-500/50 animate-gradient-shift shadow-[0_0_50px_-12px_rgba(20,184,166,0.35)]">
        <div className="w-full bg-[#0F1219]/90 backdrop-blur-xl rounded-2xl p-8">
          <div className="flex items-center gap-3.5 mb-7">
            <AptivoxLogo
              size={44}
              className="shrink-0 drop-shadow-[0_0_14px_rgba(52,211,153,0.45)]"
            />
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl font-bold tracking-tight bg-gradient-to-r from-white via-emerald-200 to-cyan-300 bg-clip-text text-transparent animate-gradient-shift">
                  Aptivox
                </h1>
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-mono uppercase tracking-wider bg-emerald-500/15 text-emerald-300 border border-emerald-400/30">
                  <Sparkle size={10} weight="fill" />
                  AI Assessor
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-0.5">
                Sign in with a secure 6-digit OTP sent to your email.
              </p>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Work or Personal Email
              </label>
              <div className="flex items-center gap-2.5 bg-[#090B10]/90 border border-[#232938] rounded-xl px-3.5 py-2.5 focus-within:border-emerald-400/80 focus-within:shadow-[0_0_0_3px_rgba(52,211,153,0.12)] transition-all">
                <EnvelopeSimple size={18} className="text-emerald-400/80 shrink-0" />
                <input
                  required
                  type="email"
                  placeholder="you@company.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full bg-transparent text-xs text-slate-100 placeholder-slate-500 focus:outline-hidden"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 text-xs font-semibold rounded-xl bg-gradient-to-r from-emerald-400 via-teal-400 to-cyan-400 animate-gradient-shift text-slate-950 hover:brightness-110 hover:shadow-[0_0_24px_rgba(45,212,191,0.45)] disabled:opacity-50 transition-all flex items-center justify-center gap-2 cursor-pointer"
            >
              <span>{loading ? "Sending Code..." : "Send Verification Code"}</span>
              <ArrowRight size={14} weight="bold" />
            </button>
          </form>

          {devOtp && (
            <div className="mt-4 p-3 bg-emerald-950/30 border border-emerald-500/30 rounded-xl text-xs">
              <span className="text-[11px] text-emerald-300 font-mono block">
                [DEV_OTP_BYPASS] Code: <strong>{devOtp}</strong>
              </span>
            </div>
          )}

          <div className="mt-6 pt-4 border-t border-[#1E2433] flex items-center justify-between text-xs text-slate-400">
            <span>New to Aptivox?</span>
            <Link
              href="/register"
              className="text-emerald-400 hover:text-cyan-300 hover:underline font-medium transition-colors"
            >
              Create account
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
