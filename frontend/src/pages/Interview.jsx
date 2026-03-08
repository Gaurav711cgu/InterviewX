import { useState, useEffect, useRef, useCallback } from "react";
import { useParams } from "react-router-dom";
import AvatarStream from "../components/AvatarStream";
import CandidateVideo from "../components/CandidateVideo";
import LiveMetrics from "../components/LiveMetrics";
import { useInterview } from "../hooks/useInterview";
import { useWebRTC } from "../hooks/useWebRTC";

export default function Interview() {
  const { sessionId } = useParams();
  const { state, currentQuestion, metrics, dispatch } = useInterview(sessionId);
  const { localStream, startRecording, stopRecording } = useWebRTC();

  const [isRecording, setIsRecording] = useState(false);
  const [avatarUrl, setAvatarUrl]     = useState(null);
  const wsRef = useRef(null);

  // ── WebSocket connection ──────────────────────────────────
  useEffect(() => {
    wsRef.current = new WebSocket(`ws://localhost:8000/api/interviews/ws/${sessionId}`);

    wsRef.current.onmessage = (event) => {
      const msg = JSON.parse(event.data);

      if (msg.type === "frame_analysis") {
        dispatch({ type: "UPDATE_METRICS", payload: msg.data });
      }
      if (msg.type === "answer_processed") {
        dispatch({ type: "ANSWER_PROCESSED", payload: msg.data });
        setAvatarUrl(null); // reset while next Q loads
      }
      if (msg.type === "interview_complete") {
        dispatch({ type: "COMPLETE", payload: msg.data });
        window.location.href = `/report/${sessionId}`;
      }
      if (msg.type === "error") {
        console.error("WS error:", msg.data);
      }
    };

    // Start interview
    fetch(`http://localhost:8000/api/interviews/${sessionId}/start`, { method: "POST" })
      .then(r => r.json())
      .then(data => dispatch({ type: "SET_QUESTION", payload: data.first_question }));

    // Subscribe to avatar stream events via Redis SSE proxy
    const evtSource = new EventSource(
      `http://localhost:8000/api/interviews/${sessionId}/avatar-stream`
    );
    evtSource.onmessage = (e) => setAvatarUrl(e.data);

    return () => {
      wsRef.current?.close();
      evtSource.close();
    };
  }, [sessionId]);

  // ── Video frame loop (every 500ms) ───────────────────────
  useEffect(() => {
    if (!localStream) return;
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    const video = document.createElement("video");
    video.srcObject = localStream;
    video.play();

    const interval = setInterval(() => {
      if (wsRef.current?.readyState !== WebSocket.OPEN) return;
      canvas.width = 320; canvas.height = 240;
      ctx.drawImage(video, 0, 0, 320, 240);
      canvas.toBlob((blob) => {
        blob.arrayBuffer().then((buf) => {
          const b64 = btoa(String.fromCharCode(...new Uint8Array(buf)));
          wsRef.current.send(JSON.stringify({ type: "video_frame", data: b64 }));
        });
      }, "image/jpeg", 0.6);
    }, 500);

    return () => clearInterval(interval);
  }, [localStream]);

  // ── Answer recording ──────────────────────────────────────
  const handleStartAnswer = useCallback(async () => {
    await startRecording();
    setIsRecording(true);
  }, [startRecording]);

  const handleStopAnswer = useCallback(async () => {
    const audioBlob = await stopRecording();
    setIsRecording(false);
    dispatch({ type: "PROCESSING" });

    const buf = await audioBlob.arrayBuffer();
    const b64 = btoa(String.fromCharCode(...new Uint8Array(buf)));
    wsRef.current.send(JSON.stringify({ type: "answer_audio", data: b64 }));
  }, [stopRecording]);

  return (
    <div className="interview-room">
      {/* Top bar */}
      <div className="interview-header">
        <span className="logo">InterviewX</span>
        <span className="role-badge">{state.role}</span>
        <span className="question-counter">
          Q {state.questionNumber} / {state.maxQuestions}
        </span>
        <div className={`rec-dot ${isRecording ? "recording" : ""}`} />
      </div>

      {/* Main 3-column layout */}
      <div className="interview-body">

        {/* Left: AI Avatar */}
        <div className="avatar-panel">
          <AvatarStream streamUrl={avatarUrl} />
          <div className="question-bubble">
            {currentQuestion?.question || "Starting interview…"}
          </div>
          <span className="question-type-tag">
            {currentQuestion?.type?.toUpperCase()}
          </span>
        </div>

        {/* Centre: Candidate */}
        <div className="candidate-panel">
          <CandidateVideo stream={localStream} />
          <div className="answer-controls">
            {state.status === "waiting_for_answer" && !isRecording && (
              <button className="btn-answer start" onClick={handleStartAnswer}>
                🎙 Start Answer
              </button>
            )}
            {isRecording && (
              <button className="btn-answer stop" onClick={handleStopAnswer}>
                ⏹ Submit Answer
              </button>
            )}
            {state.status === "processing" && (
              <div className="processing-indicator">
                ⚙ Analysing your answer…
              </div>
            )}
          </div>
        </div>

        {/* Right: Live Metrics */}
        <div className="metrics-panel">
          <LiveMetrics metrics={metrics} />
        </div>
      </div>
    </div>
  );
}
