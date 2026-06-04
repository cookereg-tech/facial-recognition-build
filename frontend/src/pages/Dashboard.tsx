import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, mediaUrl, tokenStore } from "../api";
import { useAuth } from "../auth";
import { useWebcam } from "../components/useWebcam";
import ResultCard from "../components/ResultCard";
import StatusBadge from "../components/StatusBadge";
import type { Detection } from "../types";

interface Box {
  bbox: [number, number, number, number];
  score: number;
}

function Toggle({ on, onClick }: { on: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`relative w-10 h-5 rounded-full transition-colors ${on ? "bg-gold" : "bg-slate-500"}`}
    >
      <span
        className={`absolute top-0.5 left-0.5 w-4 h-4 bg-white rounded-full transition-transform ${
          on ? "translate-x-5" : ""
        }`}
      />
    </button>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  const [cameraOn, setCameraOn] = useState(true);
  const [facing, setFacing] = useState<"user" | "environment">("user");
  const { videoRef, active, error, captureBlob } = useWebcam(cameraOn, facing);
  const [current, setCurrent] = useState<Detection | null>(null);
  const [recent, setRecent] = useState<Detection[]>([]);
  const [boxes, setBoxes] = useState<Box[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [boxMode, setBoxMode] = useState(false);

  const [maxFps, setMaxFps] = useState(4);
  const [fps, setFps] = useState(2);
  const [maxInput, setMaxInput] = useState("4");
  const [savingMax, setSavingMax] = useState(false);

  const nav = useNavigate();
  const wsRef = useRef<WebSocket | null>(null);
  const overlayRef = useRef<HTMLCanvasElement | null>(null);
  const lastFrame = useRef<Blob | null>(null);
  const detecting = useRef(false);

  useEffect(() => {
    api.get<Detection[]>("/recognition/detections?limit=25").then((r) => setRecent(r.data));
    api.get<{ detect_max_fps: number }>("/recognition/settings").then((r) => {
      const m = r.data.detect_max_fps;
      setMaxFps(m);
      setMaxInput(String(m));
      setFps((f) => Math.min(f, m));
    });
  }, []);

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

  useEffect(() => {
    if (!active || !boxMode || !cameraOn) {
      setBoxes([]);
      setSelected(null);
      return;
    }
    const intervalMs = Math.max(60, Math.round(1000 / Math.max(0.1, fps)));
    let stopped = false;
    const id = setInterval(async () => {
      if (stopped || detecting.current) return;
      detecting.current = true;
      try {
        const blob = await captureBlob();
        if (blob) {
          lastFrame.current = blob;
          const form = new FormData();
          form.append("file", blob, "frame.jpg");
          const r = await api.post<{ faces: Box[] }>("/recognition/detect", form);
          setBoxes(r.data.faces);
          setSelected((sel) => (sel != null && sel < r.data.faces.length ? sel : null));
        }
      } catch {
        /* transient; keep polling */
      } finally {
        detecting.current = false;
      }
    }, intervalMs);
    return () => {
      stopped = true;
      clearInterval(id);
    };
  }, [active, boxMode, cameraOn, fps]);

  useEffect(() => {
    const canvas = overlayRef.current;
    const video = videoRef.current;
    if (!canvas || !video) return;
    const w = video.videoWidth || 640;
    const h = video.videoHeight || 480;
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    boxes.forEach((b, i) => {
      const [x1, y1, x2, y2] = b.bbox;
      const isSel = i === selected;
      ctx.lineWidth = isSel ? 4 : 2;
      ctx.strokeStyle = isSel ? "#16a34a" : "#f5a623";
      ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
      ctx.fillStyle = isSel ? "#16a34a" : "#f5a623";
      ctx.font = "16px sans-serif";
      ctx.fillText(isSel ? "selected" : `face ${i + 1}`, x1 + 2, Math.max(14, y1 - 4));
    });
  }, [boxes, selected]);

  function onOverlayClick(e: React.MouseEvent<HTMLCanvasElement>) {
    const canvas = overlayRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * canvas.width;
    const y = ((e.clientY - rect.top) / rect.height) * canvas.height;
    const hit = boxes.findIndex(
      (b) => x >= b.bbox[0] && x <= b.bbox[2] && y >= b.bbox[1] && y <= b.bbox[3],
    );
    setSelected(hit >= 0 ? hit : null);
  }

  async function showResult(detectionId: string) {
    const det = await api.get<Detection>(`/recognition/detections/${detectionId}`);
    setCurrent(det.data);
    setRecent((prev) => [det.data, ...prev].slice(0, 25));
  }

  async function identifySelected() {
    if (selected == null || !boxes[selected]) return;
    const blob = lastFrame.current ?? (await captureBlob());
    if (!blob) return;
    setBusy(true);
    try {
      const b = boxes[selected].bbox;
      const form = new FormData();
      form.append("file", blob, "frame.jpg");
      form.append("bx1", String(b[0]));
      form.append("by1", String(b[1]));
      form.append("bx2", String(b[2]));
      form.append("by2", String(b[3]));
      const r = await api.post("/recognition/identify", form);
      if (r.data.detection_id) await showResult(r.data.detection_id);
    } finally {
      setBusy(false);
    }
  }

  async function captureAndIdentify() {
    setBusy(true);
    try {
      const blob = await captureBlob();
      if (!blob) return;
      const form = new FormData();
      form.append("file", blob, "frame.jpg");
      const r = await api.post("/recognition/identify", form);
      if (r.data.detection_id) await showResult(r.data.detection_id);
    } finally {
      setBusy(false);
    }
  }

  async function saveMax() {
    const v = parseFloat(maxInput);
    if (!v || v <= 0) return;
    setSavingMax(true);
    try {
      const r = await api.put<{ detect_max_fps: number }>("/recognition/settings", {
        detect_max_fps: v,
      });
      const m = r.data.detect_max_fps;
      setMaxFps(m);
      setMaxInput(String(m));
      setFps((f) => Math.min(f, m));
    } catch {
      alert("Could not update max rate (admin only; allowed 0.5-15).");
    } finally {
      setSavingMax(false);
    }
  }

  async function confirm(customerId: string) {
    if (!current) return;
    const r = await api.post<Detection>(`/recognition/detections/${current.id}/confirm`, {
      customer_id: customerId,
    });
    setCurrent(r.data);
  }

  const rateControls = (
    <div className="bg-navy-800 border border-navy-700 rounded p-2 space-y-2">
      <div className="flex items-center justify-between text-xs text-slate-200">
        <span>Detection rate</span>
        <span className="font-mono text-gold">{fps} fps</span>
      </div>
      <input
        type="range"
        min={0.5}
        max={maxFps}
        step={0.5}
        value={fps}
        onChange={(e) => setFps(parseFloat(e.target.value))}
        className="w-full accent-gold"
      />
      <div className="text-[10px] text-slate-400">Max allowed: {maxFps} fps</div>
      {isAdmin && (
        <div className="flex items-center gap-2 pt-1 border-t border-navy-700">
          <span className="text-[11px] text-slate-300">Max (admin)</span>
          <input
            type="number"
            min={0.5}
            max={15}
            step={0.5}
            value={maxInput}
            onChange={(e) => setMaxInput(e.target.value)}
            className="border rounded px-2 py-0.5 w-16 text-xs bg-white text-slate-900"
          />
          <button
            onClick={saveMax}
            disabled={savingMax}
            className="bg-gold text-navy font-semibold rounded px-2 py-0.5 text-xs disabled:opacity-50"
          >
            {savingMax ? "..." : "Set"}
          </button>
        </div>
      )}
    </div>
  );

  return (
    <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
      {/* Left: live feed */}
      <section className="lg:col-span-1 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold text-slate-100">Live Camera</h2>
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-1.5 text-xs text-slate-200 cursor-pointer select-none">
              <span>Camera</span>
              <Toggle on={cameraOn} onClick={() => setCameraOn((v) => !v)} />
            </label>
            <label className="flex items-center gap-1.5 text-xs text-slate-200 cursor-pointer select-none">
              <span>Boxes</span>
              <Toggle on={boxMode} onClick={() => setBoxMode((v) => !v)} />
            </label>
          </div>
        </div>

        <div className="relative bg-black rounded-lg overflow-hidden aspect-video flex items-center justify-center">
          {!cameraOn ? (
            <span className="text-slate-400 text-sm">Camera is off</span>
          ) : error ? (
            <span className="text-slate-400 text-sm p-4 text-center">{error}</span>
          ) : (
            <>
              <video ref={videoRef} autoPlay playsInline muted className="w-full h-full object-contain" />
              {boxMode && (
                <canvas
                  ref={overlayRef}
                  onClick={onOverlayClick}
                  className="absolute inset-0 w-full h-full cursor-pointer"
                />
              )}
              <button
                type="button"
                onClick={() => setFacing((f) => (f === "user" ? "environment" : "user"))}
                className="absolute top-2 right-2 z-10 bg-black/50 hover:bg-black/70 text-white rounded-full p-2"
                aria-label="Flip camera"
                title="Flip camera"
              >
                <svg
                  width="20"
                  height="20"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <polyline points="23 4 23 10 17 10" />
                  <polyline points="1 20 1 14 7 14" />
                  <path d="M3.51 9a9 9 0 0114.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0020.49 15" />
                </svg>
              </button>
            </>
          )}
        </div>

        {!cameraOn ? (
          <p className="text-xs text-slate-300">Turn the camera on to identify a face.</p>
        ) : boxMode ? (
          <>
            <p className="text-xs text-slate-300">
              {boxes.length === 0
                ? "Looking for faces…"
                : `${boxes.length} face(s) detected. Click one to select it.`}
            </p>
            {rateControls}
            <button
              onClick={identifySelected}
              disabled={!active || busy || selected == null}
              className="w-full bg-gold text-navy font-semibold rounded py-2 disabled:opacity-50"
            >
              {busy
                ? "Identifying…"
                : selected == null
                ? "Select a face first"
                : "Identify selected face"}
            </button>
          </>
        ) : (
          <>
            <p className="text-xs text-slate-300">
              Normal mode: identifies the most prominent face in the frame.
            </p>
            <button
              onClick={captureAndIdentify}
              disabled={!active || busy}
              className="w-full bg-gold text-navy font-semibold rounded py-2 disabled:opacity-50"
            >
              {busy ? "Identifying…" : "Capture & Identify"}
            </button>
          </>
        )}
      </section>

      {/* Center: current result */}
      <section className="lg:col-span-2 space-y-3">
        <h2 className="font-semibold text-slate-100">Current Detection</h2>
        <ResultCard detection={current} onConfirm={confirm} onCreate={() => nav("/enroll")} />
      </section>

      {/* Right: recent detections */}
      <section className="lg:col-span-1 space-y-3">
        <h2 className="font-semibold text-slate-100">Recent Detections</h2>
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
          {recent.length === 0 && <p className="text-sm text-slate-300">No detections yet.</p>}
        </div>
      </section>
    </div>
  );
}
