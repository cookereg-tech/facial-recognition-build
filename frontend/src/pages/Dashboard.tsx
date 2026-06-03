import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, mediaUrl, tokenStore } from "../api";
import { useWebcam } from "../components/useWebcam";
import ResultCard from "../components/ResultCard";
import StatusBadge from "../components/StatusBadge";
import type { Detection } from "../types";

export default function Dashboard() {
  const { videoRef, active, error, captureBlob } = useWebcam();
  const [current, setCurrent] = useState<Detection | null>(null);
  const [recent, setRecent] = useState<Detection[]>([]);
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();
  const wsRef = useRef<WebSocket | null>(null);

  // Load recent detections once.
  useEffect(() => {
    api.get<Detection[]>("/recognition/detections?limit=25").then((r) => setRecent(r.data));
  }, []);

  // Live feed of worker detections over WebSocket.
  useEffect(() => {
    const token = tokenStore.access;
    if (!token) return;
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${location.host}/ws/detections?token=${token}`);
    wsRef.current = ws;
    ws.onmessage = (ev) => {
      const d = JSON.parse(ev.data) as Detection;
      setCurrent(d);
      setRecent((prev) => [d, ...prev].slice(0, 25));
    };
    return () => ws.close();
  }, []);

  async function captureAndIdentify() {
    setBusy(true);
    try {
      const blob = await captureBlob();
      if (!blob) return;
      const form = new FormData();
      form.append("file", blob, "frame.jpg");
      const r = await api.post("/recognition/identify", form);
      const res = r.data;
      // Pull the detection back for a uniform card (also refreshes recent list).
      if (res.detection_id) {
        const det = await api.get<Detection>(`/recognition/detections/${res.detection_id}`);
        setCurrent(det.data);
        setRecent((prev) => [det.data, ...prev].slice(0, 25));
      }
    } finally {
      setBusy(false);
    }
  }

  async function confirm(customerId: string) {
    if (!current) return;
    const r = await api.post<Detection>(`/recognition/detections/${current.id}/confirm`, {
      customer_id: customerId,
    });
    setCurrent(r.data);
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
      {/* Left: live feed */}
      <section className="lg:col-span-1 space-y-3">
        <h2 className="font-semibold text-slate-700">Live Camera</h2>
        <div className="bg-black rounded-lg overflow-hidden aspect-video flex items-center justify-center">
          {error ? (
            <span className="text-slate-400 text-sm p-4 text-center">{error}</span>
          ) : (
            <video ref={videoRef} autoPlay playsInline muted className="w-full h-full object-cover" />
          )}
        </div>
        <button
          onClick={captureAndIdentify}
          disabled={!active || busy}
          className="w-full bg-slate-900 text-white rounded py-2 disabled:opacity-50"
        >
          {busy ? "Identifying…" : "Capture & Identify"}
        </button>
        <p className="text-xs text-slate-400">
          Self-test capture. The camera worker also streams detections here automatically.
        </p>
      </section>

      {/* Center: current result */}
      <section className="lg:col-span-2 space-y-3">
        <h2 className="font-semibold text-slate-700">Current Detection</h2>
        <ResultCard detection={current} onConfirm={confirm} onCreate={() => nav("/enroll")} />
      </section>

      {/* Right: recent detections */}
      <section className="lg:col-span-1 space-y-3">
        <h2 className="font-semibold text-slate-700">Recent Detections</h2>
        <div className="space-y-2 max-h-[70vh] overflow-y-auto">
          {recent.map((d) => (
            <button
              key={d.id}
              onClick={() => setCurrent(d)}
              className="w-full bg-white rounded p-2 flex items-center gap-2 text-left hover:bg-slate-50"
            >
              <div className="w-10 h-10 rounded bg-slate-100 overflow-hidden flex-shrink-0">
                {(mediaUrl(d.matched_customer_photo) || mediaUrl(d.thumbnail_path)) && (
                  <img
                    src={mediaUrl(d.matched_customer_photo) || mediaUrl(d.thumbnail_path)}
                    alt=""
                    className="w-full h-full object-cover"
                  />
                )}
              </div>
              <div className="flex-1 min-w-0">
                <div className="text-sm truncate">
                  {d.matched_customer_name ?? "Unknown"} · {d.confidence_pct}%
                </div>
                <StatusBadge status={d.status} />
              </div>
            </button>
          ))}
          {recent.length === 0 && <p className="text-sm text-slate-400">No detections yet.</p>}
        </div>
      </section>
    </div>
  );
}
