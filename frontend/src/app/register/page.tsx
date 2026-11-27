"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { UserPlus, CheckCircle } from "@phosphor-icons/react";

export default function RegisterPage() {
  const router = useRouter();
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [loading, setLoading] = useState(false);
  const [registered, setRegistered] = useState(false);

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await api.auth.register(firstName, lastName, email, phone);
      setRegistered(true);
    } catch (err: any) {
      alert(`Registration error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 flex items-center justify-center p-6">
      <div className="w-full max-w-md bg-[#12141A] border border-[#1E222D] rounded-xl p-8 shadow-2xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded-lg bg-[#28B872]/20 text-[#28B872] flex items-center justify-center font-bold">
            <UserPlus size={20} weight="bold" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-white">Candidate Registration</h1>
            <p className="text-xs text-slate-400">
              Create your candidate profile to take assigned coding assessments.
            </p>
          </div>
        </div>

        {registered ? (
          <div className="space-y-4 text-center py-4">
            <div className="w-12 h-12 rounded-full bg-emerald-500/20 text-[#22C55E] flex items-center justify-center mx-auto">
              <CheckCircle size={28} weight="bold" />
            </div>
            <h2 className="text-base font-semibold text-white">Account Created!</h2>
            <p className="text-xs text-slate-300">
              We have dispatched a verification email to <strong>{email}</strong>. Once verified, sign in with your email to launch your assessment.
            </p>
            <Link
              href={`/login?email=${encodeURIComponent(email)}`}
              className="inline-block mt-4 px-6 py-2 text-xs font-semibold rounded-lg bg-[#28B872] text-black hover:bg-[#22a063]"
            >
              Go to Sign In
            </Link>
          </div>
        ) : (
          <form onSubmit={handleRegister} className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-400 mb-1">First Name</label>
                <input
                  required
                  type="text"
                  placeholder="Jane"
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  className="w-full bg-[#0B0C0F] border border-[#1E222D] rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-hidden focus:border-[#28B872]"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-400 mb-1">Last Name</label>
                <input
                  required
                  type="text"
                  placeholder="Doe"
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                  className="w-full bg-[#0B0C0F] border border-[#1E222D] rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-hidden focus:border-[#28B872]"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">Email Address</label>
              <input
                required
                type="email"
                placeholder="jane.doe@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full bg-[#0B0C0F] border border-[#1E222D] rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-hidden focus:border-[#28B872]"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">Phone Number</label>
              <input
                required
                type="tel"
                placeholder="+1 555-0199"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full bg-[#0B0C0F] border border-[#1E222D] rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-hidden focus:border-[#28B872]"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 text-xs font-semibold rounded-lg bg-[#28B872] text-black hover:bg-[#22a063] disabled:opacity-50 transition-colors"
            >
              {loading ? "Registering..." : "Create Account"}
            </button>
          </form>
        )}

        <div className="mt-6 pt-4 border-t border-[#1E222D] flex items-center justify-between text-xs text-slate-400">
          <span>Already registered?</span>
          <Link href="/login" className="text-[#28B872] hover:underline font-medium">
            Sign In
          </Link>
        </div>
      </div>
    </div>
  );
}
