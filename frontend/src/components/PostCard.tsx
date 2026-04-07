"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { FullResult } from "@/lib/api";

interface Props {
  post: FullResult;
  updatedAt: number; // unix ms
}

function formatTs(ts: number): string {
  return new Date(ts).toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function ScoreBadge({ score, pass }: { score: number | null; pass: boolean | null }) {
  if (score === null) return null;
  const pct = Math.round(score * 100);
  const color = pass
    ? "bg-green-100 text-green-700 ring-1 ring-green-300"
    : "bg-red-100 text-red-700 ring-1 ring-red-300";
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${color}`}>
      {pass ? "✓" : "✗"} Score {pct}%
    </span>
  );
}

export default function PostCard({ post, updatedAt }: Props) {
  const [evalOpen, setEvalOpen] = useState(false);
  const firstEval = post.metadata.evaluations?.[0];

  return (
    <article className="rounded-xl border border-gray-200 bg-white shadow-sm overflow-hidden">
      {/* Header */}
      <div className="border-b border-gray-100 bg-gray-50/50 px-6 py-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-lg font-semibold text-gray-900">{post.metadata.repo}</h2>
            <p className="mt-0.5 text-xs text-gray-400">
              {post.metadata.trajectory.join(" → ")}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {firstEval && (
              <ScoreBadge score={firstEval.score} pass={firstEval.test_pass} />
            )}
            {post.metadata.category && (
              <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-600 ring-1 ring-blue-200">
                {post.metadata.category}
              </span>
            )}
            <span className="rounded-full bg-gray-100 px-2.5 py-0.5 text-xs text-gray-500 ring-1 ring-gray-200">
              🕐 {formatTs(updatedAt)}
            </span>
          </div>
        </div>
      </div>

      {/* Markdown body */}
      <div className="px-6 py-5">
        <div className="prose prose-sm max-w-none prose-headings:font-semibold prose-a:text-blue-600">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {post.markdown || "_Nenhum conteúdo disponível._"}
          </ReactMarkdown>
        </div>
      </div>

      {/* Evaluation section */}
      {firstEval?.reasoning && (
        <div className="border-t border-gray-200">
          <button
            onClick={() => setEvalOpen((o) => !o)}
            className={`flex w-full items-center justify-between px-6 py-3 text-sm font-semibold transition-colors ${
              evalOpen
                ? "bg-indigo-600 text-white"
                : "bg-indigo-50 text-indigo-700 hover:bg-indigo-100"
            }`}
          >
            <span className="flex items-center gap-2">
              🤖 Ver avaliação do agente
            </span>
            <span className="text-base leading-none">{evalOpen ? "▲" : "▼"}</span>
          </button>

          {evalOpen && (
            <div className="border-t border-indigo-100 bg-indigo-50/60 px-6 py-4">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-indigo-500">
                {firstEval.evaluator}
              </p>
              <p className="text-sm text-gray-700 whitespace-pre-wrap leading-relaxed">
                {firstEval.reasoning}
              </p>
            </div>
          )}
        </div>
      )}
    </article>
  );
}
