# 🎭 InterviewX — Real-Time AI Avatar Interview System

> **AureetureAI × Technex'26 | IIT BHU | AI Avatar Interview Challenge**
> Submitted via Unstop | Team: DEBUG THUGS | Gaurav Kumar Nayak | C.V. Raman Global University

---

## 🧠 What is InterviewX?

InterviewX is a **production-grade, real-time AI Avatar Interview System** that conducts intelligent, adaptive, multimodal job interviews. It combines:

- A **3D animated AI avatar** (D-ID + ElevenLabs TTS) that speaks questions naturally
- An **adaptive LLM engine** (Claude AI) that dynamically generates follow-up questions based on candidate responses
- **Multimodal analysis** — simultaneous speech (Whisper ASR), facial expression (MediaPipe), and content analysis
- A **bias-aware scoring system** with full SHAP-based explainability
- A **real-time dashboard** for recruiters with per-dimension scorecards

---

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                     CANDIDATE BROWSER                        │
│  WebRTC Video/Audio ──► React Frontend (port 5173)          │
└──────────────────────────────┬──────────────────────────────┘
                               │ WebSocket + REST
┌──────────────────────────────▼──────────────────────────────┐
│                   FASTAPI BACKEND (port 8000)                │
│                                                             │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │ Session Mgr │  │ Agent Orch.  │  │  Approval Queue  │   │
│  └──────┬──────┘  └──────┬───────┘  └────────┬─────────┘   │
│         │                │                    │             │
│  ┌──────▼──────────────────────────────────────▼─────────┐  │
│  │                  AGENT PIPELINE                        │  │
│  │                                                        │  │
│  │  [ASR Agent]──►[CV Agent]──►[LLM Agent]──►[Scorer]   │  │
│  │  Whisper        MediaPipe    Claude AI     SHAP        │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │  PostgreSQL  │  │    Redis     │  │    S3 Storage    │   │
│  │  (sessions)  │  │  (state)     │  │  (recordings)    │   │
│  └──────────────┘  └──────────────┘  └──────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────┐
│               EXTERNAL AI SERVICES                           │
│  Anthropic Claude API  │  D-ID Streaming  │  ElevenLabs TTS │
└─────────────────────────────────────────────────────────────┘
```

---

## 🔄 Inference Flow

### Step 1 — Interview Setup
```
Recruiter uploads JD → Claude parses required skills/seniority →
Interview config stored in PostgreSQL → Candidate receives secure link
```

### Step 2 — Session Initialization
```
Candidate opens link → WebRTC handshake → Camera/mic permissions →
Redis session state created → Avatar loaded via D-ID streaming API
```

### Step 3 — Question Generation (Claude AI)
```python
# Adaptive question generation prompt (simplified)
system_prompt = """
You are an expert technical interviewer for {role}.
JD Skills: {jd_skills}
Conversation so far: {conversation_history}
Last answer score: {depth_score}/5

Generate the NEXT most appropriate question.
If depth_score < 3: simplify or probe vagueness
If depth_score >= 4: escalate complexity
Always follow up on specific claims the candidate made.
Output JSON: { "question": str, "type": "technical|behavioral|situational", "difficulty": 1-5 }
"""
```

### Step 4 — Multimodal Processing (per answer)
```
Audio stream ──► Whisper ASR ──► transcript + filler_word_rate + pace_wpm
Video stream ──► MediaPipe ──► eye_contact_pct + head_pose + micro_expressions
Transcript ──► Claude ──► depth_score + accuracy_score + STAR_compliance
Audio features ──► Prosody CNN ──► confidence_index + pitch_variation
```

### Step 5 — Bias Filter
```python
# Strip all demographic signals before scoring
BIAS_FIELDS_TO_REMOVE = [
    "candidate_name", "gender_inference", "accent_origin",
    "ethnicity_inference", "university_tier", "appearance_score"
]
clean_context = {k: v for k, v in context.items() if k not in BIAS_FIELDS_TO_REMOVE}
# Score only on: technical_content, communication_quality, problem_solving_structure
```

### Step 6 — SHAP Scoring
```
XGBoost scorer trained on interview outcome data →
SHAP TreeExplainer generates per-feature importance →
Human-readable explanation: "Technical Depth: 78/100 because
  (+) Correctly explained distributed tracing (+12pts)
  (+) Used STAR method for debugging story (+8pts)  
  (-) Missed concurrency edge case (-6pts)
  (-) 3 filler words per answer (-4pts)"
