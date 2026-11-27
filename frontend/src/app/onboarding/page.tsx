"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import { Sparkle, Check } from "@phosphor-icons/react";

const AVAILABLE_SKILLS = [
  "Python",
  "JavaScript",
  "TypeScript",
  "Algorithms & Data Structures",
  "System Design",
  "Debugging & Regression Analysis",
  "LLM Prompt Engineering",
  "Full-Stack Development",
  "Backend APIs",
  "SQL & Database Optimization",
];

export default function OnboardingPage() {
  const router = useRouter();
  const { user, updateUser } = useAuthStore();
  const [selectedSkills, setSelectedSkills] = useState<string[]>(user?.skills || ["Python"]);
  const [loading, setLoading] = useState(false);

  const toggleSkill = (skill: string) => {
    setSelectedSkills((prev) =>
      prev.includes(skill) ? prev.filter((s) => s !== skill) : [...prev, skill]
    );
  };

  const handleComplete = async () => {
    if (selectedSkills.length === 0) {
      alert("Please select at least one skill.");
      return;
    }
    setLoading(true);
    try {
      const res = await api.auth.onboarding(selectedSkills);
      updateUser({ skills: selectedSkills, onboarded: true });
      router.push("/candidate");
    } catch (err: any) {
      alert(`Onboarding error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 flex items-center justify-center p-6">
      <div className="w-full max-w-lg bg-[#12141A] border border-[#1E222D] rounded-xl p-8 shadow-2xl space-y-6">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-[#28B872]/20 text-[#28B872] flex items-center justify-center font-bold">
            <Sparkle size={20} weight="bold" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-white">Select Your Skillset</h1>
            <p className="text-xs text-slate-400">
              Personalize your coding assessment environment and assistant prompts.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2.5">
          {AVAILABLE_SKILLS.map((skill) => {
            const isSelected = selectedSkills.includes(skill);
            return (
              <button
                key={skill}
                type="button"
                onClick={() => toggleSkill(skill)}
                className={`p-3 rounded-lg border text-left text-xs font-medium flex items-center justify-between transition-all ${
                  isSelected
                    ? "bg-[#28B872]/15 border-[#28B872] text-white"
                    : "bg-[#0B0C0F] border-[#1E222D] text-slate-400 hover:border-slate-700 hover:text-slate-200"
                }`}
              >
                <span>{skill}</span>
                {isSelected && <Check size={14} className="text-[#28B872]" weight="bold" />}
              </button>
            );
          })}
        </div>

        <button
          onClick={handleComplete}
          disabled={loading || selectedSkills.length === 0}
          className="w-full py-2.5 text-xs font-semibold rounded-lg bg-[#28B872] text-black hover:bg-[#22a063] disabled:opacity-50 transition-colors"
        >
          {loading ? "Saving Profile..." : "Complete & Enter Candidate Portal"}
        </button>
      </div>
    </div>
  );
}
