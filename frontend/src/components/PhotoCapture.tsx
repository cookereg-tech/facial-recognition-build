import { useWebcam } from "./useWebcam";

/** Live webcam preview with a capture button. Calls onAdd with each captured JPEG blob. */
export default function PhotoCapture({ onAdd }: { onAdd: (blob: Blob) => void }) {
  const { videoRef, active, error, captureBlob } = useWebcam();

  async function snap() {
    const blob = await captureBlob();
    if (blob) onAdd(blob);
  }

  return (
    <div className="space-y-2">
      <div className="bg-black rounded-lg overflow-hidden aspect-video flex items-center justify-center">
        {error ? (
          <span className="text-slate-400 text-sm p-4 text-center">{error}</span>
        ) : (
          <video ref={videoRef} autoPlay playsInline muted className="w-full h-full object-cover" />
        )}
      </div>
      <button
        type="button"
        onClick={snap}
        disabled={!active}
        className="w-full bg-slate-700 text-white rounded py-2 text-sm disabled:opacity-50"
      >
        Take photo
      </button>
    </div>
  );
}
