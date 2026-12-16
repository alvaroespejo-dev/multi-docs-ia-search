import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { register as apiRegister } from "../api";

// Set VITE_SHOW_DEMO_LOGIN=true at build time to show the demo account box.
const showDemo = import.meta.env.VITE_SHOW_DEMO_LOGIN === "true";
const DEMO_EMAIL = "demo@example.com";
const DEMO_PASSWORD = "demo1234";

export default function LoginPage() {
  const [isRegister, setIsRegister] = useState(false);
  // In demo mode the fields are prefilled so visitors can sign in right away.
  const [email, setEmail] = useState(showDemo ? DEMO_EMAIL : "");
  const [password, setPassword] = useState(showDemo ? DEMO_PASSWORD : "");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);

  const { login } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");

    if (!email.trim() || !password) {
      setError("Please fill in all required fields.");
      return;
    }

    if (isRegister) {
      if (password.length < 8) {
        setError("Password must be at least 8 characters long.");
        return;
      }
      if (password !== confirmPassword) {
        setError("Passwords do not match.");
        return;
      }
    }

    setLoading(true);
    try {
      if (isRegister) {
        await apiRegister(email, password);
        setSuccess("Account created successfully! Signing in...");
        await login(email, password);
        navigate("/chat");
      } else {
        await login(email, password);
        navigate("/chat");
      }
    } catch (err) {
      setError(err.message || "Authentication failed. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <div className="auth-card">
        <div className="auth-header">
          <div className="auth-logo">
            <span className="brand-icon">◈</span>
          </div>
          <h1 className="auth-title">MultiDocsIASearch</h1>
          <p className="auth-subtitle">
            Enterprise Knowledge Assistant with Grounded Citations
          </p>
        </div>

        <div className="auth-tabs">
          <button
            type="button"
            className={`auth-tab ${!isRegister ? "active" : ""}`}
            onClick={() => {
              setIsRegister(false);
              setError("");
              setSuccess("");
            }}
          >
            Sign In
          </button>
          <button
            type="button"
            className={`auth-tab ${isRegister ? "active" : ""}`}
            onClick={() => {
              setIsRegister(true);
              setError("");
              setSuccess("");
            }}
          >
            Create Account
          </button>
        </div>

        {error && <div className="alert alert-error">{error}</div>}
        {success && <div className="alert alert-success">{success}</div>}

        <form onSubmit={handleSubmit} className="auth-form">
          <div className="form-group">
            <label htmlFor="email">Email Address</label>
            <input
              id="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@organization.com"
              required
              autoFocus
            />
          </div>

          <div className="form-group">
            <label htmlFor="password">Password</label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              required
            />
          </div>

          {isRegister && (
            <div className="form-group">
              <label htmlFor="confirmPassword">Confirm Password</label>
              <input
                id="confirmPassword"
                type="password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="••••••••"
                required
              />
            </div>
          )}

          <button type="submit" className="btn-primary auth-submit" disabled={loading}>
            {loading ? (
              <span className="btn-spinner"></span>
            ) : isRegister ? (
              "Register & Continue"
            ) : (
              "Sign In"
            )}
          </button>
        </form>

        {showDemo && !isRegister && (
          <div
            className="demo-credentials"
            style={{
              margin: "0 0 1rem",
              padding: "0.75rem 1rem",
              borderRadius: "8px",
              border: "1px dashed var(--border, #888)",
              fontSize: "0.9rem",
            }}
          >
            <strong>Demo account</strong>
            <div>Email: <code>demo@example.com</code></div>
            <div>Password: <code>demo1234</code></div>
          </div>
        )}

        <div className="auth-footer">
          <p>
            Secure, encrypted authentication with JWT and strict role-based access control.
          </p>
        </div>
      </div>
    </div>
  );
}
