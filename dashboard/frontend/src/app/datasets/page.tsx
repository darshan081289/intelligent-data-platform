"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import {
  Database,
  Upload,
  Trash2,
  Eye,
  RefreshCw,
} from "lucide-react";
import { useState } from "react";
import toast from "react-hot-toast";

interface Dataset {
  id: string;
  name: string;
  source_type: string;
  row_count: number;
  column_count: number;
  size_bytes: number;
  created_at: string;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function DatasetsPage() {
  const [uploading, setUploading] = useState(false);

  const { data, isLoading, refetch } = useQuery<{ datasets: Dataset[] }>({
    queryKey: ["datasets"],
    queryFn: () => api.get("/datasets").then((r) => r.data),
  });

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    form.append("name", file.name.replace(/\.[^/.]+$/, ""));
    setUploading(true);
    try {
      await api.post("/datasets/upload", form);
      toast.success("Dataset uploaded");
      refetch();
    } catch {
      toast.error("Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(id: string) {
    if (!confirm("Delete this dataset?")) return;
    try {
      await api.delete(`/datasets/${id}`);
      toast.success("Deleted");
      refetch();
    } catch {
      toast.error("Delete failed");
    }
  }

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Database className="h-6 w-6 text-indigo-400" />
          <h1 className="text-2xl font-bold text-white">Datasets</h1>
        </div>
        <div className="flex gap-3">
          <button
            onClick={() => refetch()}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-gray-700 text-gray-300 hover:bg-gray-600 transition"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
          <label className="flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white hover:bg-indigo-500 cursor-pointer transition">
            <Upload className="h-4 w-4" />
            {uploading ? "Uploading…" : "Upload CSV / Parquet"}
            <input
              type="file"
              accept=".csv,.parquet,.json,.xlsx"
              className="hidden"
              onChange={handleUpload}
            />
          </label>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto rounded-xl border border-gray-700">
        <table className="w-full text-sm text-left text-gray-300">
          <thead className="bg-gray-800 text-gray-400 uppercase text-xs">
            <tr>
              {["Name", "Source", "Rows", "Columns", "Size", "Created", ""].map(
                (h) => (
                  <th key={h} className="px-4 py-3">
                    {h}
                  </th>
                )
              )}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-700">
            {isLoading && (
              <tr>
                <td colSpan={7} className="text-center py-8 text-gray-500">
                  Loading…
                </td>
              </tr>
            )}
            {!isLoading && !data?.datasets?.length && (
              <tr>
                <td colSpan={7} className="text-center py-8 text-gray-500">
                  No datasets yet. Upload one to get started.
                </td>
              </tr>
            )}
            {data?.datasets?.map((d) => (
              <tr key={d.id} className="hover:bg-gray-800/50 transition">
                <td className="px-4 py-3 font-medium text-white">{d.name}</td>
                <td className="px-4 py-3 capitalize">{d.source_type}</td>
                <td className="px-4 py-3">{d.row_count?.toLocaleString()}</td>
                <td className="px-4 py-3">{d.column_count}</td>
                <td className="px-4 py-3">{formatBytes(d.size_bytes)}</td>
                <td className="px-4 py-3">
                  {new Date(d.created_at).toLocaleDateString()}
                </td>
                <td className="px-4 py-3">
                  <div className="flex gap-2">
                    <button
                      onClick={() => window.open(`/datasets/${d.id}`, "_blank")}
                      className="p-1.5 rounded hover:bg-gray-700 text-gray-400 hover:text-white transition"
                      title="Profile"
                    >
                      <Eye className="h-4 w-4" />
                    </button>
                    <button
                      onClick={() => handleDelete(d.id)}
                      className="p-1.5 rounded hover:bg-red-900/50 text-gray-400 hover:text-red-400 transition"
                      title="Delete"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
