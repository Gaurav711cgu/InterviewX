import { RadarChart, Radar, PolarGrid, PolarAngleAxis, ResponsiveContainer, Tooltip } from "recharts";

const COLORS = {
  technical_depth:        "#3B82F6",
  communication_clarity:  "#06B6D4",
  problem_solving:        "#8B5CF6",
  behavioral_alignment:   "#10B981",
  confidence_index:       "#F59E0B",
};

const DIM_LABELS = {
  technical_depth:        "Technical Depth",
  communication_clarity:  "Communication",
  problem_solving:        "Problem Solving",
  behavioral_alignment:   "Behavioral",
  confidence_index:       "Confidence",
};

const BAND_COLORS = {
  "Strong Yes":  "#10B981",
  "Advance":     "#3B82F6",
  "Maybe":       "#F59E0B",
  "Reject":      "#EF4444",
};

export default function ScoreCard({ report }) {
  if (!report) return <div className="scorecard-loading">Loading report…</div>;

  const { overall_score, recommendation, dimensions, shap_explanations, narrative } = report;
  const bandColor = BAND_COLORS[recommendation] || "#6366F1";

  const radarData = Object.entries(dimensions).map(([key, val]) => ({
    subject: DIM_LABELS[key] || key,
    score: val,
    fullMark: 100,
  }));

  return (
    <div className="scorecard">

      {/* Overall Score */}
      <div className="scorecard-hero" style={{ borderColor: bandColor }}>
        <div className="score-number" style={{ color: bandColor }}>
          {overall_score}
          <span className="score-denom">/100</span>
        </div>
        <div className="recommendation" style={{ color: bandColor }}>
          {recommendation}
        </div>
        <p className="narrative">{narrative}</p>
      </div>

      {/* Radar Chart */}
      <div className="scorecard-radar">
        <ResponsiveContainer width="100%" height={260}>
          <RadarChart data={radarData} margin={{ top: 10, right: 20, bottom: 10, left: 20 }}>
            <PolarGrid stroke="#1A3050" />
            <PolarAngleAxis
              dataKey="subject"
              tick={{ fill: "#A8BEDC", fontSize: 11, fontFamily: "Calibri" }}
            />
            <Radar
              name="Score"
              dataKey="score"
              stroke={bandColor}
              fill={bandColor}
              fillOpacity={0.22}
              strokeWidth={2}
            />
            <Tooltip
              contentStyle={{ background: "#0C1628", border: `1px solid ${bandColor}`, borderRadius: 8 }}
              labelStyle={{ color: "#FFFFFF" }}
              itemStyle={{ color: bandColor }}
            />
          </RadarChart>
        </ResponsiveContainer>
      </div>

      {/* Dimension breakdown */}
      <div className="dimensions-list">
        {Object.entries(dimensions).map(([key, score]) => {
          const color = COLORS[key] || "#6366F1";
          const expl  = shap_explanations?.[key];
          return (
            <div key={key} className="dimension-row">
              <div className="dim-header">
                <span className="dim-label">{DIM_LABELS[key]}</span>
                <span className="dim-score" style={{ color }}>{score}/100</span>
              </div>
              <div className="dim-bar-bg">
                <div
                  className="dim-bar-fill"
                  style={{ width: `${score}%`, background: color }}
                />
              </div>
              {expl && (
                <div className="shap-reasons">
                  {expl.reasons?.map((r, i) => (
                    <span
                      key={i}
                      className={`shap-chip ${r.includes("(+)") ? "positive" : "negative"}`}
                    >
                      {r}
                    </span>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Fairness notice */}
      <div className="fairness-notice">
        ⚖ Bias-aware: demographic signals were removed before scoring.
        Scores reflect technical and communication performance only.
      </div>
    </div>
  );
}
