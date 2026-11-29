import React, { useEffect, useRef, useState } from "react";

// Live barcode scanning uses the browser's BarcodeDetector (Chrome/Edge/Android). Other browsers get manual entry.
export const scanSupported = () => typeof window !== "undefined" && "BarcodeDetector" in window && !!navigator.mediaDevices?.getUserMedia;

export default function Scanner({ onCode }) {
  const video = useRef(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    let stream, timer, stopped = false;
    (async () => {
      try {
        const det = new window.BarcodeDetector({ formats: ["ean_13", "ean_8", "upc_a", "upc_e"] });
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
        video.current.srcObject = stream;
        await video.current.play();
        const tick = async () => {
          if (stopped) return;
          try {
            const found = await det.detect(video.current);
            if (found[0]) { onCode(found[0].rawValue); return; }
          } catch { /* frame not ready */ }
          timer = setTimeout(tick, 250);
        };
        tick();
      } catch (e) {
        setErr("Camera not available: " + (e.message || e.name) + ". Type the barcode below instead.");
      }
    })();
    return () => { stopped = true; clearTimeout(timer); stream?.getTracks().forEach((t) => t.stop()); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div>
      <video ref={video} className="vid" muted playsInline />
      {err ? <div className="err" style={{ marginTop: 8 }}>{err}</div> : <div className="small mute" style={{ marginTop: 8 }}>Point the camera at the barcode…</div>}
    </div>
  );
}
