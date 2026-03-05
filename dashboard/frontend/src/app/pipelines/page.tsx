"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { GitBranch, Play, Clock, CheckCircle2, XCircle, RefreshCw } from "lucide-react";
import toast from "react-hot-toast";

interface Pipeline {
  id: string;
  name: string;
  description?: string;
  status: "idle" | "running" | "success" | "failed";
  last_run?: string;
  next_run?: string;
  schedule?: string;
}

const statusIcon = {
  idle: <Clock className="h-4 w-4 text-gray-400" />,
  running: <RefreshCw className="h-4 w-4 text-blue-400 animate-spin" />,
  success: <CheckCircle2 className="h-4 w-4 text-emerald-400" />,
  failed: <XCircle className="h-4 w-4 text-red-400" />,
};

const statusBadge: Record<string, string> = {
  idle: "bg-gray-800 text-gray-400",
  running: "bg-blue-900/50 text-blue-300",
  success: "bg-emerald-900/50 text-emerald-400",
  failed: "bg-red-900/50 text-red-400",
};

export default function PipelinesPage() {
  const qc = useQueryClient();

  const { data, isLoading, refetch } = useQuery<{ pipelines: Pipeline[] }>({
    queryKey: ["pipelines"],
    queryFn: () => api.get("/pipelines").then((r) => r.data),
  });

  const run = useMutation({
    mutationFn: (id: string) => api.post(`/pipelines/${id}/run`),
    onSuccess: () => {
      toast.success("Pipeline triggered");
      qc.invalidateQueries({ queryKey: ["pipelines"] });
    },
    onError: () => toast.error("Failed to trigger pipeline"),
  });

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <GitBranch className="h-6 w-6 text-indigo-400" />
          <h1 className="text-2xl font-bold text-white">Pipelines</h1>
        </div>
        <button
          onClick={() => refetch()}
          className="flex items-center gap-2 px-4 py-2 rounded-lg bg-gray-700 text-gray-300 hover:bg-gray-600 transition"
        >
          <RefreshCw className="h-4 w-4" />
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {isLoading &&
          Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-36 rounded-xl bg-gray-800 animate-pulse" />
          ))}

        {!isLoading && !data?.pipelines?.length && (
          <p className="col-span-full text-center text-gray-500 py-12">
            No pipelines configured.
          </p>
        )}

        {data?.pipelines?.map((p) => (
          <div
            key={p.id}
            className="rounded-xl border border-gray-700 bg-gray-800/60 p-5 space-y-3 hover:border-indigo-500/50 transition"
          >
            <div className="flex items-start justify-between">
              <div>
                <p className="font-semibold text-white">{p.name}</p>
                {p.description && (
                  <p className="text-xs text-gray-500 mt-0.5">{p.description}</p>
                )}
              </div>
              <span className={`flex items-center gap-1 text-xs px-2 py-1 rounded-full ${statusBadge[p.status]}`}>
                {statusIcon[p.status]}
                {p.status}
              </span>
            </div>

            <div className="text-xs text-gray-500 space-y-1">
              {p.last_run && (
                <p>Last run: {new Date(p.last_run).toLocaleString()}</p>
              )}
              {p.schedule && <p>Schedule: <code className="text-indigo-400">{p.schedule}</code></p>}
            </div>

            <button
              onClick={() => run.mutate(p.id)}
              disabled={p.status === "running"}
              className="w-full flex items-center justify-center gap-2 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-white text-sm transition"
            >
              <Play className="h-3.5 w-3.5" />
              Run now
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