```

### Step 7 — Report Generation
```
5 dimension scores → weighted aggregate → hiring recommendation →
SHAP explanation per dimension → PDF report → recruiter dashboard
```

---

## 📁 Project Structure

```
interviewx/
├── backend/
│   ├── main.py                    # FastAPI app entry point
│   ├── requirements.txt
│   ├── agents/
│   │   ├── asr_agent.py           # Whisper speech-to-text agent
│   │   ├── cv_agent.py            # MediaPipe facial analysis agent
│   │   ├── llm_agent.py           # Claude adaptive question engine
│   │   ├── scorer_agent.py        # SHAP-based evaluation agent
│   │   └── orchestrator.py        # Agent pipeline coordinator
│   ├── api/
│   │   ├── interviews.py          # Interview session endpoints
│   │   ├── analysis.py            # Real-time analysis endpoints
│   │   └── reports.py             # Score report endpoints
│   ├── models/
│   │   ├── session.py             # SQLAlchemy session model
│   │   ├── candidate.py           # Candidate profile model
│   │   └── report.py              # Score report model
│   ├── services/
│   │   ├── avatar_service.py      # D-ID + ElevenLabs integration
│   │   ├── bias_filter.py         # Demographic signal stripper
│   │   └── jd_parser.py           # JD skill extraction (Claude)
│   └── utils/
│       ├── database.py            # PostgreSQL + Redis setup
│       └── config.py              # Environment configuration
├── frontend/
│   ├── package.json
│   ├── src/
│   │   ├── App.jsx
│   │   ├── pages/
│   │   │   ├── Setup.jsx          # Interview configuration page
│   │   │   ├── Interview.jsx      # Live interview room
│   │   │   └── Report.jsx         # Score report viewer
│   │   ├── components/
│   │   │   ├── AvatarStream.jsx   # D-ID avatar video component
│   │   │   ├── CandidateVideo.jsx # WebRTC candidate stream
│   │   │   ├── LiveMetrics.jsx    # Real-time analysis overlay
│   │   │   └── ScoreCard.jsx      # SHAP scorecard component
│   │   └── hooks/
│   │       ├── useWebRTC.js       # WebRTC connection hook
│   │       └── useInterview.js    # Interview state management
└── docker-compose.yml
```

---

## 🤖 Models & AI Services

| Component | Model / Service | Purpose |
|-----------|----------------|---------|
| Question Generation | `claude-sonnet-4-6` | Adaptive interview questions + answer depth analysis |
| JD Parsing | `claude-sonnet-4-6` | Extract skills, seniority, competencies from JD |
| Speech-to-Text | `openai/whisper-medium` | Real-time audio transcription (WER < 5%) |
| Face Analysis | `MediaPipe Face Mesh` | 468 facial landmarks, eye contact, head pose |
| Emotion Recognition | Custom TF CNN (FER-2013) | 7-class facial emotion from landmark features |
| Confidence Signal | Librosa + custom model | Pitch variance, energy, hesitation detection |
| Bias-Aware Scoring | `XGBoost + SHAP` | Multi-dim scoring with explainability |
| Avatar Rendering | `D-ID Streaming API` | Real-time lip-sync video generation |
| Text-to-Speech | `ElevenLabs API` | Natural interviewer voice synthesis |

---

## ⚡ Quick Start

### With Docker (Recommended)

```bash
git clone https://github.com/Gaurav711cgu/InterviewX.git
cd InterviewX

# Set environment variables
cp .env.example .env
# Edit .env with your API keys (see below)

docker-compose up --build
# Frontend: http://localhost:5173
# Backend API: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

### Local Development

```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Start PostgreSQL + Redis (or use Docker)
docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=interviewx postgres:15
docker run -d -p 6379:6379 redis:7

uvicorn main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
npm install
npm run dev
# Opens http://localhost:5173
```

---

## 🔑 Environment Variables

```env
# Anthropic
ANTHROPIC_API_KEY=your_anthropic_key

# D-ID Avatar
DID_API_KEY=your_did_key
DID_PRESENTER_ID=amy-jcwCkr1grs   # default presenter

# ElevenLabs TTS
ELEVENLABS_API_KEY=your_elevenlabs_key
ELEVENLABS_VOICE_ID=21m00Tcm4TlvDq8ikWAM   # Rachel voice

# Database
DATABASE_URL=postgresql://postgres:interviewx@localhost:5432/interviewx
REDIS_URL=redis://localhost:6379

# AWS S3 (for video storage)
AWS_ACCESS_KEY_ID=your_aws_key
AWS_SECRET_ACCESS_KEY=your_aws_secret
S3_BUCKET=interviewx-recordings

# App
SECRET_KEY=your_secret_key_here
ENVIRONMENT=development
```

