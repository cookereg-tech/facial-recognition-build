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
              tab === t ? "bg-gold text-navy" : "bg-navy-700 text-slate-200"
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
  const [fullName, setFullName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("staff");
  const [error, setError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);

  const load = () => api.get<UserOut[]>("/admin/users").then((r) => setUsers(r.data));
  useEffect(() => {
    load();
  }, []);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api.post("/admin/users", { email: username, password, role, full_name: fullName });
      setFullName("");
      setUsername("");
      setPassword("");
      load();
    } catch {
      setError("Could not create user (duplicate username or weak password).");
    }
  }

  return (
    <div className="space-y-4">
      <form onSubmit={create} className="bg-white rounded shadow p-4 flex flex-wrap gap-2 items-end">
        <input
          className="border rounded px-2 py-1"
          placeholder="Full name"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
        />
        <input
          className="border rounded px-2 py-1"
          placeholder="Username"
          autoCapitalize="none"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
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
        <button className="bg-gold text-navy font-semibold rounded px-3 py-1">Add user</button>
        {error && <span className="text-sm text-red-600">{error}</span>}
      </form>

      <table className="w-full bg-white rounded shadow text-sm">
        <thead className="text-left text-slate-500 border-b">
          <tr>
            <th className="p-2">Name</th>
            <th className="p-2">Username</th>
            <th className="p-2">Role</th>
            <th className="p-2">Active</th>
            <th className="p-2"></th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) =>
            editingId === u.id ? (
              <UserEditRow key={u.id} user={u} onDone={() => { setEditingId(null); load(); }} />
            ) : (
              <tr key={u.id} className="border-b last:border-0">
                <td className="p-2">{u.full_name || "-"}</td>
                <td className="p-2">{u.email}</td>
                <td className="p-2">{u.role}</td>
                <td className="p-2">{u.is_active ? "yes" : "no"}</td>
                <td className="p-2 text-right">
                  <button
                    onClick={() => setEditingId(u.id)}
                    className="text-slate-600 hover:underline"
                  >
                    Edit
                  </button>
                </td>
              </tr>
            )
          )}
        </tbody>
      </table>
    </div>
  );
}

function UserEditRow({ user, onDone }: { user: UserOut; onDone: () => void }) {
  const [fullName, setFullName] = useState(user.full_name || "");
  const [username, setUsername] = useState(user.email);
  const [role, setRole] = useState(user.role);
  const [isActive, setIsActive] = useState(user.is_active);
  const [password, setPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function save() {
    setSaving(true);
    setErr(null);
    try {
      const body: Record<string, unknown> = {
        full_name: fullName,
        email: username,
        role,
        is_active: isActive,
      };
      if (password) body.password = password;
      await api.patch(`/admin/users/${user.id}`, body);
      onDone();
    } catch {
      setErr("Save failed (duplicate username, or password under 10 chars).");
      setSaving(false);
    }
  }

  async function remove() {
    if (!confirm(`Delete the account ${user.email}? This cannot be undone.`)) return;
    setSaving(true);
    setErr(null);
    try {
      await api.delete(`/admin/users/${user.id}`);
      onDone();
    } catch {
      setErr("Delete failed (cannot delete yourself or the last admin).");
      setSaving(false);
    }
  }

  return (
    <tr className="border-b last:border-0 bg-slate-50">
      <td className="p-2">
        <input
          className="border rounded px-2 py-1 w-full"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
        />
      </td>
      <td className="p-2">
        <input
          className="border rounded px-2 py-1 w-full"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
        />
      </td>
      <td className="p-2">
        <select className="border rounded px-2 py-1" value={role} onChange={(e) => setRole(e.target.value)}>
          <option value="staff">staff</option>
          <option value="admin">admin</option>
        </select>
      </td>
      <td className="p-2">
        <input type="checkbox" checked={isActive} onChange={(e) => setIsActive(e.target.checked)} />
      </td>
      <td className="p-2">
        <div className="flex flex-col gap-1 items-end">
          <input
            className="border rounded px-2 py-1 text-xs"
            type="password"
            placeholder="New password (optional)"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <div className="flex gap-2 items-center">
            <button
              onClick={save}
              disabled={saving}
              className="bg-slate-900 text-white rounded px-2 py-0.5 text-xs disabled:opacity-50"
            >
              {saving ? "..." : "Save"}
            </button>
            <button onClick={onDone} className="text-slate-500 text-xs hover:underline">
              Cancel
            </button>
            <button
              onClick={remove}
              disabled={saving}
              className="text-red-600 text-xs hover:underline disabled:opacity-50"
            >
              Delete
            </button>
          </div>
          {err && <span className="text-xs text-red-600">{err}</span>}
        </div>
      </td>
    </tr>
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
