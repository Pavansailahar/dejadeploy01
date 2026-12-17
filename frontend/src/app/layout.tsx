import type { Metadata } from "next";
import "./globals.css";
import { MemoryProvider } from "@/components/MemoryContext";

export const metadata: Metadata = {
  title: "DéjàDeploy — SRE Memory Console",
  description: "Your team never ships the same outage twice.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#090d16] text-gray-100 antialiased">
        <MemoryProvider>{children}</MemoryProvider>
      </body>
    </html>
  );
}