---

## 🌐 API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/interviews` | Create interview session + parse JD |
| `GET` | `/api/interviews/{id}` | Get session details |
| `WS` | `/ws/interviews/{id}` | WebSocket for live audio/video stream |
| `POST` | `/api/interviews/{id}/start` | Start interview, launch avatar |
| `POST` | `/api/analysis/audio` | Process audio chunk → transcript + prosody |
| `POST` | `/api/analysis/video` | Process video frame → facial signals |
| `POST` | `/api/analysis/answer` | Score complete answer (Claude + SHAP) |
| `GET` | `/api/interviews/{id}/next-question` | Get next adaptive question |
| `POST` | `/api/interviews/{id}/end` | End session, trigger full evaluation |
| `GET` | `/api/reports/{id}` | Get full SHAP score report |
| `GET` | `/api/reports/{id}/pdf` | Download PDF report |
| `GET` | `/api/dashboard/stats` | Fleet-wide recruiter statistics |

---

## 📊 Scoring Dimensions

| Dimension | Weight | Signals Used |
|-----------|--------|-------------|
| Technical Depth | 30% | Answer accuracy, concept coverage, depth score from Claude |
| Communication Clarity | 20% | Filler word rate, pace, sentence completion, vocabulary richness |
| Problem-Solving | 20% | Structure score, edge case coverage, STAR compliance |
| Behavioral Alignment | 20% | STAR method, specificity, outcome focus |
| Confidence Index | 10% | Eye contact, pitch variation, energy, hesitation rate |

**Score Bands:** 0–49 (Reject) · 50–64 (Maybe) · 65–79 (Advance) · 80–100 (Strong Yes)

---

## ⚖️ Bias Mitigation

InterviewX implements a multi-layer fairness architecture:

1. **Signal Stripping** — Name, appearance, accent origin removed before LLM scoring
2. **Accent-Normalised ASR** — Whisper multilingual model reduces accent penalty
3. **Rubric Anchoring** — Scores anchored to JD requirements, not interviewer preference
4. **Fairness Metrics** — Demographic parity + equalised odds computed post-session
5. **Candidate Explainability** — Every score dimension has a human-readable reason
6. **Challenge Mechanism** — Candidates can flag a dimension for human re-review

---

## 🔒 Real-World Constraints Handled

| Constraint | Solution |
|------------|----------|
| Poor video quality | Fallback to voice-only mode, no score penalty |
| Network interruption | Redis session state survives reconnect |
| Non-native English | Whisper multilingual, accent-normalised scoring |
| LLM latency | Question pre-generated during candidate's answer |
| 1000+ concurrent sessions | Redis pub/sub + async FastAPI + connection pooling |

---

## 🧪 Running Tests

```bash
cd backend
pytest tests/ -v --cov=. --cov-report=html

# Key test files:
# tests/test_llm_agent.py     — Claude adaptive question generation
# tests/test_scorer.py        — SHAP scoring validation
# tests/test_bias_filter.py   — Demographic signal stripping
# tests/test_asr_agent.py     — Whisper transcription accuracy
```

---

## 📹 Demo Video

The 5-minute demo video covers:
1. **0:00–0:45** — Interview setup (JD upload, skill parsing, config)
2. **0:45–2:30** — Live AI interview (avatar, adaptive questions, real-time metrics)
3. **2:30–4:00** — Multimodal analysis overlay (speech, facial, content signals)
4. **4:00–5:00** — Score report with SHAP explanations + hiring recommendation

---

## 👤 Author

**Gaurav Kumar Nayak**
B.Tech CSE | C.V. Raman Global University, Bhubaneswar
📧 gauravnayak711@gmail.com | 📱 +91 8658995681
🔗 [GitHub](https://github.com/Gaurav711cgu) | Team: DEBUG THUGS

---

## 📄 License

MIT License — See `LICENSE` for details.

---

*Built for AureetureAI × Technex'26 AI Avatar Interview Challenge*
*Submission Period: 2nd – 14th March 2026 | Platform: Unstop*
