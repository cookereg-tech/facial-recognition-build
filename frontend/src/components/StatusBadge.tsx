import type { MatchStatus } from "../types";

const LABELS: Record<MatchStatus, string> = {
  likely: "Likely Match",
  possible: "Possible Match",
  low_confidence: "Low Confidence Match",
  unknown: "Unknown Customer",
};

const STYLES: Record<MatchStatus, string> = {
  likely: "bg-green-100 text-green-800 border-green-300",
  possible: "bg-amber-100 text-amber-800 border-amber-300",
  low_confidence: "bg-red-100 text-red-800 border-red-300",
  unknown: "bg-slate-100 text-slate-700 border-slate-300",
};

export default function StatusBadge({ status }: { status: MatchStatus }) {
  return (
    <span className={`inline-block px-2 py-0.5 rounded border text-xs font-semibold ${STYLES[status]}`}>
      {LABELS[status]}
    </span>
  );
}
