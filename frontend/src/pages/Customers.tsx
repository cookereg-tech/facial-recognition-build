import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, mediaUrl } from "../api";
import type { CustomerSummary } from "../types";

export default function Customers() {
  const [customers, setCustomers] = useState<CustomerSummary[]>([]);
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);

  function load(search: string) {
    setLoading(true);
    const qs = search ? `?q=${encodeURIComponent(search)}` : "";
    api
      .get<CustomerSummary[]>(`/customers${qs}`)
      .then((r) => setCustomers(r.data))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    load("");
  }, []);

  return (
    <div className="max-w-5xl mx-auto space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-xl font-bold text-slate-100">Enrolled Customers</h1>
        <Link to="/enroll" className="bg-gold text-navy font-semibold rounded px-4 py-2 text-sm">
          + Enrol new
        </Link>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          load(q);
        }}
        className="flex gap-2"
      >
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search by name…"
          className="flex-1 border rounded px-3 py-2 text-sm bg-white text-slate-900"
        />
        <button className="bg-navy-700 text-white rounded px-4 py-2 text-sm">Search</button>
      </form>

      {loading ? (
        <p className="text-slate-300">Loading…</p>
      ) : customers.length === 0 ? (
        <p className="text-slate-300 text-sm">No customers enrolled yet.</p>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {customers.map((c) => (
            <Link
              key={c.id}
              to={`/customers/${c.id}`}
              className="bg-white rounded-lg shadow p-3 flex items-center gap-3 hover:bg-slate-50"
            >
              <div className="w-14 h-14 rounded bg-slate-100 overflow-hidden flex-shrink-0">
                {c.photos[0] && (
                  <img
                    src={mediaUrl(c.photos[0].storage_path)}
                    alt=""
                    className="w-full h-full object-cover"
                  />
                )}
              </div>
              <div className="min-w-0">
                <div className="font-medium text-slate-800 truncate">{c.full_name}</div>
                <div className="text-xs text-slate-400">
                  {c.photos.length} photo{c.photos.length === 1 ? "" : "s"} · enrolled{" "}
                  {new Date(c.created_at).toLocaleDateString()}
                </div>
                <span
                  className={`inline-block mt-1 text-[10px] px-2 py-0.5 rounded ${
                    c.consent_status === "active"
                      ? "bg-green-100 text-green-800"
                      : "bg-red-100 text-red-800"
                  }`}
                >
                  {c.consent_status}
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
