import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/providers";
import { AppShell } from "@/components/appshell";
import { CommandMenu } from "@/components/commandmenu";

export const metadata: Metadata = {
  title: "SkillTest | AI-Assisted Assessment Platform",
  description:
    "Evaluate candidate prompting, reasoning, and debugging alongside AI assistants.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="antialiased bg-[#0B0C0F] text-[#F1F5F9]">
        <Providers>
          <AppShell>{children}</AppShell>
          <CommandMenu />
        </Providers>
      </body>
    </html>
  );
}
