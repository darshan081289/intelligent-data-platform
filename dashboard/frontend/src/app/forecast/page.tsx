"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { TrendingUp, Loader2 } from "lucide-react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  ReferenceLine,
} from "recharts";

interface ForecastPoint {
  ds: string;
  yhat: number;
  yhat_lower: number;
  yhat_upper: number;
}

export default function ForecastPage() {
  const [modelId, setModelId] = useState("");
  const [horizon, setHorizon] = useState(30);
  const [freq, setFreq] = useState("D");
  const [forecast, setForecast] = useState<ForecastPoint[] | null>(null);

  const run = useMutation({
    mutationFn: () =>
      api
        .post("/forecast", { model_id: modelId, horizon, freq })
        .then((r: { data: { forecast: ForecastPoint[] } }) => r.data),
    onSuccess: (data) => setForecast(data.forecast),
  });

  const todayStr = new Date().toISOString().split("T")[0];

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center gap-3">
        <TrendingUp className="h-6 w-6 text-indigo-400" />
        <h1 className="text-2xl font-bold text-white">Time Series Forecast</h1>
      </div>

      {/* Controls */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 rounded-xl border border-gray-700 bg-gray-800/60 p-5">
        <div className="space-y-1">
          <label className="text-xs text-gray-400 uppercase">Model ID</label>
          <input
            value={modelId}
            onChange={(e) => setModelId(e.target.value)}
            placeholder="e.g. prophet-sales-v1"
            className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs text-gray-400 uppercase">Horizon (periods)</label>
          <input
            type="number"
            value={horizon}
            min={1}
            max={365}
            onChange={(e) => setHorizon(Number(e.target.value))}
            className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs text-gray-400 uppercase">Frequency</label>
          <select
            value={freq}
            onChange={(e) => setFreq(e.target.value)}
            className="w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="H">Hourly</option>
            <option value="D">Daily</option>
            <option value="W">Weekly</option>
            <option value="M">Monthly</option>
          </select>
        </div>
        <div className="md:col-span-3 flex justify-end">
          <button
            onClick={() => run.mutate()}
            disabled={!modelId || run.isPending}
            className="flex items-center gap-2 px-6 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-white transition"
          >
            {run.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Generate Forecast
          </button>
        </div>
      </div>

      {/* Chart */}
      {forecast && (
        <div className="rounded-xl border border-gray-700 bg-gray-800/60 p-5">
          <h2 className="text-white font-semibold mb-4">
            {horizon}-period forecast (freq: {freq})
          </h2>
          <ResponsiveContainer width="100%" height={320}>
            <LineChart data={forecast}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis
                dataKey="ds"
                stroke="#9CA3AF"
                tick={{ fill: "#9CA3AF", fontSize: 11 }}
                tickFormatter={(v) => new Date(v).toLocaleDateString()}
              />
              <YAxis stroke="#9CA3AF" tick={{ fill: "#9CA3AF" }} />
              <Tooltip
                contentStyle={{ backgroundColor: "#1F2937", border: "1px solid #374151" }}
                labelFormatter={(v) => new Date(v).toLocaleString()}
              />
              <ReferenceLine x={todayStr} stroke="#6366F1" label={{ value: "Today", fill: "#818CF8", fontSize: 11 }} />
              <Line dataKey="yhat_upper" stroke="#374151" dot={false} strokeDasharray="4 2" />
              <Line dataKey="yhat_lower" stroke="#374151" dot={false} strokeDasharray="4 2" />
              <Line dataKey="yhat" stroke="#6366F1" dot={false} strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
