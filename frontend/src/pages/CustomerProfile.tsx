import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, mediaUrl } from "../api";
import { useAuth } from "../auth";
import SignaturePad from "../components/SignaturePad";
import PhotoCapture from "../components/PhotoCapture";
import type { CustomerDetail } from "../types";

export default function CustomerProfile() {
  const { id } = useParams();
  const nav = useNavigate();
  const { user } = useAuth();
  const [c, setC] = useState<CustomerDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState({ full_name: "", email: "", phone: "", notes: "" });
  const [saving, setSaving] = useState(false);

  const [addingPhotos, setAddingPhotos] = useState(false);
  const [useCamera, setUseCamera] = useState(false);
  const [pending, setPending] = useState<Blob[]>([]);
  const [busyPhoto, setBusyPhoto] = useState(false);

  const [regranting, setRegranting] = useState(false);
  const [signature, setSignature] = useState<string | null>(null);
  const [busyConsent, setBusyConsent] = useState(false);

  function refresh() {
    return api
      .get<CustomerDetail>(`/customers/${id}`)
      .then((r) => setC(r.data))
      .catch(() => setError("Not found"));
  }

  useEffect(() => {
    refresh();
  }, [id]);

  function startEdit() {
    if (!c) return;
    setForm({
      full_name: c.full_name ?? "",
      email: c.email ?? "",
      phone: c.phone ?? "",
      notes: c.notes ?? "",
    });
    setEditing(true);
  }

  async function save() {
    setSaving(true);
    try {
      await api.patch(`/customers/${id}`, {
        full_name: form.full_name,
        email: form.email || null,
        phone: form.phone || null,
        notes: form.notes || null,
      });
      await refresh();
      setEditing(false);
    } finally {
      setSaving(false);
    }
  }

  function addFiles(list: FileList | null) {
    if (!list) return;
    setPending((p) => [...p, ...Array.from(list)]);
  }

  function removePending(idx: number) {
    setPending((p) => p.filter((_, i) => i !== idx));
  }

  async function uploadPending() {
    if (pending.length === 0) return;
    setBusyPhoto(true);
    try {
      const fd = new FormData();
      pending.forEach((b, i) => fd.append("files", b, `photo_${i}.jpg`));
      await api.post(`/customers/${id}/photos`, fd);
      setPending([]);
      setAddingPhotos(false);
      setUseCamera(false);
      await refresh();
    } catch {
      alert("Could not add photo(s). Make sure each image clearly shows one face.");
    } finally {
      setBusyPhoto(false);
    }
  }

  async function removePhoto(photoId: string) {
    if (!confirm("Remove this photo? Its face data will be deleted.")) return;
    try {
      await api.delete(`/customers/${id}/photos/${photoId}`);
      await refresh();
    } catch {
      alert("Could not remove photo.");
    }
  }

  async function withdraw() {
    if (!confirm("Withdraw consent? The customer will be removed from recognition.")) return;
    await api.post(`/consent/${id}/withdraw`, {});
    await refresh();
  }

  async function regrant() {
    if (!signature) {
      alert("Please capture a signature first.");
      return;
    }
    setBusyConsent(true);
    try {
      await api.post(`/consent/${id}/regrant`, { signature, consent_text_version: "v1" });
      setRegranting(false);
      setSignature(null);
      await refresh();
    } catch {
      alert("Could not re-grant consent.");
    } finally {
      setBusyConsent(false);
    }
  }

  async function remove() {
    if (!confirm("Permanently delete this customer and all biometric data?")) return;
    await api.delete(`/customers/${id}`);
    nav("/customers");
  }

  if (error) return <div className="text-red-400">{error}</div>;
  if (!c) return <div className="text-slate-300">Loading...</div>;

  return (
    <div className="max-w-3xl mx-auto bg-white rounded-lg shadow p-6 space-y-4">
      <div className="flex items-center justify-between">
        {editing ? (
          <input
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
            className="text-xl font-bold border rounded px-2 py-1 flex-1 mr-3"
          />
        ) : (
          <h1 className="text-xl font-bold">{c.full_name}</h1>
        )}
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

      {c.consent_status !== "active" && (
        <div className="bg-amber-50 border border-amber-200 rounded p-3 space-y-2">
          <p className="text-sm text-amber-800">
            Consent has been withdrawn - this person is excluded from recognition.
          </p>
          {regranting ? (
            <div className="space-y-2">
              <p className="text-xs text-slate-600">
                Capture a fresh signed opt-in to re-grant consent:
              </p>
              <SignaturePad onChange={setSignature} />
              <div className="flex gap-2">
                <button
                  onClick={regrant}
                  disabled={busyConsent || !signature}
                  className="bg-green-700 text-white rounded px-4 py-2 text-sm disabled:opacity-50"
                >
                  {busyConsent ? "Submitting..." : "Confirm re-grant"}
                </button>
                <button
                  onClick={() => { setRegranting(false); setSignature(null); }}
                  className="bg-slate-100 rounded px-4 py-2 text-sm"
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <button
              onClick={() => setRegranting(true)}
              className="bg-green-700 text-white rounded px-4 py-2 text-sm"
            >
              Re-grant consent
            </button>
          )}
        </div>
      )}

      <div className="grid grid-cols-3 sm:grid-cols-5 gap-2">
        {c.photos.map((p) => (
          <div key={p.id} className="relative">
            <img
              src={mediaUrl(p.storage_path)}
              alt="profile"
              className="aspect-square object-cover rounded bg-slate-100 w-full"
            />
            <button
              type="button"
              onClick={() => removePhoto(p.id)}
              className="absolute top-0 right-0 bg-red-600 text-white text-xs rounded-bl px-1.5 py-0.5"
              title="Remove photo"
            >
              x
            </button>
          </div>
        ))}
        {c.photos.length === 0 && <span className="text-sm text-slate-400">No photos.</span>}
      </div>

      <div className="space-y-2">
        {!addingPhotos ? (
          <button
            onClick={() => setAddingPhotos(true)}
            className="text-sm bg-slate-100 hover:bg-slate-200 rounded px-3 py-1.5"
          >
            + Add photos
          </button>
        ) : (
          <div className="border rounded p-3 space-y-2">
            <div className="flex gap-2 text-sm">
              <button
                type="button"
                onClick={() => setUseCamera(false)}
                className={`rounded px-3 py-1 ${!useCamera ? "bg-slate-900 text-white" : "bg-slate-200"}`}
              >
                Upload files
              </button>
              <button
                type="button"
                onClick={() => setUseCamera(true)}
                className={`rounded px-3 py-1 ${useCamera ? "bg-slate-900 text-white" : "bg-slate-200"}`}
              >
                Use camera
              </button>
            </div>

            {useCamera ? (
              <PhotoCapture onAdd={(b) => setPending((p) => [...p, b])} />
            ) : (
              <input type="file" accept="image/*" multiple onChange={(e) => addFiles(e.target.files)} />
            )}

            {pending.length > 0 && (
              <div className="grid grid-cols-4 gap-2">
                {pending.map((b, i) => (
                  <div key={i} className="relative">
                    <img
                      src={URL.createObjectURL(b)}
                      alt=""
                      className="aspect-square object-cover rounded bg-slate-100 w-full"
                    />
                    <button
                      type="button"
                      onClick={() => removePending(i)}
                      className="absolute top-0 right-0 bg-red-600 text-white text-xs rounded-bl px-1"
                    >
                      x
                    </button>
                  </div>
                ))}
              </div>
            )}

            <div className="flex gap-2">
              <button
                onClick={uploadPending}
                disabled={busyPhoto || pending.length === 0}
                className="bg-slate-900 text-white rounded px-4 py-2 text-sm disabled:opacity-50"
              >
                {busyPhoto ? "Uploading..." : `Upload ${pending.length || ""} photo(s)`}
              </button>
              <button
                onClick={() => { setAddingPhotos(false); setUseCamera(false); setPending([]); }}
                className="bg-slate-100 rounded px-4 py-2 text-sm"
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="border-t pt-3">
        <h2 className="text-sm font-semibold text-slate-600 mb-2">Restricted details</h2>
        {editing ? (
          <div className="space-y-2 text-sm">
            <div className="grid grid-cols-3 items-center gap-2">
              <label className="text-slate-400">Email</label>
              <input
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="col-span-2 border rounded px-2 py-1"
              />
            </div>
            <div className="grid grid-cols-3 items-center gap-2">
              <label className="text-slate-400">Phone</label>
              <input
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                className="col-span-2 border rounded px-2 py-1"
              />
            </div>
            <div className="grid grid-cols-3 gap-2">
              <label className="text-slate-400 pt-1">Notes</label>
              <textarea
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
                rows={3}
                className="col-span-2 border rounded px-2 py-1"
              />
            </div>
          </div>
        ) : (
          <dl className="text-sm grid grid-cols-3 gap-1">
            <dt className="text-slate-400">Email</dt>
            <dd className="col-span-2">{c.email ?? "-"}</dd>
            <dt className="text-slate-400">Phone</dt>
            <dd className="col-span-2">{c.phone ?? "-"}</dd>
            <dt className="text-slate-400">Notes</dt>
            <dd className="col-span-2 whitespace-pre-wrap">{c.notes ?? "-"}</dd>
          </dl>
        )}
      </div>

      <div className="flex gap-2 border-t pt-3">
        {editing ? (
          <>
            <button
              onClick={save}
              disabled={saving}
              className="bg-slate-900 text-white rounded px-4 py-2 text-sm disabled:opacity-50"
            >
              {saving ? "Saving..." : "Save changes"}
            </button>
            <button
              onClick={() => setEditing(false)}
              className="bg-slate-100 rounded px-4 py-2 text-sm"
            >
              Cancel
            </button>
          </>
        ) : (
          <button onClick={startEdit} className="bg-slate-700 text-white rounded px-4 py-2 text-sm">
            Edit profile
          </button>
        )}
        {!editing && c.consent_status === "active" && (
          <button onClick={withdraw} className="bg-amber-600 text-white rounded px-4 py-2 text-sm">
            Withdraw Consent
          </button>
        )}
        {!editing && user?.role === "admin" && (
          <button onClick={remove} className="bg-red-600 text-white rounded px-4 py-2 text-sm">
            Delete (erase all data)
          </button>
        )}
      </div>
    </div>
  );
}
