"use client";

import React, { useState, useEffect, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import { Key } from "@phosphor-icons/react";

function VerifyOtpContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const emailParam = searchParams.get("email") || "";

  const [email, setEmail] = useState(emailParam);
  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(false);
  const { login } = useAuthStore();

  useEffect(() => {
    if (emailParam) setEmail(emailParam);
  }, [emailParam]);

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!code || !email) return;
    setLoading(true);

    try {
      const res = await api.auth.verifyOtp(email.trim().toLowerCase(), code.trim());
      login(res.user, res.access_token);

      if (!res.user.onboarded && res.user.role === "candidate") {
        router.push("/onboarding");
      } else if (res.user.role === "admin") {
        router.push("/admin");
      } else if (res.user.role === "reviewer") {
        router.push("/reviewer");
      } else {
        router.push("/candidate");
      }
    } catch (err: any) {
      alert(`Verification failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full max-w-md bg-[#12141A] border border-[#1E222D] rounded-xl p-8 shadow-2xl">
      <div className="flex items-center gap-3 mb-6">
        <div className="w-10 h-10 rounded-lg bg-[#28B872]/20 text-[#28B872] flex items-center justify-center font-bold">
          <Key size={20} weight="bold" />
        </div>
        <div>
          <h1 className="text-lg font-bold text-white">Enter Access Code</h1>
          <p className="text-xs text-slate-400">
            We sent a 6-digit verification code to <strong>{email || "your email"}</strong>.
          </p>
        </div>
      </div>

      <form onSubmit={handleVerify} className="space-y-4">
        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1">
            6-Digit OTP Code
          </label>
          <input
            required
            autoFocus
            type="text"
            maxLength={6}
            placeholder="123456"
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
            className="w-full bg-[#0B0C0F] border border-[#1E222D] rounded-lg px-3 py-3 text-center font-mono text-lg tracking-widest text-[#28B872] focus:outline-hidden focus:border-[#28B872]"
          />
        </div>

        <button
          type="submit"
          disabled={loading || code.length < 6}
          className="w-full py-2.5 text-xs font-semibold rounded-lg bg-[#28B872] text-black hover:bg-[#22a063] disabled:opacity-50 transition-colors"
        >
          {loading ? "Verifying..." : "Verify & Access Platform"}
        </button>
      </form>
    </div>
  );
}

export default function VerifyPage() {
  return (
    <div className="flex-1 flex items-center justify-center p-6">
      <Suspense fallback={<div className="text-xs text-slate-500">Loading verification...</div>}>
        <VerifyOtpContent />
      </Suspense>
    </div>
  );
}
