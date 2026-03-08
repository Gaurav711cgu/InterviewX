"""
InterviewX — Agent Orchestrator
Coordinates the full interview pipeline: ASR → CV → LLM → Scorer
"""
import asyncio
from typing import Optional
from agents.llm_agent import generate_question, analyse_answer, generate_session_summary
from agents.asr_agent import transcribe_audio
from agents.cv_agent  import CVAgent
from agents.scorer_agent import (
    strip_bias_signals, compute_dimension_scores,
    compute_overall_score, generate_shap_explanations, build_full_report,
)
from services.avatar_service import speak_question
from utils.database import get_redis

MAX_QUESTIONS = 12
MIN_QUESTIONS = 6


class InterviewOrchestrator:
    def __init__(self, session_id: str, candidate: dict, jd_parsed: dict):
        self.session_id  = session_id
        self.candidate   = strip_bias_signals(candidate)   # bias filter on intake
        self.jd          = jd_parsed
        self.history: list[dict] = []
        self.cv_agent    = CVAgent()
        self._asr_buffer: list[dict] = []
        self._current_question: Optional[dict] = None
        self._question_number = 0
        self.redis = None

    async def start(self):
        """Initialize Redis and generate the opening question."""
        self.redis = await get_redis()
        await self._set_state("running")
        return await self._next_question()

    async def process_video_frame(self, frame_bytes: bytes) -> dict:
        """Process a single video frame (called every ~500ms)."""
        return self.cv_agent.process_frame(frame_bytes)

    async def process_answer(self, audio_bytes: bytes) -> dict:
        """
        Full pipeline for one Q&A turn:
        1. Transcribe audio (Whisper)
        2. Analyse answer content (Claude)
        3. Generate next question (Claude, adaptive)
        4. Store turn in history
        """
        if not self._current_question:
            raise ValueError("No active question to answer")

        # 1. Transcribe
        asr_result = await transcribe_audio(audio_bytes)
        transcript = asr_result["transcript"]

        # 2. Analyse answer
        analysis = await analyse_answer(
            question=self._current_question["question"],
            answer_transcript=transcript,
            role=self.jd["role_title"],
            domain=self.jd["domain"],
        )
        analysis["question_type"] = self._current_question["type"]

        # 3. Store turn
        turn = {
            "question_number": self._question_number,
            "question": self._current_question["question"],
            "question_type": self._current_question["type"],
            "difficulty": self._current_question["difficulty"],
            "answer": transcript,
            "asr_metrics": {k: v for k, v in asr_result.items() if k != "transcript"},
            **analysis,
        }
        self.history.append(turn)
        self._asr_buffer.append(asr_result)

        # 4. Save to Redis
        await self._save_history()

        # 5. Check if interview is done
        if self._question_number >= MAX_QUESTIONS or (
            self._question_number >= MIN_QUESTIONS and self._should_end()
        ):
            return {"status": "complete", "turn": turn}

        # 6. Generate next question
        next_q = await self._next_question(last_depth=analysis.get("depth_score", 3))
        return {"status": "continue", "turn": turn, "next_question": next_q}

    async def finalize(self) -> dict:
        """End the interview and produce the full evaluation report."""
        await self._set_state("finalizing")

        # Aggregate multimodal signals
        cv_summary  = self.cv_agent.get_session_summary()
        asr_agg     = _aggregate_asr(self._asr_buffer)
        llm_scores  = self.history

        # Compute dimensions (bias-free)
        dimensions  = compute_dimension_scores(llm_scores, asr_agg, cv_summary)
        shap_expl   = generate_shap_explanations(dimensions, llm_scores, asr_agg, cv_summary)
        summary     = await generate_session_summary(
            self.history, self.jd["role_title"], self.jd["must_have_skills"]
        )
        report = build_full_report(
            candidate_name=self.candidate.get("display_name", "Candidate"),
            role=self.jd["role_title"],
            dimension_scores=dimensions,
            shap_explanations=shap_expl,
            session_summary=summary,
        )

        await self._set_state("complete")
        return report

    # ── Private helpers ───────────────────────────────────────

    async def _next_question(self, last_depth: int = 3) -> dict:
        self._question_number += 1
        q = await generate_question(
            role=self.jd["role_title"],
            jd_skills=self.jd["must_have_skills"],
            conversation_history=self.history,
            last_depth_score=last_depth,
            domain=self.jd["domain"],
        )
        self._current_question = q
        # Fire-and-forget: send to avatar TTS (non-blocking)
        asyncio.create_task(speak_question(self.session_id, q["question"]))
        return q

    def _should_end(self) -> bool:
        """End early if last 3 answers all have high depth scores."""
        if len(self.history) < 3:
            return False
        recent = self.history[-3:]
        return all(t.get("depth_score", 0) >= 4 for t in recent)

    async def _set_state(self, state: str):
        if self.redis:
            await self.redis.set(f"session:{self.session_id}:state", state, ex=3600)

    async def _save_history(self):
        import json
        if self.redis:
            await self.redis.set(
                f"session:{self.session_id}:history",
                json.dumps(self.history),
                ex=3600,
            )


def _aggregate_asr(asr_buffer: list[dict]) -> dict:
    """Average all per-answer ASR metrics into a session-level summary."""
    if not asr_buffer:
        return {}
    keys = [k for k in asr_buffer[0] if k != "transcript"]
    return {
        k: round(sum(r.get(k, 0) for r in asr_buffer) / len(asr_buffer), 4)
        for k in keys
    }
