/**
 * API client for communicating with the RAG backend.
 * All requests go through this module for consistent auth header handling.
 */

const API = import.meta.env.VITE_API_URL ?? "/api";

/** Get the stored JWT token */
function getToken() {
  return localStorage.getItem("token");
}

/** Build headers with optional auth */
function headers(json = true) {
  const h = {};
  if (json) h["Content-Type"] = "application/json";
  const token = getToken();
  if (token) h["Authorization"] = `Bearer ${token}`;
  return h;
}

/** Handle response: parse JSON or throw with message */
async function handle(res) {
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const msg = data?.detail || `Request failed (${res.status})`;
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  return data;
}

// ---- Auth ----

export async function register(email, password) {
  const res = await fetch(`${API}/auth/register`, {
    method: "POST",
    headers: headers(),
    body: JSON.stringify({ email, password }),
  });
  return handle(res);
}

export async function login(email, password) {
  const form = new URLSearchParams();
  form.append("username", email);
  form.append("password", password);
  const res = await fetch(`${API}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: form,
  });
  return handle(res);
}

export async function getMe() {
  const res = await fetch(`${API}/auth/me`, { headers: headers() });
  return handle(res);
}

export async function listUsers() {
  const res = await fetch(`${API}/auth/users`, { headers: headers() });
  return handle(res);
}

// ---- Documents ----

export async function uploadDocuments(files) {
  const form = new FormData();
  for (const f of files) form.append("files", f);
  const res = await fetch(`${API}/documents`, {
    method: "POST",
    headers: { Authorization: `Bearer ${getToken()}` },
    body: form,
  });
  return handle(res);
}

export async function listDocuments() {
  const res = await fetch(`${API}/documents`, { headers: headers() });
  return handle(res);
}

export async function reindexDocument(docId) {
  const res = await fetch(`${API}/documents/${docId}/reindex`, {
    method: "POST",
    headers: headers(),
  });
  return handle(res);
}

export async function reindexAllDocuments(onlyStale = true) {
  const res = await fetch(`${API}/documents/reindex-all?only_stale=${onlyStale}`, {
    method: "POST",
    headers: headers(),
  });
  return handle(res);
}

export async function deleteDocument(docId) {
  const res = await fetch(`${API}/documents/${docId}`, {
    method: "DELETE",
    headers: headers(),
  });
  return handle(res);
}

// ---- Chat ----

export async function getChatModels() {
  const res = await fetch(`${API}/chat/models`, { headers: headers() });
  return handle(res);
}

export async function askQuestion(question, sessionId = null, provider = null, model = null) {
  const body = { question };
  if (sessionId) body.session_id = sessionId;
  if (provider) body.provider = provider;
  if (model) body.model = model;
  const res = await fetch(`${API}/chat/ask`, {
    method: "POST",
    headers: headers(),
    body: JSON.stringify(body),
  });
  return handle(res);
}

export async function listSessions() {
  const res = await fetch(`${API}/chat/sessions`, { headers: headers() });
  return handle(res);
}

export async function getSession(sessionId) {
  const res = await fetch(`${API}/chat/sessions/${sessionId}`, {
    headers: headers(),
  });
  return handle(res);
}

export async function deleteSession(sessionId) {
  const res = await fetch(`${API}/chat/sessions/${sessionId}`, {
    method: "DELETE",
    headers: headers(),
  });
  return handle(res);
}

export async function updateSessionTitle(sessionId, title) {
  const res = await fetch(`${API}/chat/sessions/${sessionId}`, {
    method: "PATCH",
    headers: headers(),
    body: JSON.stringify({ title }),
  });
  return handle(res);
}

// ---- Chat welcome screen (spec 002) ----

export async function getChatWelcome() {
  const res = await fetch(`${API}/settings/chat-welcome`, { headers: headers() });
  return handle(res);
}

export async function updateChatWelcome(body) {
  const res = await fetch(`${API}/settings/chat-welcome`, {
    method: "PUT",
    headers: headers(),
    body: JSON.stringify(body),
  });
  if (res.ok) return res.json();
  const data = await res.json().catch(() => null);
  let msg = `Request failed (${res.status})`;
  if (typeof data?.detail === "string") {
    msg = data.detail;
  } else if (Array.isArray(data?.detail)) {
    msg = data.detail
      .map((d) => `${String(d.loc?.[d.loc.length - 1] ?? "campo")}: ${d.msg}`)
      .join("; ");
  }
  const err = new Error(msg);
  err.status = res.status;
  throw err;
}

// ---- Usage and costs (spec 003) ----

export async function getUsageSummary({ from, to, groupBy = "model" } = {}) {
  const params = new URLSearchParams();
  if (from) params.set("from", from);
  if (to) params.set("to", to);
  params.set("group_by", groupBy);
  const res = await fetch(`${API}/usage/summary?${params.toString()}`, { headers: headers() });
  return handle(res);
}
