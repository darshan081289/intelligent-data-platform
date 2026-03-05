"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import {
  Shield,
  UserCheck,
  UserX,
  RefreshCw,
  Activity,
} from "lucide-react";
import toast from "react-hot-toast";

interface UserRecord {
  id: string;
  email: string;
  full_name: string;
  role: "admin" | "analyst" | "viewer";
  is_active: boolean;
  created_at: string;
}

interface AuditEntry {
  id: string;
  user_email: string;
  action: string;
  resource: string;
  timestamp: string;
  ip_address?: string;
}

const roleBadge: Record<string, string> = {
  admin: "bg-rose-900/50 text-rose-400 border border-rose-700",
  analyst: "bg-indigo-900/50 text-indigo-400 border border-indigo-700",
  viewer: "bg-gray-800 text-gray-400 border border-gray-700",
};

export default function AdminPage() {
  const qc = useQueryClient();

  const { data: usersData, isLoading: usersLoading } = useQuery<{ users: UserRecord[] }>({
    queryKey: ["admin-users"],
    queryFn: () => api.get("/admin/users").then((r) => r.data),
  });

  const { data: auditData } = useQuery<{ logs: AuditEntry[] }>({
    queryKey: ["audit-logs"],
    queryFn: () => api.get("/admin/audit-logs?limit=20").then((r) => r.data),
  });

  const toggleActive = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      api.patch(`/admin/users/${id}`, { is_active: active }),
    onSuccess: () => {
      toast.success("User updated");
      qc.invalidateQueries({ queryKey: ["admin-users"] });
    },
  });

  return (
    <div className="p-6 space-y-8">
      {/* Header */}
      <div className="flex items-center gap-3">
        <Shield className="h-6 w-6 text-indigo-400" />
        <h1 className="text-2xl font-bold text-white">Admin</h1>
      </div>

      {/* User Management */}
      <section>
        <h2 className="text-lg font-semibold text-white mb-3 flex items-center gap-2">
          <UserCheck className="h-5 w-5 text-indigo-400" />
          User Management
        </h2>
        <div className="overflow-x-auto rounded-xl border border-gray-700">
          <table className="w-full text-sm text-left text-gray-300">
            <thead className="bg-gray-800 text-gray-400 uppercase text-xs">
              <tr>
                {["Name", "Email", "Role", "Status", "Joined", ""].map((h) => (
                  <th key={h} className="px-4 py-3">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-700">
              {usersLoading && (
                <tr>
                  <td colSpan={6} className="text-center py-8 text-gray-500">
                    Loading…
                  </td>
                </tr>
              )}
              {usersData?.users?.map((u) => (
                <tr key={u.id} className="hover:bg-gray-800/50 transition">
                  <td className="px-4 py-3 font-medium text-white">{u.full_name}</td>
                  <td className="px-4 py-3">{u.email}</td>
                  <td className="px-4 py-3">
                    <span className={`text-xs px-2 py-1 rounded-full ${roleBadge[u.role]}`}>
                      {u.role}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`text-xs px-2 py-1 rounded-full ${u.is_active ? "bg-emerald-900/50 text-emerald-400" : "bg-gray-800 text-gray-500"}`}>
                      {u.is_active ? "Active" : "Disabled"}
                    </span>
                  </td>
                  <td className="px-4 py-3">{new Date(u.created_at).toLocaleDateString()}</td>
                  <td className="px-4 py-3">
                    <button
                      onClick={() => toggleActive.mutate({ id: u.id, active: !u.is_active })}
                      className={`p-1.5 rounded transition ${
                        u.is_active
                          ? "hover:bg-red-900/50 text-gray-400 hover:text-red-400"
                          : "hover:bg-emerald-900/50 text-gray-400 hover:text-emerald-400"
                      }`}
                      title={u.is_active ? "Disable user" : "Enable user"}
                    >
                      {u.is_active ? (
                        <UserX className="h-4 w-4" />
                      ) : (
                        <UserCheck className="h-4 w-4" />
                      )}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Audit Log */}
      <section>
        <h2 className="text-lg font-semibold text-white mb-3 flex items-center gap-2">
          <Activity className="h-5 w-5 text-indigo-400" />
          Audit Log
          <span className="text-xs text-gray-500">(last 20 entries)</span>
        </h2>
        <div className="overflow-x-auto rounded-xl border border-gray-700">
          <table className="w-full text-sm text-left text-gray-300">
            <thead className="bg-gray-800 text-gray-400 uppercase text-xs">
              <tr>
                {["User", "Action", "Resource", "IP", "Time"].map((h) => (
                  <th key={h} className="px-4 py-3">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-700">
              {!auditData?.logs?.length && (
                <tr>
                  <td colSpan={5} className="text-center py-6 text-gray-500">
                    No audit entries.
                  </td>
                </tr>
              )}
              {auditData?.logs?.map((l) => (
                <tr key={l.id} className="hover:bg-gray-800/50 transition">
                  <td className="px-4 py-3">{l.user_email}</td>
                  <td className="px-4 py-3 font-mono text-xs">{l.action}</td>
                  <td className="px-4 py-3 text-gray-500">{l.resource}</td>
                  <td className="px-4 py-3 text-gray-500">{l.ip_address ?? "—"}</td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    {new Date(l.timestamp).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
