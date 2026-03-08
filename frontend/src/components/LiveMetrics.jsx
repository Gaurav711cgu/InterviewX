import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";

export default function LiveMetrics({ metrics = {} }) {
  const {
    eye_contact_score   = 0,
    confidence_index    = 0,
    composure_index     = 0,
    pace_wpm            = 0,
    filler_rate         = 0,
    history             = [],
  } = metrics;

  const gauge = (val, color) => (
    <div className="metric-gauge">
      <div className="gauge-bar-bg">
        <div
          className="gauge-bar-fill"
          style={{ width: `${Math.min(val, 100)}%`, background: color }}
        />
      </div>
      <span className="gauge-value" style={{ color }}>{Math.round(val)}%</span>
    </div>
  );

  return (
    <div className="live-metrics">
      <h3 className="metrics-title">Live Analysis</h3>

      <div className="metric-row">
        <span className="metric-label">👁 Eye Contact</span>
        {gauge(eye_contact_score, "#06B6D4")}
      </div>

      <div className="metric-row">
        <span className="metric-label">💪 Confidence</span>
        {gauge(confidence_index, "#10B981")}
      </div>

      <div className="metric-row">
        <span className="metric-label">🧘 Composure</span>
        {gauge(composure_index, "#8B5CF6")}
      </div>

      <div className="metric-row">
        <span className="metric-label">🎙 Pace</span>
        <div className="pace-display">
          <span
            className="pace-value"
            style={{
              color: pace_wpm >= 120 && pace_wpm <= 160 ? "#10B981"
                   : pace_wpm === 0 ? "#3A5272"
                   : "#F59E0B"
            }}
          >
            {pace_wpm} wpm
          </span>
          <span className="pace-target">target: 120–160</span>
        </div>
      </div>

      <div className="metric-row">
        <span className="metric-label">🗣 Fillers</span>
        <span
          className="filler-value"
          style={{ color: filler_rate < 0.05 ? "#10B981" : filler_rate > 0.1 ? "#EF4444" : "#F59E0B" }}
        >
          {(filler_rate * 100).toFixed(1)}%
        </span>
      </div>

      {/* Confidence trend chart */}
      {history.length > 1 && (
        <div className="trend-chart">
          <span className="chart-label">Confidence Trend</span>
          <ResponsiveContainer width="100%" height={80}>
            <LineChart data={history}>
              <XAxis dataKey="q" hide />
              <YAxis domain={[0, 100]} hide />
              <Tooltip
                contentStyle={{ background: "#0C1628", border: "1px solid #142038", borderRadius: 6, fontSize: 11 }}
                labelStyle={{ color: "#A8BEDC" }}
                itemStyle={{ color: "#10B981" }}
              />
              <Line
                type="monotone"
                dataKey="confidence"
                stroke="#10B981"
                strokeWidth={2}
                dot={{ r: 3, fill: "#10B981" }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
