import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import SignaturePad from "../components/SignaturePad";
import PhotoCapture from "../components/PhotoCapture";

type Step = "consent" | "details" | "photos" | "done";

export default function Enroll() {
  const nav = useNavigate();
  const [step, setStep] = useState<Step>("consent");
  const [signature, setSignature] = useState<string | null>(null);
  const [consentId, setConsentId] = useState<string | null>(null);
  const [customerId, setCustomerId] = useState<string | null>(null);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [notes, setNotes] = useState("");
  const [pending, setPending] = useState<Blob[]>([]);
  const [useCamera, setUseCamera] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submitConsent() {
    if (!signature) {
      setError("A signature is required to record consent.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const r = await api.post("/consent", { signature });
      setConsentId(r.data.id);
      setStep("details");
    } catch {
      setError("Failed to record consent.");
    } finally {
      setBusy(false);
    }
  }

  async function submitDetails() {
    setBusy(true);
    setError(null);
    try {
      const r = await api.post("/customers", {
        full_name: fullName,
        consent_id: consentId,
        email: email || null,
        phone: phone || null,
        notes: notes || null,
      });
      setCustomerId(r.data.id);
      setStep("photos");
    } catch {
      setError("Failed to create customer profile.");
    } finally {
      setBusy(false);
    }
  }

  function addFiles(list: FileList | null) {
    if (!list) return;
    setPending((p) => [...p, ...Array.from(list)]);
  }

  function removePending(idx: number) {
    setPending((p) => p.filter((_, i) => i !== idx));
  }

  async function submitPhotos() {
    if (pending.length === 0) {
      setStep("done");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const form = new FormData();
      pending.forEach((b, i) => form.append("files", b, `photo_${i}.jpg`));
      await api.post(`/customers/${customerId}/photos`, form);
      setStep("done");
    } catch {
      setError("One or more photos had no detectable face. Try clearer images.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-xl mx-auto bg-white rounded-lg shadow p-6 space-y-4">
      <h1 className="text-xl font-bold">Enrol Customer</h1>
      <p className="text-xs text-slate-500">
        Enrolment requires explicit, signed consent collected before any profile is created.
      </p>
      {error && <div className="text-sm text-red-600">{error}</div>}

      {step === "consent" && (
        <div className="space-y-3">
          <div className="text-sm bg-slate-50 border rounded p-3">
            The customer consents to enrolment in the Customer Recognition System, including
            storage of their facial data for recognition. Consent can be withdrawn at any time and
            all data deleted on request.
          </div>
          <label className="text-sm font-medium">Customer signature</label>
          <SignaturePad onChange={setSignature} />
          <button
            onClick={submitConsent}
            disabled={busy}
            className="bg-slate-900 text-white rounded px-4 py-2 disabled:opacity-50"
          >
            Record Consent
          </button>
        </div>
      )}

      {step === "details" && (
        <div className="space-y-3">
          <input
            className="w-full border rounded px-3 py-2"
            placeholder="Full name *"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
          />
          <details className="text-sm">
            <summary className="cursor-pointer text-slate-500">Optional contact details</summary>
            <div className="space-y-2 mt-2">
              <input
                className="w-full border rounded px-3 py-2"
                placeholder="Email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
              <input
                className="w-full border rounded px-3 py-2"
                placeholder="Phone"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
              />
              <textarea
                className="w-full border rounded px-3 py-2"
                placeholder="Notes"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </div>
          </details>
          <button
            onClick={submitDetails}
            disabled={busy || !fullName}
            className="bg-slate-900 text-white rounded px-4 py-2 disabled:opacity-50"
          >
            Create Profile
          </button>
        </div>
      )}

      {step === "photos" && (
        <div className="space-y-3">
          <label className="text-sm font-medium">Profile photos (one or more)</label>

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

          <button
            onClick={submitPhotos}
            disabled={busy}
            className="bg-slate-900 text-white rounded px-4 py-2 disabled:opacity-50"
          >
            {pending.length ? `Upload ${pending.length} photo(s) & Generate Embeddings` : "Skip"}
          </button>
        </div>
      )}

      {step === "done" && (
        <div className="space-y-3">
          <div className="text-green-700">Customer enrolled successfully.</div>
          <div className="flex gap-2">
            <button
              onClick={() => nav(`/customers/${customerId}`)}
              className="bg-slate-900 text-white rounded px-4 py-2"
            >
              View Profile
            </button>
            <button onClick={() => nav("/")} className="bg-slate-200 rounded px-4 py-2">
              Back to Dashboard
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
