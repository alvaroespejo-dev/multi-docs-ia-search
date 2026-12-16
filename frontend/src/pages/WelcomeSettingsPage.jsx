import { useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { getChatWelcome } from "../api";
import { useAuth } from "../context/AuthContext";
import ChatWelcomeEditor from "../components/ChatWelcomeEditor";

/** Admin-only page to edit the chat welcome screen (spec 002). */
export default function WelcomeSettingsPage() {
  const { user } = useAuth();
  const [config, setConfig] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [savedAt, setSavedAt] = useState(null);

  useEffect(() => {
    if (user?.role !== "admin") return;
    getChatWelcome()
      .then(setConfig)
      .catch((err) => {
        setLoadError(err.message);
        setConfig({ badge: "", title: "", description: "", suggestions: [] });
      });
  }, [user]);

  if (user && user.role !== "admin") return <Navigate to="/chat" replace />;
  if (!config) return <div className="welcome-settings-page"><p>Loading...</p></div>;

  return (
    <div className="welcome-settings-page">
      <h2>Settings: chat welcome screen</h2>
      <p className="welcome-settings-help">
        This text appears on the chat welcome screen when there are no messages. Changes show after reloading the chat.
      </p>
      {loadError && <div className="alert alert-error">Could not load the saved settings: {loadError}</div>}
      {savedAt && <div className="alert chat-alert">Saved. Reload the chat to see the change.</div>}
      <ChatWelcomeEditor
        key={String(savedAt ?? "initial")}
        inline
        initial={config}
        onSaved={(saved) => {
          setConfig(saved);
          setSavedAt(saved.updated_at ?? new Date().toISOString());
        }}
      />
    </div>
  );
}
