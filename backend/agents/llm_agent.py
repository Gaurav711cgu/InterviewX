"""
InterviewX — LLM Agent
Adaptive question generation + answer depth analysis via Claude AI
"""
import json
import re
import anthropic
from utils.config import settings

client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

QUESTION_GEN_SYSTEM = """You are an expert technical interviewer conducting a real job interview.
Your goal: generate the single best NEXT question given the conversation so far.

Rules:
- If the last answer depth_score < 3: probe vagueness or simplify ("You mentioned X — can you clarify what you mean?")
- If depth_score >= 4: escalate complexity ("Great — now how would you handle X at 10x scale?")
- Always follow up on SPECIFIC claims the candidate just made
- Rotate between: technical, behavioral, situational types
- Never repeat a question already asked
- Keep the question conversational, not robotic

Respond ONLY with valid JSON:
{
  "question": "...",
  "type": "technical|behavioral|situational",
  "difficulty": 1-5,
  "probe_target": "what aspect you are testing"
}"""

ANSWER_ANALYSIS_SYSTEM = """You are evaluating a job interview answer for quality and depth.

Score the answer on:
1. depth_score (1-5): How deeply does the candidate understand the topic?
2. accuracy_score (1-5): Is the technical content correct?
3. structure_score (1-5): Is the answer well-structured? (STAR method for behavioral)
4. specificity_score (1-5): Does the candidate use concrete examples?
5. gap_detected: A specific knowledge gap revealed, or null

Respond ONLY with valid JSON:
{
  "depth_score": int,
  "accuracy_score": int,
  "structure_score": int,
  "specificity_score": int,
  "gap_detected": "string or null",
  "key_claims": ["list of specific claims candidate made"],
  "shap_reason": "1-2 sentence explanation of this score"
}"""

JD_PARSE_SYSTEM = """Extract structured hiring requirements from a job description.

Respond ONLY with valid JSON:
{
  "role_title": "...",
  "seniority": "junior|mid|senior|lead",
  "must_have_skills": ["skill1", "skill2"],
  "nice_to_have_skills": ["skill1"],
  "behavioral_competencies": ["ownership", "communication", ...],
  "domain": "backend|frontend|data|devops|pm|hr|...",
  "interview_focus": "What should the interviewer probe most?"
}"""


async def parse_jd(jd_text: str) -> dict:
    """Extract structured requirements from a job description."""
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1000,
        system=JD_PARSE_SYSTEM,
        messages=[{"role": "user", "content": f"Parse this JD:\n\n{jd_text}"}],
    )
    raw = response.content[0].text
    return json.loads(_clean_json(raw))


async def generate_question(
    role: str,
    jd_skills: list[str],
    conversation_history: list[dict],
    last_depth_score: int = 3,
    domain: str = "general",
) -> dict:
    """Generate the next adaptive interview question."""

    history_text = "\n".join(
        [f"Q: {turn['question']}\nA: {turn['answer']}" for turn in conversation_history]
    ) or "No questions asked yet — this is the opening question."

    user_prompt = f"""
Role: {role}
Domain: {domain}
Required Skills: {', '.join(jd_skills)}
Questions asked so far: {len(conversation_history)}
Last answer depth score: {last_depth_score}/5

Conversation history:
{history_text}

Generate the next best question.
"""
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=500,
        system=QUESTION_GEN_SYSTEM,
        messages=[{"role": "user", "content": user_prompt}],
    )
    raw = response.content[0].text
    return json.loads(_clean_json(raw))


async def analyse_answer(
    question: str,
    answer_transcript: str,
    role: str,
    domain: str,
) -> dict:
    """Score a candidate's answer for depth, accuracy, structure, and specificity."""

    user_prompt = f"""
Role being interviewed for: {role}
Domain: {domain}

Question asked:
{question}

Candidate's answer (transcribed):
{answer_transcript}

Evaluate this answer.
"""
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=600,
        system=ANSWER_ANALYSIS_SYSTEM,
        messages=[{"role": "user", "content": user_prompt}],
    )
    raw = response.content[0].text
    return json.loads(_clean_json(raw))


async def generate_session_summary(
    conversation_history: list[dict],
    role: str,
    jd_skills: list[str],
) -> dict:
    """Generate a final narrative summary of the interview session."""

    turns_text = "\n\n".join(
        [f"Q{i+1}: {t['question']}\nA{i+1}: {t['answer']}\nDepth: {t.get('depth_score', 'N/A')}/5"
         for i, t in enumerate(conversation_history)]
    )

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=800,
        system="You are a senior hiring manager writing a concise interview debrief.",
        messages=[{
            "role": "user",
            "content": f"""
Role: {role}
Required Skills: {', '.join(jd_skills)}

Full interview transcript:
{turns_text}

Write a structured JSON debrief:
{{
  "overall_impression": "2-3 sentence summary",
  "technical_strengths": ["list"],
  "technical_gaps": ["list"],
  "communication_notes": "1-2 sentences",
  "hiring_recommendation": "strong_yes|yes|maybe|no",
  "recommendation_reason": "1-2 sentences"
}}
"""
        }],
    )
    raw = response.content[0].text
    return json.loads(_clean_json(raw))


def _clean_json(text: str) -> str:
    """Strip markdown code fences if present."""
    text = text.strip()
    text = re.sub(r"^```json\s*", "", text)
    text = re.sub(r"^```\s*", "", text)
    text = re.sub(r"```$", "", text)
    return text.strip()
