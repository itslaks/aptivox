"use client";

import React, { useEffect, useRef, useState, useCallback } from "react";
import { api } from "@/lib/api";
import { ShieldCheck, VideoCamera, Warning } from "@phosphor-icons/react";

interface ProctorMonitorProps {
  sessionId: string;
}

export function ProctorMonitor({ sessionId }: ProctorMonitorProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [warning, setWarning] = useState<string | null>(null);
  const [cameraActive, setCameraActive] = useState(false);

  const sendProctorEvent = useCallback(
    async (eventType: string, details: Record<string, any> = {}) => {
      try {
        await api.proctor.event(sessionId, {
          event_type: eventType,
          details,
          timestamp_offset_seconds: 0,
        });
      } catch (e) {
        console.error("Proctor event reporting error", e);
      }
    },
    [sessionId]
  );

  useEffect(() => {
    let stream: MediaStream | null = null;

    async function initCamera() {
      try {
        if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
          stream = await navigator.mediaDevices.getUserMedia({
            video: { width: 320, height: 240 },
            audio: false,
          });
          if (videoRef.current) {
            videoRef.current.srcObject = stream;
            setCameraActive(true);
          }
        }
      } catch {
        setCameraActive(false);
      }
    }

    initCamera();

    const handleVisibilityChange = () => {
      if (document.hidden) {
        setWarning("Tab switch detected! Return to assessment immediately.");
        sendProctorEvent("tab_switch", { timestamp: new Date().toISOString() });
      }
    };

    const handleWindowBlur = () => {
      setWarning("Window focus lost.");
      sendProctorEvent("window_blur", { timestamp: new Date().toISOString() });
    };

    const handleFullscreenChange = () => {
      if (!document.fullscreenElement) {
        setWarning("Fullscreen exited. Please re-enter fullscreen mode.");
        sendProctorEvent("fullscreen_exit", {
          timestamp: new Date().toISOString(),
        });
      }
    };

    const handlePaste = (e: ClipboardEvent) => {
      const pasteText = e.clipboardData?.getData("text") || "";
      if (pasteText.length > 50) {
        sendProctorEvent("paste_detected", { length: pasteText.length });
      }
    };

    document.addEventListener("visibilitychange", handleVisibilityChange);
    window.addEventListener("blur", handleWindowBlur);
    document.addEventListener("fullscreenchange", handleFullscreenChange);
    window.addEventListener("paste", handlePaste);

    return () => {
      if (stream) {
        stream.getTracks().forEach((track) => track.stop());
      }
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      window.removeEventListener("blur", handleWindowBlur);
      document.removeEventListener("fullscreenchange", handleFullscreenChange);
      window.removeEventListener("paste", handlePaste);
    };
  }, [sessionId, sendProctorEvent]);

  return (
    <div className="relative">
      <div className="w-28 h-20 rounded-lg overflow-hidden border border-[#1E222D] bg-black shadow-lg relative flex items-center justify-center">
        <video
          ref={videoRef}
          autoPlay
          muted
          playsInline
          className={`w-full h-full object-cover mirror ${
            cameraActive ? "block" : "hidden"
          }`}
        />
        {!cameraActive && (
          <div className="flex flex-col items-center gap-1 text-[10px] text-slate-500">
            <VideoCamera size={16} />
            <span>Proctor Feed</span>
          </div>
        )}
        <div className="absolute top-1 left-1.5 flex items-center gap-1 bg-black/60 px-1 py-0.5 rounded text-[9px] text-[#28B872] font-mono">
          <span className="w-1.5 h-1.5 rounded-full bg-[#28B872] animate-pulse" />
          <span>LIVE</span>
        </div>
      </div>

      {warning && (
        <div className="absolute top-full mt-2 right-0 w-64 p-2 bg-[#E5484D]/90 text-white text-[11px] rounded-lg shadow-xl border border-[#E5484D] flex items-start gap-1.5 z-50 animate-in fade-in">
          <Warning size={14} className="shrink-0 mt-0.5" weight="bold" />
          <div className="flex-1 leading-tight">{warning}</div>
          <button
            onClick={() => setWarning(null)}
            className="text-white/80 hover:text-white"
          >
            ×
          </button>
        </div>
      )}
    </div>
  );
}
