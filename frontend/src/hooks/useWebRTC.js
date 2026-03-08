import { useState, useRef, useCallback } from "react";

export function useWebRTC() {
  const [localStream, setLocalStream] = useState(null);
  const mediaRecorderRef = useRef(null);
  const chunksRef        = useRef([]);

  const startStream = useCallback(async () => {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 640, height: 480, frameRate: 15 },
      audio: true,
    });
    setLocalStream(stream);
    return stream;
  }, []);

  const startRecording = useCallback(async () => {
    let stream = localStream;
    if (!stream) stream = await startStream();

    // Record audio only
    const audioStream = new MediaStream(stream.getAudioTracks());
    const recorder = new MediaRecorder(audioStream, { mimeType: "audio/webm;codecs=opus" });
    chunksRef.current = [];

    recorder.ondataavailable = (e) => {
      if (e.data.size > 0) chunksRef.current.push(e.data);
    };

    recorder.start(100);  // collect chunks every 100ms
    mediaRecorderRef.current = recorder;
  }, [localStream, startStream]);

  const stopRecording = useCallback(() => {
    return new Promise((resolve) => {
      const recorder = mediaRecorderRef.current;
      if (!recorder) return resolve(new Blob([]));

      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        resolve(blob);
      };
      recorder.stop();
    });
  }, []);

  const stopStream = useCallback(() => {
    localStream?.getTracks().forEach((t) => t.stop());
    setLocalStream(null);
  }, [localStream]);

  return { localStream, startStream, startRecording, stopRecording, stopStream };
}
