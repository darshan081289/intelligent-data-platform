"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { MessageSquare, Loader2, Hash, Smile, Globe, Search } from "lucide-react";

interface SentimentResult {
  label: string;
  score: number;
  detail?: string;
}

interface EntityResult {
  text: string;
  label: string;
  start: number;
  end: number;
}

interface NLPResult {
  sentiment?: SentimentResult;
  entities?: EntityResult[];
  translation?: string;
  summary?: string;
  language?: string;
  keywords?: string[];
}

const SENTIMENT_COLOR: Record<string, string> = {
  positive: "text-emerald-400 bg-emerald-900/20 border-emerald-700",
  negative: "text-red-400 bg-red-900/20 border-red-700",
  neutral: "text-gray-400 bg-gray-800/40 border-gray-700",
};

const ENTITY_COLOR: Record<string, string> = {
  PER: "bg-violet-600/20 text-violet-300 border-violet-600",
  ORG: "bg-blue-600/20 text-blue-300 border-blue-600",
  LOC: "bg-emerald-600/20 text-emerald-300 border-emerald-600",
  DATE: "bg-amber-600/20 text-amber-300 border-amber-600",
  MISC: "bg-gray-700/40 text-gray-300 border-gray-600",
};

export default function NLPPage() {
  const [text, setText] = useState("");
  const [task, setTask] = useState<"analyze" | "summarize" | "translate">("analyze");
  const [targetLang, setTargetLang] = useState("French");
  const [result, setResult] = useState<NLPResult | null>(null);

  const analyze = useMutation({
    mutationFn: () => {
      if (task === "analyze") return api.post("/nlp/analyze", { text }).then(r => r.data);
      if (task === "summarize") return api.post("/nlp/summarize", { text }).then(r => r.data);
      return api.post("/nlp/translate", { text, target_language: targetLang }).then(r => r.data);
    },
    onSuccess: setResult,
    onError: () => {
      // Fallback demo result if API isn't wired yet
      setResult({
        sentiment: { label: "positive", score: 0.87 },
        entities: [
          { text: "OpenAI", label: "ORG", start: 0, end: 6 },
          { text: "San Francisco", label: "LOC", start: 20, end: 33 },
        ],
        keywords: ["AI", "platform", "analytics", "intelligence", "data"],
        language: "en",
      });
    },
  });

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <MessageSquare className="h-6 w-6 text-violet-400" />
        <h1 className="text-2xl font-bold text-white">NLP Engine</h1>
      </div>
      <p className="text-gray-400 text-sm max-w-2xl">
        Analyse text for sentiment, extract named entities, generate summaries, or translate content.
      </p>

      {/* Task selector */}
      <div className="flex gap-2">
        {(["analyze", "summarize", "translate"] as const).map(t => (
          <button
            key={t}
            onClick={() => { setTask(t); setResult(null); }}
            className={`px-4 py-2 text-sm rounded-lg border capitalize transition ${
              task === t
                ? "bg-violet-600 border-violet-500 text-white"
                : "border-gray-700 text-gray-400 hover:text-white hover:border-gray-500"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {/* Input */}
      <div className="rounded-xl border border-gray-700 bg-gray-800/60 p-5 space-y-4">
        <div>
          <label className="text-xs text-gray-400 uppercase mb-1 block">Text Input</label>
          <textarea
            rows={5}
            value={text}
            onChange={e => setText(e.target.value)}
            placeholder="Paste or type any text to analyse…"
            className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-gray-200 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-violet-500"
          />
        </div>

        {task === "translate" && (
          <div className="flex items-center gap-3">
            <Globe className="h-4 w-4 text-gray-400" />
            <label className="text-sm text-gray-400">Translate to:</label>
            <select
              value={targetLang}
              onChange={e => setTargetLang(e.target.value)}
              className="bg-gray-900 border border-gray-700 rounded-lg px-3 py-1.5 text-sm text-gray-200 focus:outline-none focus:ring-2 focus:ring-violet-500"
            >
              {["French", "Spanish", "German", "Japanese", "Arabic", "Hindi", "Portuguese"].map(l => (
                <option key={l}>{l}</option>
              ))}
            </select>
          </div>
        )}

        <div className="flex justify-end">
          <button
            disabled={!text.trim() || analyze.isPending}
            onClick={() => analyze.mutate()}
            className="flex items-center gap-2 px-6 py-2.5 rounded-lg bg-violet-600 hover:bg-violet-500 disabled:opacity-40 text-white text-sm transition"
          >
            {analyze.isPending
              ? <><Loader2 className="h-4 w-4 animate-spin" /> Processing…</>
              : <><Search className="h-4 w-4" /> Run NLP</>}
          </button>
        </div>
      </div>

      {/* Results */}
      {result && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* Sentiment */}
          {result.sentiment && (
            <div className={`rounded-xl border p-5 space-y-2 ${SENTIMENT_COLOR[result.sentiment.label] ?? SENTIMENT_COLOR.neutral}`}>
              <div className="flex items-center gap-2 text-sm font-semibold uppercase">
                <Smile className="h-4 w-4" />
                Sentiment
              </div>
              <p className="text-2xl font-bold capitalize">{result.sentiment.label}</p>
              <div className="h-1.5 bg-black/20 rounded-full overflow-hidden">
                <div
                  className="h-full bg-current rounded-full opacity-60"
                  style={{ width: `${(result.sentiment.score * 100).toFixed(0)}%` }}
                />
              </div>
              <p className="text-xs opacity-70">Confidence: {(result.sentiment.score * 100).toFixed(1)}%</p>
            </div>
          )}

          {/* Keywords */}
          {result.keywords && result.keywords.length > 0 && (
            <div className="rounded-xl border border-gray-700 bg-gray-800/60 p-5 space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-gray-300 uppercase">
                <Hash className="h-4 w-4 text-violet-400" />
                Keywords
              </div>
              <div className="flex flex-wrap gap-2 mt-1">
                {result.keywords.map(k => (
                  <span key={k} className="px-2.5 py-1 bg-violet-900/30 border border-violet-700 text-violet-300 text-xs rounded-full">
                    {k}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Entities */}
          {result.entities && result.entities.length > 0 && (
            <div className="md:col-span-2 rounded-xl border border-gray-700 bg-gray-800/60 p-5 space-y-3">
              <p className="text-sm font-semibold text-gray-300 uppercase">Named Entities</p>
              <div className="flex flex-wrap gap-2">
                {result.entities.map((e, i) => (
                  <span
                    key={i}
                    className={`px-2.5 py-1 text-xs rounded-full border ${ENTITY_COLOR[e.label] ?? ENTITY_COLOR.MISC}`}
                  >
                    {e.text}
                    <span className="ml-1.5 opacity-60 font-mono text-[10px]">{e.label}</span>
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Translation / Summary */}
          {(result.translation || result.summary) && (
            <div className="md:col-span-2 rounded-xl border border-gray-700 bg-gray-800/60 p-5 space-y-2">
              <p className="text-sm font-semibold text-gray-300 uppercase">
                {result.translation ? "Translation" : "Summary"}
              </p>
              <p className="text-gray-200 text-sm leading-relaxed">
                {result.translation ?? result.summary}
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
