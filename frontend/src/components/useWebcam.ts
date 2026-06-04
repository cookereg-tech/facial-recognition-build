import { useEffect, useRef, useState } from "react";

/** Attaches a webcam to a video element and exposes a frame-capture helper.
 *  `enabled` starts/stops the camera; `facingMode` picks front ("user") or back. */
export function useWebcam(
  enabled: boolean = true,
  facingMode: "user" | "environment" = "user",
) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [active, setActive] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!enabled) {
      setActive(false);
      return;
    }
    let stream: MediaStream | null = null;
    let cancelled = false;
    setError(null);
    navigator.mediaDevices
      ?.getUserMedia({
        video: { facingMode: { ideal: facingMode }, width: 640, height: 480 },
        audio: false,
      })
      .then((s) => {
        if (cancelled) {
          s.getTracks().forEach((t) => t.stop());
          return;
        }
        stream = s;
        if (videoRef.current) {
          videoRef.current.srcObject = s;
          setActive(true);
        }
      })
      .catch((e) => setError(e?.message ?? "Camera unavailable"));
    return () => {
      cancelled = true;
      stream?.getTracks().forEach((t) => t.stop());
      if (videoRef.current) videoRef.current.srcObject = null;
      setActive(false);
    };
  }, [enabled, facingMode]);

  async function captureBlob(): Promise<Blob | null> {
    const video = videoRef.current;
    if (!video || !video.videoWidth) return null;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    return new Promise((resolve) => canvas.toBlob((b) => resolve(b), "image/jpeg", 0.9));
  }

  return { videoRef, active, error, captureBlob };
}
