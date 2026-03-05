"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import {
  BarChart2,
  TrendingUp,
  MessageSquare,
  Loader2,
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";

export default function AnalyticsPage() {
  const [nlQuery, setNlQuery] = useState("");
  const [result, setResult] = useState<{ sql: string; data: Record<string, unknown>[] } | null>(null);

  const nlToSql = useMutation({
    mutationFn: (question: string) =>
      api.post("/analytics/nl-query", { question }).then((r) => r.data),
    onSuccess: (data) => setResult(data),
  });

  return (
    <div className="p-6 space-y-8">
      {/* Header */}
      <div className="flex items-center gap-3">
        <BarChart2 className="h-6 w-6 text-indigo-400" />
        <h1 className="text-2xl font-bold text-white">Analytics</h1>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: "Total Revenue", value: "$2.4M", change: "+12%" },
          { label: "Active Users", value: "18,420", change: "+5.3%" },
          { label: "Avg Session", value: "4m 23s", change: "-1.2%" },
          { label: "Conversion", value: "3.8%", change: "+0.6%" },
        ].map((k) => (
          <div key={k.label} className="rounded-xl border border-gray-700 bg-gray-800/60 p-5">
            <p className="text-gray-400 text-sm">{k.label}</p>
            <p className="text-2xl font-bold text-white mt-1">{k.value}</p>
            <p className={`text-xs mt-1 flex items-center gap-1 ${k.change.startsWith("+") ? "text-emerald-400" : "text-red-400"}`}>
              <TrendingUp className="h-3 w-3" />
              {k.change} vs last month
            </p>
          </div>
        ))}
      </div>

      {/* Sample Chart */}
      <div className="rounded-xl border border-gray-700 bg-gray-800/60 p-5">
        <h2 className="text-white font-semibold mb-4">Monthly Revenue</h2>
        <ResponsiveContainer width="100%" height={280}>
          <BarChart data={[
            { month: "Jan", revenue: 180000 },
            { month: "Feb", revenue: 210000 },
            { month: "Mar", revenue: 195000 },
            { month: "Apr", revenue: 240000 },
            { month: "May", revenue: 220000 },
            { month: "Jun", revenue: 260000 },
          ]}>
            <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
            <XAxis dataKey="month" stroke="#9CA3AF" tick={{ fill: "#9CA3AF" }} />
            <YAxis stroke="#9CA3AF" tick={{ fill: "#9CA3AF" }} />
            <Tooltip
              contentStyle={{ backgroundColor: "#1F2937", border: "1px solid #374151", borderRadius: 8 }}
              labelStyle={{ color: "#E5E7EB" }}
            />
            <Bar dataKey="revenue" fill="#6366F1" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* NL-to-SQL */}
      <div className="rounded-xl border border-gray-700 bg-gray-800/60 p-5 space-y-4">
        <div className="flex items-center gap-2">
          <MessageSquare className="h-5 w-5 text-indigo-400" />
          <h2 className="text-white font-semibold">Natural Language Query</h2>
        </div>
        <p className="text-gray-400 text-sm">
          Ask a question about your data in plain English.
        </p>
        <div className="flex gap-3">
          <input
            value={nlQuery}
            onChange={(e) => setNlQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && nlQuery && nlToSql.mutate(nlQuery)}
            placeholder='e.g. "Show total sales by region for last quarter"'
            className="flex-1 bg-gray-900 border border-gray-700 rounded-lg px-4 py-2.5 text-gray-200 placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
          <button
            disabled={!nlQuery || nlToSql.isPending}
            onClick={() => nlToSql.mutate(nlQuery)}
            className="px-5 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-white transition flex items-center gap-2"
          >
            {nlToSql.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
            Run
          </button>
        </div>

        {result && (
          <div className="space-y-2">
            <p className="text-xs text-gray-500 font-mono bg-gray-900 rounded p-3">{result.sql}</p>
            {result.data?.length > 0 && (
              <div className="overflow-x-auto rounded-lg border border-gray-700">
                <table className="w-full text-sm text-gray-300">
                  <thead className="bg-gray-800 text-gray-400 text-xs uppercase">
                    <tr>
                      {Object.keys(result.data[0]).map((k) => (
                        <th key={k} className="px-3 py-2 text-left">{k}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-700">
                    {result.data.slice(0, 20).map((row, i) => (
                      <tr key={i} className="hover:bg-gray-800/50">
                        {Object.values(row).map((v, j) => (
                          <td key={j} className="px-3 py-2">{String(v)}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
