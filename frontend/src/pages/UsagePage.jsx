import { useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { getUsageSummary } from "../api";
import { useAuth } from "../context/AuthContext";

/** Admin-only usage and cost report (spec 003). */

function isoDaysAgo(days) {
  const d = new Date();
  d.setUTCDate(d.getUTCDate() - days);
  return d.toISOString().slice(0, 10);
}

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

function formatCost(value) {
  return value === null || value === undefined ? "no price" : `$${value.toFixed(6)}`;
}

const GROUP_LABELS = { user: "User", model: "Model", day: "Day" };

export default function UsagePage() {
  const { user } = useAuth();
  const [from, setFrom] = useState(isoDaysAgo(29));
  const [to, setTo] = useState(todayIso());
  const [groupBy, setGroupBy] = useState("model");
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (user?.role !== "admin") return;
    let cancelled = false;
    setLoading(true);
    setError("");
    getUsageSummary({ from, to, groupBy })
      .then((data) => {
        if (!cancelled) setReport(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [user, from, to, groupBy]);

  if (user && user.role !== "admin") return <Navigate to="/chat" replace />;

  return (
    <div className="usage-page">
      <h2>Usage and costs</h2>
      <p className="usage-help">
        Tokens and estimated cost (USD) for AI and embedding calls. Costs come from the MODEL_PRICES setting.
      </p>

      <div className="usage-controls">
        <label>
          From
          <input type="date" value={from} max={to} onChange={(e) => setFrom(e.target.value)} />
        </label>
        <label>
          To
          <input type="date" value={to} min={from} onChange={(e) => setTo(e.target.value)} />
        </label>
        <label>
          Group by
          <select value={groupBy} onChange={(e) => setGroupBy(e.target.value)}>
            <option value="model">Model</option>
            <option value="user">User</option>
            <option value="day">Day</option>
          </select>
        </label>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {loading && <p>Loading...</p>}

      {report && !loading && (
        <>
          {report.totals.unpriced_calls > 0 && (
            <div className="alert chat-alert">
              Some calls have no price configured; cost totals are incomplete ({report.totals.unpriced_calls} calls).
            </div>
          )}
          <table className="usage-table">
            <thead>
              <tr>
                <th>{GROUP_LABELS[groupBy]}</th>
                <th>Calls</th>
                <th>Input tokens</th>
                <th>Output tokens</th>
                <th>Cost (USD)</th>
              </tr>
            </thead>
            <tbody>
              <tr className="usage-total">
                <td>Total</td>
                <td>{report.totals.calls}</td>
                <td>{report.totals.input_tokens}</td>
                <td>{report.totals.output_tokens}</td>
                <td>{formatCost(report.totals.cost_usd)}</td>
              </tr>
              {report.groups.map((g) => (
                <tr key={`${g.key}-${g.label}`}>
                  <td>{g.label}</td>
                  <td>{g.calls}</td>
                  <td>{g.input_tokens}</td>
                  <td>{g.output_tokens}</td>
                  <td>{formatCost(g.cost_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {report.groups.length === 0 && <p>No usage in this range.</p>}
        </>
      )}
    </div>
  );
}
