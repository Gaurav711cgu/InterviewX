import { useState } from "react";
import { useNavigate } from "react-router-dom";

export default function Setup() {
  const [jdText, setJdText]       = useState("");
  const [candidateName, setName]  = useState("");
  const [candidateEmail, setEmail]= useState("");
  const [loading, setLoading]     = useState(false);
  const [parsed, setParsed]       = useState(null);
  const navigate = useNavigate();

  const handleCreate = async () => {
    if (!jdText || !candidateName || !candidateEmail) return;
    setLoading(true);
    const res = await fetch("http://localhost:8000/api/interviews/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        jd_text:         jdText,
        candidate_name:  candidateName,
        candidate_email: candidateEmail,
      }),
    });
    const data = await res.json();
    setParsed(data.parsed_jd);
    setLoading(false);
  };

  const handleLaunch = async () => {
    const res = await fetch("http://localhost:8000/api/interviews/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        jd_text:         jdText,
        candidate_name:  candidateName,
        candidate_email: candidateEmail,
      }),
    });
    const data = await res.json();
    navigate(`/interview/${data.session_id}`);
  };

  return (
    <div className="setup-page">
      <div className="setup-card">
        <div className="setup-header">
          <span className="logo">InterviewX</span>
          <span className="tagline">AI Avatar Interview System</span>
        </div>

        <div className="form-group">
          <label>Candidate Name</label>
          <input value={candidateName} onChange={e => setName(e.target.value)}
            placeholder="Priya Sharma" className="input" />
        </div>

        <div className="form-group">
          <label>Candidate Email</label>
          <input value={candidateEmail} onChange={e => setEmail(e.target.value)}
            placeholder="priya@example.com" className="input" />
        </div>

        <div className="form-group">
          <label>Job Description</label>
          <textarea value={jdText} onChange={e => setJdText(e.target.value)}
            placeholder="Paste the full job description here…"
            className="textarea" rows={8} />
        </div>

        {parsed && (
          <div className="parsed-preview">
            <h4>✅ JD Parsed by Claude AI</h4>
            <div className="parsed-row"><b>Role:</b> {parsed.role_title}</div>
            <div className="parsed-row"><b>Seniority:</b> {parsed.seniority}</div>
            <div className="parsed-row"><b>Domain:</b> {parsed.domain}</div>
            <div className="parsed-row">
              <b>Key Skills:</b> {parsed.must_have_skills?.join(", ")}
            </div>
          </div>
        )}

        <div className="setup-actions">
          <button onClick={handleCreate} disabled={loading} className="btn-secondary">
            {loading ? "Parsing JD…" : "Preview JD Parse"}
          </button>
          <button onClick={handleLaunch} className="btn-primary">
            🎭 Launch AI Interview →
          </button>
        </div>
      </div>
    </div>
  );
}
