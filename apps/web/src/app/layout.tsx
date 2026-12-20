
import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SMART DICE RL | Reinforcement Learning Lab",
  description:
    "An interactive reinforcement learning laboratory for the SMART DICE board game.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-screen">{children}</body>
    </html>
  );
}
