import { Link } from "react-router-dom";
import type { Detection } from "../types";
import { mediaUrl } from "../api";
import StatusBadge from "./StatusBadge";

interface Props {
  detection: Detection | null;
  onConfirm?: (customerId: string) => void;
  onCreate?: () => void;
}

export default function ResultCard({ detection, onConfirm, onCreate }: Props) {
  if (!detection) {
    return (
      <div className="bg-white rounded-lg shadow p-6 text-center text-slate-400">
        No detection yet. Capture a frame or wait for the camera worker.
      </div>
    );
  }

  const d = detection;
  const photo = mediaUrl(d.matched_customer_photo) ?? mediaUrl(d.thumbnail_path);
  const isUnknown = d.status === "unknown";
  // Below-90% tiers steer toward creating a new profile (false-positive bias).
  const encourageCreate = d.status !== "likely";

  return (
    <div className="bg-white rounded-lg shadow p-6 space-y-4">
      <div className="flex items-center justify-between">
        <StatusBadge status={d.status} />
        <span className="text-xs text-slate-400">{new Date(d.created_at).toLocaleString()}</span>
      </div>

      <div className="flex gap-4 items-center">
        <div className="w-28 h-28 rounded bg-slate-100 overflow-hidden flex items-center justify-center">
          {photo ? (
            <img src={photo} alt="face" className="w-full h-full object-cover" />
          ) : (
            <span className="text-slate-300 text-sm">no image</span>
          )}
        </div>
        <div>
          <div className="text-lg font-semibold">
            {isUnknown ? "Unknown Customer" : d.matched_customer_name ?? "—"}
          </div>
          <div className="text-3xl font-bold tabular-nums">{d.confidence_pct}%</div>
          <div className="text-xs text-slate-400">confidence</div>
        </div>
      </div>

      {d.warning && (
        <div
          className={`text-sm rounded p-2 ${
            d.status === "low_confidence"
              ? "bg-red-50 text-red-700 border border-red-200"
              : "bg-amber-50 text-amber-700 border border-amber-200"
          }`}
        >
          {d.warning}
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        {!isUnknown && d.matched_customer_id && (
          <>
            <button
              onClick={() => onConfirm?.(d.matched_customer_id!)}
              disabled={d.confirmed}
              className="px-3 py-2 rounded bg-green-600 text-white text-sm disabled:opacity-50"
            >
              {d.confirmed ? "Confirmed" : "Confirm Match"}
            </button>
            <Link
              to={`/customers/${d.matched_customer_id}`}
              className="px-3 py-2 rounded bg-slate-200 text-slate-800 text-sm"
            >
              View Profile
            </Link>
          </>
        )}
        <button
          onClick={onCreate}
          className={`px-3 py-2 rounded text-sm ${
            encourageCreate ? "bg-slate-900 text-white" : "bg-slate-200 text-slate-800"
          }`}
        >
          Create Customer {encourageCreate && "(recommended)"}
        </button>
      </div>
    </div>
  );
}
