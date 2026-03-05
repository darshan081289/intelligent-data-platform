"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Zap, Loader2, ArrowRight, CheckCircle2 } from "lucide-react";

interface DecisionAction {
  action: string;
  score: number;
  rationale: string;
  confidence: number;
}

interface DecisionResult {
  recommended_action: string;
  actions: DecisionAction[];
  context_summary: string;
}

export default function DecisionPage() {
  const [context, setContext] = useState("");
  const [goal, setGoal] = useState("");
  const [result, setResult] = useState<DecisionResult | null>(null);

  const decide = useMutation({
    mutationFn: () =>
      api
        .post("/decision/recommend", { context, goal })
        .then((r: { data: DecisionResult }) => r.data),
    onSuccess: setResult,
  });

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center gap-3">
        <Zap className="h-6 w-6 text-indigo-400" />
        <h1 className="text-2xl font-bold text-white">Decision Intelligence</h1>
      </div>

      <p className="text-gray-400 text-sm max-w-2xl">
        Describe a business situation and goal. The engine combines ML predictions
        with business rules to recommend the optimal action.
      </p>

      {/* Input */}
      <div className="space-y-4 rounded-xl border border-gray-700 bg-gray-800/60 p-5">
        <div className="space-y-1">
          <label className="text-xs text-gray-400 uppercase">Business Context</label>
          <textarea
            rows={4}
            value={context}
            onChange={(e) => setContext(e.target.value)}
            placeholder="e.g. Q3 revenue is 15% below target. Churn rate increased to 8.2%. New competitor entered market..."
            className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-gray-200 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs text-gray-400 uppercase">Business Goal</label>
          <input
            value={goal}
            onChange={(e) => setGoal(e.target.value)}
            placeholder="e.g. Maximise retention while maintaining profitability"
            className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
        <div className="flex justify-end">
          <button
            disabled={!context || !goal || decide.isPending}
            onClick={() => decide.mutate()}
            className="flex items-center gap-2 px-6 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-white transition"
          >
            {decide.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Analyse & Recommend
          </button>
        </div>
      </div>

      {/* Result */}
      {result && (
        <div className="space-y-4">
          {/* Recommended */}
          <div className="flex items-start gap-3 rounded-xl border border-emerald-700 bg-emerald-900/20 p-5">
            <CheckCircle2 className="h-5 w-5 text-emerald-400 flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-xs text-emerald-400 uppercase font-semibold mb-1">
                Recommended Action
              </p>
              <p className="text-white font-medium">{result.recommended_action}</p>
              {result.context_summary && (
                <p className="text-gray-400 text-sm mt-1">{result.context_summary}</p>
              )}
            </div>
          </div>

          {/* All actions */}
          <div className="space-y-3">
            {result.actions?.map((a, i) => (
              <div
                key={i}
                className={`rounded-xl border p-4 space-y-2 transition ${
                  a.action === result.recommended_action
                    ? "border-indigo-600 bg-indigo-900/20"
                    : "border-gray-700 bg-gray-800/40"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium text-white flex items-center gap-2">
                    <ArrowRight className="h-4 w-4 text-indigo-400" />
                    {a.action}
                  </span>
                  <span className="text-sm text-indigo-300 font-mono">
                    score: {a.score.toFixed(2)} · conf: {(a.confidence * 100).toFixed(0)}%
                  </span>
                </div>
                <p className="text-gray-400 text-sm">{a.rationale}</p>
                {/* Score bar */}
                <div className="h-1.5 bg-gray-700 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-indigo-500 rounded-full"
                    style={{ width: `${Math.min(a.score * 100, 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
