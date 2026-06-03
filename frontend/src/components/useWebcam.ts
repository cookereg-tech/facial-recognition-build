import { useEffect, useRef, useState } from "react";

/** Attaches the default webcam to a video element and exposes a frame-capture helper. */
export function useWebcam() {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [active, setActive] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let stream: MediaStream | null = null;
    navigator.mediaDevices
      ?.getUserMedia({ video: { width: 640, height: 480 }, audio: false })
      .then((s) => {
        stream = s;
        if (videoRef.current) {
          videoRef.current.srcObject = s;
          setActive(true);
        }
      })
      .catch((e) => setError(e?.message ?? "Camera unavailable"));
    return () => stream?.getTracks().forEach((t) => t.stop());
  }, []);

  async function captureBlob(): Promise<Blob | null> {
    const video = videoRef.current;
    if (!video) return null;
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
