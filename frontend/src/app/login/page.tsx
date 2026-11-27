"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { Lock, EnvelopeSimple, ArrowRight, ShieldCheck } from "@phosphor-icons/react";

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
      // Redirect to OTP verification page
      router.push(`/verify?email=${encodeURIComponent(email.trim().toLowerCase())}`);
    } catch (err: any) {
      alert(`Sign in error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 flex items-center justify-center p-6">
      <div className="w-full max-w-md bg-[#12141A] border border-[#1E222D] rounded-xl p-8 shadow-2xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded-lg bg-[#28B872]/20 text-[#28B872] flex items-center justify-center font-bold">
            <Lock size={20} weight="bold" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-white">Sign In with OTP</h1>
            <p className="text-xs text-slate-400">
              Enter your email to receive a secure 6-digit access code.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">
              Work or Personal Email
            </label>
            <div className="flex items-center gap-2 bg-[#0B0C0F] border border-[#1E222D] rounded-lg px-3 py-2 focus-within:border-[#28B872]">
              <EnvelopeSimple size={18} className="text-slate-500" />
              <input
                required
                type="email"
                placeholder="candidate@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full bg-transparent text-xs text-slate-200 placeholder-slate-600 focus:outline-hidden"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 text-xs font-semibold rounded-lg bg-[#28B872] text-black hover:bg-[#22a063] disabled:opacity-50 transition-colors flex items-center justify-center gap-2"
          >
            <span>{loading ? "Sending Code..." : "Send Verification Code"}</span>
            <ArrowRight size={14} weight="bold" />
          </button>
        </form>

        {devOtp && (
          <div className="mt-4 p-3 bg-emerald-950/20 border border-emerald-800/40 rounded-lg text-xs">
            <span className="text-[11px] text-emerald-400 font-mono block">
              [DEV_OTP_BYPASS] Code: <strong>{devOtp}</strong>
            </span>
          </div>
        )}

        <div className="mt-6 pt-4 border-t border-[#1E222D] flex items-center justify-between text-xs text-slate-400">
          <span>New candidate?</span>
          <Link href="/register" className="text-[#28B872] hover:underline font-medium">
            Create account
          </Link>
        </div>

        <div className="mt-4 p-3 bg-[#0B0C0F] rounded-lg border border-[#1E222D] text-[11px] text-slate-500 space-y-1">
          <div className="flex items-center gap-1.5 font-medium text-slate-400">
            <ShieldCheck size={14} />
            <span>Seeded Demo Accounts (Instant Access)</span>
          </div>
          <div className="font-mono text-[10px] space-y-0.5">
            <p>Admin: admin@example.com</p>
            <p>Reviewer: reviewer@example.com</p>
            <p>Candidate: candidate@example.com</p>
          </div>
        </div>
      </div>
    </div>
  );
}
