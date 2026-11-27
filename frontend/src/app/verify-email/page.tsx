"use client";

import React, { useEffect, useState, Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { CheckCircle, XCircle } from "@phosphor-icons/react";

function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token") || "";
  const [status, setStatus] = useState<"loading" | "success" | "error">("loading");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!token) {
      setStatus("error");
      setMessage("Missing or invalid verification token.");
      return;
    }

    api.auth
      .verifyEmail(token)
      .then((res) => {
        setStatus("success");
        setMessage(res.message || "Your email address has been verified successfully!");
      })
      .catch((err) => {
        setStatus("error");
        setMessage(err.message || "Verification link has expired or is invalid.");
      });
  }, [token]);

  return (
    <div className="w-full max-w-md bg-[#12141A] border border-[#1E222D] rounded-xl p-8 shadow-2xl text-center">
      {status === "loading" && (
        <div className="flex flex-col items-center gap-3 py-6">
          <div className="w-8 h-8 border-2 border-[#28B872] border-t-transparent rounded-full animate-spin" />
          <p className="text-xs text-slate-400">Verifying your email token...</p>
        </div>
      )}

      {status === "success" && (
        <div className="space-y-4 py-4">
          <div className="w-12 h-12 rounded-full bg-emerald-500/20 text-[#22C55E] flex items-center justify-center mx-auto">
            <CheckCircle size={28} weight="bold" />
          </div>
          <h1 className="text-base font-semibold text-white">Email Verified!</h1>
          <p className="text-xs text-slate-300">{message}</p>
          <Link
            href="/login"
            className="inline-block mt-4 px-6 py-2 text-xs font-semibold rounded-lg bg-[#28B872] text-black hover:bg-[#22a063]"
          >
            Sign In with OTP
          </Link>
        </div>
      )}

      {status === "error" && (
        <div className="space-y-4 py-4">
          <div className="w-12 h-12 rounded-full bg-rose-500/20 text-[#E5484D] flex items-center justify-center mx-auto">
            <XCircle size={28} weight="bold" />
          </div>
          <h1 className="text-base font-semibold text-white">Verification Failed</h1>
          <p className="text-xs text-rose-300">{message}</p>
          <Link
            href="/login"
            className="inline-block mt-4 px-6 py-2 text-xs font-semibold rounded-lg bg-[#181B23] border border-[#1E222D] text-slate-200 hover:text-white"
          >
            Back to Sign In
          </Link>
        </div>
      )}
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <div className="flex-1 flex items-center justify-center p-6">
      <Suspense fallback={<div className="text-xs text-slate-500">Loading...</div>}>
        <VerifyEmailContent />
      </Suspense>
    </div>
  );
}
