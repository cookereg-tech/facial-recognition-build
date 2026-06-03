import { useEffect, useState } from "react";
import { api } from "../api";
import type { AuditLog, UserOut } from "../types";

export default function Admin() {
  const [tab, setTab] = useState<"users" | "audit">("users");
  return (
    <div className="max-w-5xl mx-auto space-y-4">
      <div className="flex gap-2">
        {(["users", "audit"] as const).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-3 py-2 rounded text-sm ${
              tab === t ? "bg-slate-900 text-white" : "bg-slate-200"
            }`}
          >
            {t === "users" ? "Users" : "Audit Log"}
          </button>
        ))}
      </div>
      {tab === "users" ? <Users /> : <Audit />}
    </div>
  );
}

function Users() {
  const [users, setUsers] = useState<UserOut[]>([]);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("staff");
  const [error, setError] = useState<string | null>(null);

  const load = () => api.get<UserOut[]>("/admin/users").then((r) => setUsers(r.data));
  useEffect(() => {
    load();
  }, []);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api.post("/admin/users", { email, password, role, full_name: "" });
      setEmail("");
      setPassword("");
      load();
    } catch {
      setError("Could not create user (duplicate email or weak password).");
    }
  }

  return (
    <div className="space-y-4">
      <form onSubmit={create} className="bg-white rounded shadow p-4 flex flex-wrap gap-2 items-end">
        <input
          className="border rounded px-2 py-1"
          placeholder="Email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <input
          className="border rounded px-2 py-1"
          type="password"
          placeholder="Password (10+)"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <select className="border rounded px-2 py-1" value={role} onChange={(e) => setRole(e.target.value)}>
          <option value="staff">staff</option>
          <option value="admin">admin</option>
        </select>
        <button className="bg-slate-900 text-white rounded px-3 py-1">Add user</button>
        {error && <span className="text-sm text-red-600">{error}</span>}
      </form>

      <table className="w-full bg-white rounded shadow text-sm">
        <thead className="text-left text-slate-500 border-b">
          <tr>
            <th className="p-2">Email</th>
            <th className="p-2">Role</th>
            <th className="p-2">Active</th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) => (
            <tr key={u.id} className="border-b last:border-0">
              <td className="p-2">{u.email}</td>
              <td className="p-2">{u.role}</td>
              <td className="p-2">{u.is_active ? "yes" : "no"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Audit() {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  useEffect(() => {
    api.get<AuditLog[]>("/admin/audit-logs?limit=200").then((r) => setLogs(r.data));
  }, []);
  return (
    <table className="w-full bg-white rounded shadow text-sm">
      <thead className="text-left text-slate-500 border-b">
        <tr>
          <th className="p-2">Time</th>
          <th className="p-2">Action</th>
          <th className="p-2">Target</th>
          <th className="p-2">IP</th>
        </tr>
      </thead>
      <tbody>
        {logs.map((l) => (
          <tr key={l.id} className="border-b last:border-0">
            <td className="p-2 whitespace-nowrap">{new Date(l.created_at).toLocaleString()}</td>
            <td className="p-2 font-mono">{l.action}</td>
            <td className="p-2 text-slate-500">
              {l.target_type}:{l.target_id?.slice(0, 8)}
            </td>
            <td className="p-2 text-slate-400">{l.ip_address}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
