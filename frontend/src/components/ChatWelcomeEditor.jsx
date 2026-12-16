import { useState } from "react";
import { updateChatWelcome } from "../api";

// Limits mirror backend/app/schemas.py (ChatWelcomeIn) and data-model.md.
export const WELCOME_LIMITS = {
  badge: 40,
  title: 120,
  description: 500,
  question: 200,
  maxSuggestions: 6,
};

/** Returns an error message, or "" when the value is valid. */
function checkWelcome(form) {
  const badge = form.badge.trim();
  const title = form.title.trim();
  const description = form.description.trim();
  const questions = form.suggestions.map((s) => s.trim()).filter((s) => s !== "");
  if (!badge) return "Badge is required.";
  if (badge.length > WELCOME_LIMITS.badge) return `Badge allows at most ${WELCOME_LIMITS.badge} characters.`;
  if (!title) return "Title is required.";
  if (title.length > WELCOME_LIMITS.title) return `Title allows at most ${WELCOME_LIMITS.title} characters.`;
  if (!description) return "Description is required.";
  if (description.length > WELCOME_LIMITS.description) return `Description allows at most ${WELCOME_LIMITS.description} characters.`;
  if (questions.length < 1) return "Add at least one suggested question.";
  if (questions.length > WELCOME_LIMITS.maxSuggestions) return `You can add up to ${WELCOME_LIMITS.maxSuggestions} questions.`;
  if (questions.some((q) => q.length > WELCOME_LIMITS.question)) return `Each question allows at most ${WELCOME_LIMITS.question} characters.`;
  if (form.suggestions.some((s) => s.trim() === "")) return "Some suggested questions are empty.";
  return "";
}

export default function ChatWelcomeEditor({ initial, onClose, onSaved, inline = false }) {
  const [form, setForm] = useState({
    badge: initial.badge,
    title: initial.title,
    description: initial.description,
    suggestions: [...initial.suggestions],
  });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const setField = (name) => (e) => setForm({ ...form, [name]: e.target.value });

  const setSuggestion = (idx, value) =>
    setForm({ ...form, suggestions: form.suggestions.map((s, i) => (i === idx ? value : s)) });

  const removeSuggestion = (idx) =>
    setForm({ ...form, suggestions: form.suggestions.filter((_, i) => i !== idx) });

  const addSuggestion = () => setForm({ ...form, suggestions: [...form.suggestions, ""] });

  const handleSave = async (e) => {
    e.preventDefault();
    const problem = checkWelcome(form);
    if (problem) {
      setError(problem);
      return;
    }
    const body = {
      badge: form.badge.trim(),
      title: form.title.trim(),
      description: form.description.trim(),
      suggestions: form.suggestions.map((s) => s.trim()),
    };
    setSaving(true);
    setError("");
    try {
      const saved = await updateChatWelcome(body);
      onSaved(saved);
      if (!inline) onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const formView = (
      <form
        className="welcome-editor"
        role={inline ? undefined : "dialog"}
        aria-modal={inline ? undefined : "true"}
        aria-labelledby="welcome-editor-title"
        onClick={inline ? undefined : (e) => e.stopPropagation()}
        onSubmit={handleSave}
      >
        <h3 id="welcome-editor-title">Chat welcome screen</h3>

        <div className="form-group">
          <label htmlFor="welcome-badge">Badge ({form.badge.length}/{WELCOME_LIMITS.badge})</label>
          <input id="welcome-badge" value={form.badge} onChange={setField("badge")} maxLength={WELCOME_LIMITS.badge} />
        </div>

        <div className="form-group">
          <label htmlFor="welcome-title">Title ({form.title.length}/{WELCOME_LIMITS.title})</label>
          <input id="welcome-title" value={form.title} onChange={setField("title")} maxLength={WELCOME_LIMITS.title} />
        </div>

        <div className="form-group">
          <label htmlFor="welcome-description">Description ({form.description.length}/{WELCOME_LIMITS.description})</label>
          <textarea
            id="welcome-description"
            rows={4}
            value={form.description}
            onChange={setField("description")}
            maxLength={WELCOME_LIMITS.description}
          />
        </div>

        <div className="form-group">
          <label>Suggested questions (max. {WELCOME_LIMITS.maxSuggestions})</label>
          {form.suggestions.map((s, idx) => (
            <div className="welcome-editor-row" key={idx}>
              <input
                aria-label={`Question ${idx + 1}`}
                value={s}
                maxLength={WELCOME_LIMITS.question}
                onChange={(e) => setSuggestion(idx, e.target.value)}
              />
              <button type="button" className="btn-secondary" onClick={() => removeSuggestion(idx)}>
                Remove
              </button>
            </div>
          ))}
          {form.suggestions.length < WELCOME_LIMITS.maxSuggestions && (
            <button type="button" className="btn-secondary" onClick={addSuggestion}>
              + Add question
            </button>
          )}
        </div>

        {error && <div className="alert alert-error">{error}</div>}

        <div className="welcome-editor-actions">
          {!inline && (
            <button type="button" className="btn-secondary" onClick={onClose} disabled={saving}>
              Cancel
            </button>
          )}
          <button type="submit" className="btn-primary" disabled={saving}>
            {saving ? "Saving..." : "Save"}
          </button>
        </div>
      </form>
  );

  if (inline) return formView;
  return (
    <div className="welcome-editor-backdrop" role="presentation" onClick={onClose}>
      {formView}
    </div>
  );
}
