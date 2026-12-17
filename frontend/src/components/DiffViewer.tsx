"use client";

import React from "react";

const CONFIG_KEY_RE = /\b([A-Z][A-Z0-9_]{2,}|max_client_conn|default_pool_size)\b/g;

function highlightConfigKeys(line: string, keys: string[]) {
  if (!keys.length) return line;
  const parts = line.split(CONFIG_KEY_RE);
  return parts.map((part, idx) =>
    keys.includes(part) ? (
      <mark key={idx} className="rounded bg-amber-500/25 px-1 text-amber-200 font-semibold">
        {part}
      </mark>
    ) : (
      <React.Fragment key={idx}>{part}</React.Fragment>
    )
  );
}

export function DiffViewer({ diff, configKeys }: { diff: string; configKeys: string[] }) {
  const lines = diff.split("\n");
  return (
    <div className="overflow-hidden rounded-xl border border-gray-800 bg-[#0b101b]">
      <div className="flex items-center justify-between border-b border-gray-800 bg-gray-900/70 px-4 py-2 text-xs text-gray-400">
        <span className="font-mono">Unified Diff</span>
        {configKeys.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-gray-500">Keys:</span>
            {configKeys.map((k) => (
              <span
                key={k}
                className="rounded border border-amber-500/30 bg-amber-500/10 px-1.5 py-0.5 font-mono text-[11px] text-amber-300"
              >
                {k}
              </span>
            ))}
          </div>
        )}
      </div>
      <div className="max-h-[620px] overflow-auto font-mono text-xs leading-6">
        {lines.map((line, i) => {
          const isAdd = line.startsWith("+") && !line.startsWith("+++");
          const isDel = line.startsWith("-") && !line.startsWith("---");
          const isHeader =
            line.startsWith("diff --git") ||
            line.startsWith("@@") ||
            line.startsWith("---") ||
            line.startsWith("+++");
          return (
            <div
              key={i}
              className={`flex px-3 ${
                isAdd
                  ? "bg-emerald-500/10 text-emerald-200"
                  : isDel
                  ? "bg-rose-500/10 text-rose-200"
                  : isHeader
                  ? "bg-sky-500/10 text-sky-300 font-semibold"
                  : "text-gray-400"
              }`}
            >
              <span className="mr-3 w-8 select-none text-right text-gray-600">{i + 1}</span>
              <span className="whitespace-pre-wrap break-all">{highlightConfigKeys(line, configKeys)}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
