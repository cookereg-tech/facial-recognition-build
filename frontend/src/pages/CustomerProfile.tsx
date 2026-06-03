import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, mediaUrl } from "../api";
import { useAuth } from "../auth";
import type { CustomerDetail } from "../types";

export default function CustomerProfile() {
  const { id } = useParams();
  const nav = useNavigate();
  const { user } = useAuth();
  const [c, setC] = useState<CustomerDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<CustomerDetail>(`/customers/${id}`)
      .then((r) => setC(r.data))
      .catch(() => setError("Not found"));
  }, [id]);

  async function withdraw() {
    if (!confirm("Withdraw consent? The customer will be removed from recognition.")) return;
    await api.post(`/consent/${id}/withdraw`, {});
    const r = await api.get<CustomerDetail>(`/customers/${id}`);
    setC(r.data);
  }

  async function remove() {
    if (!confirm("Permanently delete this customer and all biometric data?")) return;
    await api.delete(`/customers/${id}`);
    nav("/");
  }

  if (error) return <div className="text-red-600">{error}</div>;
  if (!c) return <div className="text-slate-500">Loading…</div>;

  return (
    <div className="max-w-3xl mx-auto bg-white rounded-lg shadow p-6 space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold">{c.full_name}</h1>
        <span
          className={`text-xs px-2 py-1 rounded ${
            c.consent_status === "active"
              ? "bg-green-100 text-green-800"
              : "bg-red-100 text-red-800"
          }`}
        >
          Consent: {c.consent_status}
        </span>
      </div>
      <div className="text-xs text-slate-400">
        Enrolled {new Date(c.created_at).toLocaleDateString()}
      </div>

      <div className="grid grid-cols-3 sm:grid-cols-5 gap-2">
        {c.photos.map((p) => (
          <img
            key={p.id}
            src={mediaUrl(p.storage_path)}
            alt="profile"
            className="aspect-square object-cover rounded bg-slate-100"
          />
        ))}
        {c.photos.length === 0 && <span className="text-sm text-slate-400">No photos.</span>}
      </div>

      <div className="border-t pt-3">
        <h2 className="text-sm font-semibold text-slate-600 mb-1">Restricted details</h2>
        <dl className="text-sm grid grid-cols-3 gap-1">
          <dt className="text-slate-400">Email</dt>
          <dd className="col-span-2">{c.email ?? "—"}</dd>
          <dt className="text-slate-400">Phone</dt>
          <dd className="col-span-2">{c.phone ?? "—"}</dd>
          <dt className="text-slate-400">Notes</dt>
          <dd className="col-span-2 whitespace-pre-wrap">{c.notes ?? "—"}</dd>
        </dl>
      </div>

      <div className="flex gap-2 border-t pt-3">
        {c.consent_status === "active" && (
          <button onClick={withdraw} className="bg-amber-600 text-white rounded px-4 py-2 text-sm">
            Withdraw Consent
          </button>
        )}
        {user?.role === "admin" && (
          <button onClick={remove} className="bg-red-600 text-white rounded px-4 py-2 text-sm">
            Delete (erase all data)
          </button>
        )}
      </div>
    </div>
  );
}
