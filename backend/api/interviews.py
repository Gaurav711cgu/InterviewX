"""
InterviewX — Interviews API
Endpoints: create, start, WebSocket stream, end session
"""
import json
import uuid
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from pydantic import BaseModel
from agents.orchestrator import InterviewOrchestrator
from agents.llm_agent import parse_jd
from utils.database import get_db, get_redis

router = APIRouter()

# In-memory orchestrator registry (use Redis in production)
_sessions: dict[str, InterviewOrchestrator] = {}


# ── Request / Response models ─────────────────────────────────

class CreateInterviewRequest(BaseModel):
    jd_text: str
    candidate_name: str
    candidate_email: str
    role_override: str | None = None

class CreateInterviewResponse(BaseModel):
    session_id: str
    parsed_jd: dict
    candidate_link: str


# ── Endpoints ─────────────────────────────────────────────────

@router.post("/", response_model=CreateInterviewResponse)
async def create_interview(req: CreateInterviewRequest):
    """
    Parse the JD with Claude, create session, return candidate link.
    """
    session_id = str(uuid.uuid4())

    # Parse JD with Claude
    parsed_jd = await parse_jd(req.jd_text)
    if req.role_override:
        parsed_jd["role_title"] = req.role_override

    # Create orchestrator
    candidate = {
        "display_name": req.candidate_name,
        "email": req.candidate_email,
    }
    orch = InterviewOrchestrator(session_id, candidate, parsed_jd)
    _sessions[session_id] = orch

    # Persist session metadata
    redis = await get_redis()
    await redis.set(
        f"session:{session_id}:meta",
        json.dumps({"jd": parsed_jd, "candidate": candidate, "state": "created"}),
        ex=7200,
    )

    return {
        "session_id": session_id,
        "parsed_jd": parsed_jd,
        "candidate_link": f"http://localhost:5173/interview/{session_id}",
    }


@router.post("/{session_id}/start")
async def start_interview(session_id: str):
    """Start the interview — launches avatar and returns first question."""
    orch = _get_orch(session_id)
    first_question = await orch.start()
    return {"session_id": session_id, "first_question": first_question}


@router.post("/{session_id}/end")
async def end_interview(session_id: str):
    """End the session and return the full SHAP evaluation report."""
    orch = _get_orch(session_id)
    report = await orch.finalize()
    return {"session_id": session_id, "report": report}


@router.get("/{session_id}")
async def get_interview(session_id: str):
    """Get session state and history."""
    redis = await get_redis()
    meta = await redis.get(f"session:{session_id}:meta")
    history_raw = await redis.get(f"session:{session_id}:history")
    if not meta:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "meta": json.loads(meta),
        "history": json.loads(history_raw) if history_raw else [],
    }


@router.websocket("/ws/{session_id}")
async def websocket_interview(websocket: WebSocket, session_id: str):
    """
    WebSocket endpoint for real-time interview streaming.
    
    Messages from client:
      { "type": "video_frame", "data": "<base64 jpeg>" }
      { "type": "answer_audio", "data": "<base64 audio>" }
    
    Messages to client:
      { "type": "frame_analysis", "data": {...} }
      { "type": "answer_processed", "data": {...} }
      { "type": "next_question",    "data": {...} }
      { "type": "interview_complete", "data": {...} }
    """
    await websocket.accept()
    orch = _get_orch(session_id)

    try:
        while True:
            msg = await websocket.receive_json()
            msg_type = msg.get("type")

            if msg_type == "video_frame":
                import base64
                frame_bytes = base64.b64decode(msg["data"])
                frame_result = await orch.process_video_frame(frame_bytes)
                await websocket.send_json({"type": "frame_analysis", "data": frame_result})

            elif msg_type == "answer_audio":
                import base64
                audio_bytes = base64.b64decode(msg["data"])
                result = await orch.process_answer(audio_bytes)

                if result["status"] == "complete":
                    report = await orch.finalize()
                    await websocket.send_json({"type": "interview_complete", "data": report})
                    break
                else:
                    await websocket.send_json({
                        "type": "answer_processed",
                        "data": {
                            "turn": result["turn"],
                            "next_question": result.get("next_question"),
                        }
                    })

    except WebSocketDisconnect:
        print(f"Client disconnected: {session_id}")
    except Exception as e:
        await websocket.send_json({"type": "error", "data": str(e)})


def _get_orch(session_id: str) -> InterviewOrchestrator:
    orch = _sessions.get(session_id)
    if not orch:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    return orch
