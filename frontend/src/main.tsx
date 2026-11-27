import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  CalendarDays,
  Check,
  CircleUserRound,
  LayoutDashboard,
  LogOut,
  Plus,
  Sparkles,
  X,
  Orbit,
  ArrowLeft,
  TrendingUp,
  MessageCircle,
  ChevronLeft,
  ChevronRight,
  LoaderCircle,
  Pencil,
  Moon,
  Sun,
  Quote,
  BookOpen,
  Send,
  Mic,
  MicOff,
} from "lucide-react";
import "./styles.css";
import "./insights.css";
import "./plans.css";
import "./ui-polish.css";

type Goal = {
  id: string | number;
  title: string;
  why?: string;
  category?: string;
  color: string;
  tasks: {
    id: string | number;
    title: string;
    est_minutes: number;
    status?: string;
  }[];
};
type Block = {
  id: string;
  task: string;
  task_title: string;
  goal_title: string;
  start_at: string;
  end_at: string;
  technique: string;
  reasons: { text: string }[];
  status: string;
};
type Dashboard = {
  greeting: string;
  coach_line: string;
  goals: Goal[];
  today: Block[];
  llm_mode: string;
};
type User = { first_name: string; email: string; onboarding_complete: boolean };
type Proposal = {
  id: string;
  kind: string;
  summary: string;
  payload: {
    goal_id?: string;
    details?: string;
    personalization?: string;
    action?: Record<string, any>;
    tasks?: { title: string; est_minutes: number; fit_reason?: string }[];
    blocks?: { start_at: string; end_at: string; technique: string }[];
  };
  status: string;
  llm_mode?: string;
};

function localDateKey(date: Date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

async function api(path: string, options: RequestInit = {}) {
  const method = (options.method ?? "GET").toUpperCase();
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  const bearerToken = localStorage.getItem("mindweave-bearer");
  if (bearerToken) headers.set("Authorization", `Bearer ${bearerToken}`);
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 20000);
  try {
    if (method !== "GET") {
      const csrf = await fetch("/api/v1/auth/csrf/", {
        credentials: "include",
        signal: controller.signal,
      });
      if (!csrf.ok)
        throw new Error(`Security token request failed (${csrf.status})`);
      const token = await csrf.json();
      headers.set("X-CSRFToken", token.csrfToken);
    }
    return await fetch(path, {
      ...options,
      headers,
      credentials: "include",
      signal: options.signal ?? controller.signal,
    });
  } finally {
    clearTimeout(timeout);
  }
}

function Auth({
  onLogin,
  theme,
  onToggleTheme,
}: {
  onLogin: (user: User, bearerToken: string) => void;
  theme: string;
  onToggleTheme: () => void;
}) {
  const [registering, setRegistering] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await api(
        registering ? "/api/v1/auth/register/" : "/api/v1/auth/login/",
        {
          method: "POST",
          body: JSON.stringify(
            registering
              ? { email: email.trim(), password, first_name: name.trim() }
              : { email: email.trim(), password },
          ),
        },
      );
      let data: any = {};
      try {
        data = await response.json();
      } catch {}
      if (!response.ok) {
        const fieldMessages = Object.entries(data)
          .filter(([key]) => key !== "error")
          .flatMap(([key, value]) =>
            Array.isArray(value)
              ? value.map((message) => `${key}: ${message}`)
              : typeof value === "string"
                ? [`${key}: ${value}`]
                : [],
          );
        const message =
          data.error?.message ??
          data.detail ??
          (response.status === 401
            ? "Email and password don’t match. Check them and try again."
            : fieldMessages.join(" · ") ||
              (response.status === 403
                ? "The security check failed. Refresh the page and try once more."
                : `The server returned an error (${response.status}). Check the backend terminal for details.`));
        setError(String(message));
        return;
      }
      if (!data.user) {
        setError(
          "The server signed in but returned an incomplete account response. Check the backend terminal.",
        );
        return;
      }
      if (typeof data.bearer_token !== "string" || !data.bearer_token) {
        setError("MindWeave signed in but did not return an authentication token. Please try again.");
        return;
      }
      onLogin(
        { ...data.user, onboarding_complete: data.onboarding_complete },
        data.bearer_token,
      );
    } catch {
      setError(
        "Could not reach MindWeave’s API. The service may be temporarily unavailable; please try again shortly.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function enterDemo(email: string) {
    setBusy(true);
    setError("");
    try {
      const response = await api("/api/v1/auth/login/", {
        method: "POST",
        body: JSON.stringify({ email, password: "demo-password-123" }),
      });
      const data = await response.json();
      if (!response.ok || !data.user) {
        setError(
          response.status === 503
            ? "MindWeave’s API is temporarily unavailable. Please try again shortly."
            : response.status === 403
              ? "The sign-in security check failed. Refresh the page and try again."
              : "Demo accounts are not available right now. Please try again later.",
        );
        return;
      }
      if (typeof data.bearer_token !== "string" || !data.bearer_token) {
        setError("The demo signed in but did not return an authentication token. Please try again.");
        return;
      }
      onLogin(
        { ...data.user, onboarding_complete: data.onboarding_complete },
        data.bearer_token,
      );
    } catch {
      setError(
        "Could not reach MindWeave’s API. The service may be temporarily unavailable; please try again shortly.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="auth-page">
      <button className="auth-theme-toggle" onClick={onToggleTheme}>
        {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
        <span>{theme === "dark" ? "Light" : "Dark"}</span>
      </button>
      <div className="auth-card">
        <div className="brand auth-brand">
          <img className="brand-mark" src="/mindweave-mark.svg" alt="" />
          <span>MindWeave</span>
        </div>
        <p className="eyebrow">
          {registering ? "BEGIN WITH YOUR MIND" : "WELCOME BACK"}
        </p>
        <h1>{registering ? "Meet your mind." : "Make today weave."}</h1>
        <p className="auth-copy">
          {registering
            ? "A calm planner that learns how you actually work."
            : "Your goals are waiting for one small start."}
        </p>
        <form onSubmit={submit}>
          {registering && (
            <label>
              Your name
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                placeholder="Ahmad"
              />
            </label>
          )}
          <label>
            Email
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              placeholder="you@example.com"
            />
          </label>
          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={10}
              placeholder="At least 10 characters"
            />
          </label>
          {error && <p className="form-error">{error}</p>}
          <button className="primary auth-submit" disabled={busy}>
            {busy ? "Opening…" : registering ? "Create my account" : "Sign in"}
          </button>
        </form>
        <button
          className="switch"
          onClick={() => {
            setRegistering(!registering);
            setError("");
          }}
        >
          {registering
            ? "Already have an account? Sign in"
            : "New here? Create an account"}
        </button>
        {!registering && (
          <div className="demo-entry">
            <span>Jump into the demo</span>
            <button
              type="button"
              disabled={busy}
              onClick={() => enterDemo("ahmad@demo.local")}
            >
              Explore as Ahmad{" "}
              <small>quiet, detail-led, and deeply focused alone</small>
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => enterDemo("hassan@demo.local")}
            >
              Explore as Hassan{" "}
              <small>extroverted, collaborative, and energised together</small>
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

function Onboarding({
  user,
  onComplete,
  theme,
  onToggleTheme,
}: {
  user: User;
  onComplete: () => void;
  theme: string;
  onToggleTheme: () => void;
}) {
  type Question = {
    id: string;
    group: string;
    text: string;
    options: { label: string; value: string | number }[];
  };
  const [questions, setQuestions] = useState<Question[]>([]);
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string | number>>({});
  const [error, setError] = useState("");
  const [loadError, setLoadError] = useState("");
  const [saving, setSaving] = useState(false);
  const editing = window.location.hash === "#reflect";
  useEffect(() => {
    Promise.all([
      api("/api/v1/onboarding/questions/").then(async (r) => {
        if (!r.ok) throw new Error(`Question service returned ${r.status}`);
        return r.json();
      }),
      editing
        ? api("/api/v1/profile/mind-map/").then(async (r) => {
            if (!r.ok) throw new Error(`Profile service returned ${r.status}`);
            return r.json();
          })
        : Promise.resolve(null),
    ])
      .then(([q, m]) => {
        setQuestions(q.questions ?? []);
        if (m?.answers) setAnswers(m.answers);
        if (!q.questions?.length)
          setLoadError("The server returned an empty question list.");
      })
      .catch((e) =>
        setLoadError(
          e.message ??
            "Could not load your questions. Check that the backend is running and migrations are applied.",
        ),
      );
  }, []);
  if (!questions.length)
    return (
      <div className="loading">
        {loadError ? (
          <>
            <p>{loadError}</p>
            <button
              className="primary"
              onClick={() => window.location.reload()}
            >
              Reload MindWeave
            </button>
          </>
        ) : (
          "Preparing your mind map…"
        )}
      </div>
    );
  const q = questions[step];
  const selected = answers[q.id];
  async function continueStep() {
    if (selected === undefined) return;
    if (step < questions.length - 1) {
      setStep(step + 1);
      setError("");
      return;
    }
    setSaving(true);
    try {
      const response = await api("/api/v1/onboarding/complete/", {
        method: "POST",
        body: JSON.stringify({
          answers,
          basics: {
            timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
          },
        }),
      });
      if (response.ok) onComplete();
      else {
        let body: any = {};
        try {
          body = await response.json();
        } catch {}
        setError(
          body.error?.message ??
            body.detail ??
            (response.status >= 500
              ? "The server could not save your profile. Apply database updates with `python manage.py migrate`, then retry."
              : `Could not save your answers (HTTP ${response.status}). Please review them and retry.`),
        );
      }
    } catch {
      setError(
        "Could not reach the server. Check that the backend is running, then retry.",
      );
    } finally {
      setSaving(false);
    }
  }
  return (
    <div className="onboarding">
      <button className="auth-theme-toggle" onClick={onToggleTheme}>
        {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
        <span>{theme === "dark" ? "Light" : "Dark"}</span>
      </button>
      <div className="onboarding-top">
        <div className="brand">
          <img className="brand-mark" src="/mindweave-mark.svg" alt="" />
          <span>MindWeave</span>
        </div>
        <span>
          {step + 1} / {questions.length}
        </span>
      </div>
      <div className="onboarding-body">
        <p className="eyebrow">
          {editing ? "REFRESH YOUR MAP · " : ""}
          {q.group.toUpperCase()} · FOR {user.first_name.toUpperCase()}
        </p>
        <h1>{q.text}</h1>
        <p className="auth-copy">
          Choose what feels closest lately. These are planning preferences and
          self-reflections, not fixed labels or a psychological assessment.
        </p>
        <div className="answer-grid">
          {q.options.map((option) => (
            <button
              className={`answer ${selected === option.value ? "selected" : ""}`}
              key={String(option.value)}
              onClick={() => setAnswers({ ...answers, [q.id]: option.value })}
            >
              {option.label}
              <span>{selected === option.value ? "✓" : "→"}</span>
            </button>
          ))}
        </div>
        {error && <p className="form-error">{error}</p>}
        <div className="onboard-controls">
          <button
            className="not-now"
            onClick={() => setStep(Math.max(0, step - 1))}
            disabled={step === 0}
          >
            <ArrowLeft size={15} /> Back
          </button>
          <button
            className="primary"
            onClick={continueStep}
            disabled={selected === undefined || saving}
          >
            {saving
              ? "Saving your map…"
              : step === questions.length - 1
                ? "Reveal my Mind Map"
                : "Continue"}
            <span>→</span>
          </button>
        </div>
        <div className="onboarding-bar">
          <span
            style={{ width: `${((step + 1) / questions.length) * 100}%` }}
          />
        </div>
        <p className="question-foot">
          Your answers can change. You remain in control of what MindWeave
          learns.
        </p>
      </div>
    </div>
  );
}

function GoalModal({
  onClose,
  onCreated,
}: {
  onClose: () => void;
  onCreated: (goal: Goal) => void;
}) {
  const [title, setTitle] = useState("");
  const [why, setWhy] = useState("");
  const [category, setCategory] = useState("personal");
  const [busy, setBusy] = useState(false);
  const [voiceBusy, setVoiceBusy] = useState(false);
  const [recording, setRecording] = useState(false);
  const [error, setError] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const timer = useRef<number | undefined>(undefined);
  useEffect(
    () => () => {
      if (timer.current) window.clearTimeout(timer.current);
      recorder.current?.stream.getTracks().forEach((track) => track.stop());
    },
    [],
  );
  async function startRecording() {
    setError("");
    try {
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder)
        throw new Error(
          "Voice recording is not supported here. Please type your goal.",
        );
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const options = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? { mimeType: "audio/webm;codecs=opus" }
        : undefined;
      const instance = new MediaRecorder(stream, options);
      recorder.current = instance;
      chunks.current = [];
      instance.ondataavailable = (e) => {
        if (e.data.size) chunks.current.push(e.data);
      };
      instance.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        setRecording(false);
        const blob = new Blob(chunks.current, {
          type: instance.mimeType || "audio/webm",
        });
        if (blob.size > 1400000) {
          setError(
            "Voice note too large. Keep it under 90 seconds and try again.",
          );
          return;
        }
        setVoiceBusy(true);
        try {
          const encoded = await new Promise<string>((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () =>
              resolve(String(reader.result).split(",")[1] || "");
            reader.onerror = () =>
              reject(new Error("Could not read the audio."));
            reader.readAsDataURL(blob);
          });
          const response = await api("/api/v1/goals/interpret-voice/", {
            method: "POST",
            body: JSON.stringify({
              audio: encoded,
              mime_type: instance.mimeType.split(";")[0] || "audio/webm",
            }),
          });
          const result = await response.json();
          if (!response.ok)
            throw new Error(
              result.error?.message ||
                "Google could not understand that voice note.",
            );
          setTitle(result.title);
          setWhy(result.details);
          setCategory(result.category);
        } catch (e) {
          setError(
            e instanceof Error
              ? e.message
              : "Could not interpret the recording.",
          );
        } finally {
          setVoiceBusy(false);
        }
      };
      instance.start();
      setRecording(true);
      timer.current = window.setTimeout(() => {
        if (instance.state === "recording") instance.stop();
      }, 90000);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Microphone access failed.");
    }
  }
  function stopRecording() {
    if (timer.current) window.clearTimeout(timer.current);
    if (recorder.current?.state === "recording") recorder.current.stop();
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const r = await api("/api/v1/goals/", {
        method: "POST",
        body: JSON.stringify({
          title,
          why,
          category,
          horizon: "month",
          color: "teal",
          priority: 3,
        }),
      });
      const data = await r.json();
      if (!r.ok) {
        setError(data.error?.message || "Could not create that goal.");
        return;
      }
      onCreated(data);
    } catch {
      setError("Could not reach MindWeave. Check your connection and retry.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="modal-backdrop">
      <div className="modal">
        <button className="close" onClick={onClose}>
          <X size={18} />
        </button>
        <p className="eyebrow">NEW THREAD</p>
        <h2>What matters right now?</h2>
        <p className="modal-copy">
          Type it or tell MindWeave out loud. Google AI can pick out the goal
          and keep the situation details you share.
        </p>
        <button
          type="button"
          className={"voice-goal " + (recording ? "recording" : "")}
          onClick={recording ? stopRecording : startRecording}
          disabled={busy || voiceBusy}
        >
          {voiceBusy ? (
            <>
              <LoaderCircle className="spin" size={18} /> Google is
              understanding your note…
            </>
          ) : recording ? (
            <>
              <MicOff size={18} /> Stop recording · up to 90 seconds
            </>
          ) : (
            <>
              <Mic size={18} /> Speak goal and situation
            </>
          )}
        </button>
        {recording && (
          <div className="recording-meter">
            <i />
          </div>
        )}
        <form onSubmit={submit}>
          <label>
            Goal
            <input
              autoFocus
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
              maxLength={120}
              placeholder="e.g. Prepare for my biology exam"
            />
          </label>
          <label>
            Details{" "}
            <span className="optional">
              Your situation, constraints, deadlines, and available time
            </span>
            <textarea
              value={why}
              onChange={(e) => setWhy(e.target.value)}
              maxLength={3000}
              placeholder="Tell MindWeave what your situation is like and how much time you realistically have…"
            />
          </label>
          <label>
            Topic
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="personal">Personal</option>
              <option value="educational">Education</option>
              <option value="career">Career</option>
              <option value="health">Health</option>
            </select>
          </label>
          <p className="provider-notice compact">
            Voice notes go to Google Vertex AI for transcription and goal
            extraction. Audio is not saved. Review and edit the extracted title
            and details before drafting. Goal details and relevant Mind profile
            signals also go to Google AI to create your plan.
          </p>
          {error && <p className="form-error">{error}</p>}
          <button
            className="primary auth-submit"
            disabled={busy || recording || voiceBusy || !title.trim()}
          >
            {busy ? (
              <>
                <LoaderCircle className="spin" size={16} /> Creating thread…
              </>
            ) : (
              "Draft my plan"
            )}
          </button>
        </form>
      </div>
    </div>
  );
}

function CheckInModal({
  block,
  onClose,
  onSave,
}: {
  block: Block;
  onClose: () => void;
  onSave: (values: {
    outcome: string;
    blocker: string;
    energy: number;
    temporary_pattern: boolean;
  }) => Promise<void>;
}) {
  const [outcome, setOutcome] = useState("done");
  const [blocker, setBlocker] = useState("");
  const [energy, setEnergy] = useState(3);
  const [temporary, setTemporary] = useState(false);
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    await onSave({ outcome, blocker, energy, temporary_pattern: temporary });
    setBusy(false);
  }
  return (
    <div className="modal-backdrop">
      <form className="modal checkin-modal" onSubmit={submit}>
        <button type="button" className="close" onClick={onClose}>
          <X size={18} />
        </button>
        <p className="eyebrow">SESSION REFLECTION</p>
        <h2>{block.task_title}</h2>
        <p className="modal-copy">
          This helps MindWeave shape a better next plan. Your check-in is
          private to your account.
        </p>
        <label className="temporary-toggle">
          <input
            type="checkbox"
            checked={temporary}
            onChange={(e) => setTemporary(e.target.checked)}
          />
          This week is unusual; don’t use this check-in to learn a lasting
          pattern.
        </label>
        <label>
          How did it go?
          <select value={outcome} onChange={(e) => setOutcome(e.target.value)}>
            <option value="done">Completed</option>
            <option value="partial">Made some progress</option>
            <option value="skipped">Didn’t happen</option>
          </select>
        </label>
        <label>
          What got in the way? <span className="optional">Optional</span>
          <select value={blocker} onChange={(e) => setBlocker(e.target.value)}>
            <option value="">Nothing specific / skip</option>
            <option value="overwhelmed">It felt overwhelming</option>
            <option value="unclear">I wasn’t sure what to do</option>
            <option value="distracted">Distractions</option>
            <option value="tired">Low energy</option>
            <option value="interrupted">Something interrupted me</option>
            <option value="perfectionism">I got stuck making it perfect</option>
            <option value="bored">It was hard to stay interested</option>
            <option value="too_hard">I need to learn something first</option>
          </select>
        </label>
        <label>
          Energy during the session{" "}
          <span className="optional">1 low · 5 high</span>
          <div className="energy-picks">
            {[1, 2, 3, 4, 5].map((n) => (
              <button
                type="button"
                className={energy === n ? "selected" : ""}
                key={n}
                onClick={() => setEnergy(n)}
              >
                {n}
              </button>
            ))}
          </div>
        </label>
        <button className="primary auth-submit" disabled={busy}>
          {busy ? "Saving reflection…" : "Save check-in"}
        </button>
      </form>
    </div>
  );
}

function ProposalCard({
  proposal,
  onAccept,
  onReject,
  onRefine,
  busy,
  error,
}: {
  proposal: Proposal;
  onAccept: () => void;
  onReject: () => void;
  onRefine?: (details: string) => Promise<void>;
  busy: boolean;
  error?: string;
}) {
  const [editing, setEditing] = useState(false);
  const [details, setDetails] = useState(proposal.payload.details ?? "");
  const [editError, setEditError] = useState("");
  useEffect(() => {
    setEditing(false);
    setDetails(proposal.payload.details ?? "");
    setEditError("");
  }, [proposal.id]);
  const tasks = proposal.payload.tasks ?? [];
  const blocks = proposal.payload.blocks ?? [];
  const source =
    proposal.llm_mode === "vertex"
      ? "VERTEX AI DRAFT · LOCALLY VALIDATED"
      : proposal.llm_mode === "vertex-fallback"
        ? "OFFLINE FALLBACK · LOCALLY VALIDATED"
        : "RULE-BASED ACTION · APPROVAL REQUIRED";
  async function refine() {
    if (!onRefine) return;
    setEditError("");
    try {
      await onRefine(details);
      setEditing(false);
    } catch (e) {
      setEditError(
        e instanceof Error ? e.message : "Could not regenerate this plan.",
      );
    }
  }
  const scheduleOnly = proposal.kind === "schedule";
  return (
    <div className="proposal proposal-enter">
      <div className="proposal-top">
        <div className="agent-icon">
          <Sparkles size={17} />
        </div>
        <div>
          <p className="eyebrow">{source}</p>
          <h3>{proposal.summary}</h3>
        </div>
      </div>
      {proposal.payload.personalization && (
        <div className="personalization-note">
          <b>Shaped using your Mind profile</b>
          <span>{proposal.payload.personalization}</span>
          <small>
            These are planning preferences and observed patterns, not a
            diagnosis.
          </small>
        </div>
      )}
      <div className="agent-steps">
        <span>✓ Your account data stays scoped</span>
        <span>✓ Times and actions checked locally</span>
        <span>✓ Nothing applies without approval</span>
      </div>
      {tasks.length > 0 && (
        <div className="proposal-list">
          {tasks.map((task, i) => (
            <div className="proposal-task" key={i}>
              <span>{i + 1}</span>
              <div>
                <b>{task.title}</b>
                {task.fit_reason && <p>{task.fit_reason}</p>}
              </div>
              <small>{task.est_minutes} min</small>
            </div>
          ))}
        </div>
      )}
      {blocks.length > 0 && (
        <div className="proposal-list">
          {blocks.slice(0, 5).map((block, i) => (
            <div key={i}>
              <span>◷</span>
              {new Date(block.start_at).toLocaleString([], {
                weekday: "short",
                month: "short",
                day: "numeric",
                hour: "numeric",
                minute: "2-digit",
              })}
              <small>{block.technique.replace("_", " ")}</small>
            </div>
          ))}
        </div>
      )}
      {editing && (
        <div className="refine-plan">
          <label>
            {scheduleOnly
              ? "What time changes do you want?"
              : "What should MindWeave change in this draft?"}
            <textarea
              autoFocus
              value={details}
              onChange={(e) => setDetails(e.target.value)}
              maxLength={1000}
              placeholder={
                scheduleOnly
                  ? "For example: Move these sessions after 5 PM, keep Friday free, and schedule the longest one on Saturday morning."
                  : "For example: I only have 20 minutes on weekdays; start with the smallest concrete step and leave weekends free."
              }
            />
          </label>
          <p className="provider-notice compact">
            {scheduleOnly
              ? "Google AI will adjust only session times. It will keep each task and session length; review the replacement schedule before applying it."
              : "This instruction and your Mind profile will be sent to Google Cloud to create a replacement draft."}
          </p>
          {editError && <p className="form-error">{editError}</p>}
          <div className="proposal-actions">
            <button className="not-now" onClick={() => setEditing(false)}>
              Cancel
            </button>
            <button className="primary" onClick={refine} disabled={busy}>
              {busy ? (
                <>
                  <LoaderCircle className="spin" size={16} /> Refining…
                </>
              ) : scheduleOnly ? (
                "Adjust schedule"
              ) : (
                "Regenerate draft"
              )}
            </button>
          </div>
        </div>
      )}
      {error && <p className="form-error">{error}</p>}
      {!editing && (
        <>
          <p className="approval-note">
            {scheduleOnly
              ? "Review the session times. No changes apply until you approve."
              : "Review each step and the reason it fits. Nothing is added until you approve."}
          </p>
          <div className="proposal-actions">
            {onRefine && (
              <button
                className="edit-proposal"
                onClick={() => setEditing(true)}
                disabled={busy}
              >
                <Pencil size={15} /> Edit prompt
              </button>
            )}
            <button className="not-now" onClick={onReject} disabled={busy}>
              Not now
            </button>
            <button className="primary" onClick={onAccept} disabled={busy}>
              {busy ? (
                <>
                  <LoaderCircle className="spin" size={16} /> Applying…
                </>
              ) : (
                "Approve plan"
              )}
            </button>
          </div>
        </>
      )}
    </div>
  );
}

function Lens({ data }: { data: Dashboard }) {
  const [comparison, setComparison] = useState<any>(null);
  const goal = data.goals[0];
  useEffect(() => {
    if (goal)
      api("/api/v1/lens/compare/", {
        method: "POST",
        body: JSON.stringify({ goal_id: goal.id }),
      })
        .then((r) => (r.ok ? r.json() : null))
        .then(setComparison);
  }, [goal?.id]);
  return (
    <main>
      <a className="back-link" href="#">
        ← Back to Today
      </a>
      <p className="eyebrow lens-kicker">
        PERSONA LENS · SAME GOAL, DIFFERENT MIND
      </p>
      <h1>One goal. Two weeks.</h1>
      <p className="lens-intro">
        The schedule changes because the person changes. This is the part
        ordinary planners miss.
      </p>
      {goal && comparison ? (
        <>
          <div className="lens-columns">
            <div className="lens-card yours">
              <p className="eyebrow">{comparison.left.label}</p>
              <h2>{comparison.left.params.technique.replace("_", " ")}</h2>
              <p>
                {comparison.left.params.focus_minutes}-minute focus rhythm ·{" "}
                {comparison.left.params.chronotype}
              </p>
              <div className="lens-week">
                {comparison.left.blocks.slice(0, 6).map((b: any, i: number) => (
                  <div key={i}>
                    <b>
                      {new Date(b.start_at).toLocaleTimeString([], {
                        hour: "numeric",
                        minute: "2-digit",
                      })}
                    </b>
                    {b.task}
                  </div>
                ))}
              </div>
            </div>
            <div className="lens-card hamza">
              <p className="eyebrow">{comparison.right.label}</p>
              <h2>{comparison.right.params.technique.replace("_", " ")}</h2>
              <p>
                {comparison.right.params.focus_minutes}-minute focus rhythm ·{" "}
                {comparison.right.params.chronotype}
              </p>
              <div className="lens-week">
                {comparison.right.blocks
                  .slice(0, 6)
                  .map((b: any, i: number) => (
                    <div key={i}>
                      <b>
                        {new Date(b.start_at).toLocaleTimeString([], {
                          hour: "numeric",
                          minute: "2-digit",
                        })}
                      </b>
                      {b.task}
                    </div>
                  ))}
              </div>
            </div>
          </div>
          <div className="differences">
            <p className="eyebrow">WHAT CHANGES</p>
            {comparison.differences.map((d: any) => (
              <span key={d.key}>
                <b>{d.key.replace("_", " ")}</b>
                {String(d.left).replace("_", " ")} →{" "}
                {String(d.right).replace("_", " ")}
              </span>
            ))}
          </div>
        </>
      ) : (
        <div className="empty">
          <Sparkles size={22} />
          <p>Create a goal first to compare two minds.</p>
        </div>
      )}
    </main>
  );
}

function CalendarView() {
  const [month, setMonth] = useState(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });
  const [blocks, setBlocks] = useState<Block[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(() => localDateKey(new Date()));
  const [retry, setRetry] = useState(0);
  const year = month.getFullYear();
  const monthIndex = month.getMonth();
  const monthKey = `${year}-${String(monthIndex + 1).padStart(2, "0")}`;
  useEffect(() => {
    let live = true;
    setLoading(true);
    setError("");
    api(`/api/v1/blocks/?month=${monthKey}`)
      .then(async (response) => {
        if (!response.ok)
          throw new Error(
            `Could not load this month (HTTP ${response.status}).`,
          );
        return response.json();
      })
      .then((rows) => {
        if (live) setBlocks(rows);
      })
      .catch((e) => {
        if (live) setError(e.message || "Could not load calendar sessions.");
      })
      .finally(() => {
        if (live) setLoading(false);
      });
    return () => {
      live = false;
    };
  }, [monthKey, retry]);
  const dateKey = (date: Date) =>
    `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
  const eventsByDay = new Map<string, Block[]>();
  blocks.forEach((block) => {
    const key = dateKey(new Date(block.start_at));
    eventsByDay.set(key, [...(eventsByDay.get(key) ?? []), block]);
  });
  const offset = new Date(year, monthIndex, 1).getDay();
  const daysInMonth = new Date(year, monthIndex + 1, 0).getDate();
  const cellCount = Math.ceil((offset + daysInMonth) / 7) * 7;
  const cells = Array.from({ length: cellCount }, (_, index) => {
    const day = index - offset + 1;
    return day > 0 && day <= daysInMonth
      ? new Date(year, monthIndex, day)
      : null;
  });
  const taskColor = (taskId: string) => {
    let hash = 0;
    for (let i = 0; i < taskId.length; i++)
      hash = (hash * 31 + taskId.charCodeAt(i)) | 0;
    return `task-color-${Math.abs(hash) % 8}`;
  };
  const selectedEvents = eventsByDay.get(selected) ?? [];
  function changeMonth(delta: number) {
    const next = new Date(year, monthIndex + delta, 1);
    setMonth(next);
    setSelected(dateKey(next));
  }
  const todayKey = dateKey(new Date());
  return (
    <main className="calendar-page">
      <a className="back-link" href="#">
        ← Back to Today
      </a>
      <p className="eyebrow">CALENDAR · YOUR SESSIONS</p>
      <h1>Your month, at a glance.</h1>
      <p className="lens-intro">
        Each task keeps its own color. Select a day to see the full session
        list.
      </p>
      <section className="month-calendar" aria-label="Monthly calendar">
        <div className="month-toolbar">
          <div>
            <h2>
              {month.toLocaleDateString([], { month: "long", year: "numeric" })}
            </h2>
            <span>
              {blocks.length} {blocks.length === 1 ? "session" : "sessions"}{" "}
              this month
            </span>
          </div>
          <div className="month-controls">
            <button onClick={() => changeMonth(-1)} aria-label="Previous month">
              <ChevronLeft size={19} />
            </button>
            <button
              className="today-button"
              onClick={() => {
                const now = new Date();
                setMonth(new Date(now.getFullYear(), now.getMonth(), 1));
                setSelected(dateKey(now));
              }}
            >
              Today
            </button>
            <button onClick={() => changeMonth(1)} aria-label="Next month">
              <ChevronRight size={19} />
            </button>
          </div>
        </div>
        <div className="month-grid weekday-row">
          {"Sun Mon Tue Wed Thu Fri Sat".split(" ").map((day) => (
            <div key={day}>{day}</div>
          ))}
        </div>
        <div className="month-grid day-grid">
          {cells.map((date, index) => {
            if (!date)
              return (
                <div className="day-cell outside" key={`empty-${index}`} />
              );
            const key = dateKey(date);
            const events = eventsByDay.get(key) ?? [];
            const uniqueEvents = events.slice(0, 3);
            return (
              <button
                className={`day-cell${selected === key ? " selected" : ""}${todayKey === key ? " is-today" : ""}`}
                key={key}
                onClick={() => setSelected(key)}
                aria-label={`${date.toLocaleDateString([], { month: "long", day: "numeric" })}, ${events.length} sessions`}
                aria-pressed={selected === key}
              >
                <span className="day-number">{date.getDate()}</span>
                {events.length > 0 && (
                  <span className="day-events">
                    {uniqueEvents.map((block) => (
                      <span
                        className={`day-event ${taskColor(block.task)}`}
                        key={block.id}
                      >
                        <i />
                        {block.task_title}
                      </span>
                    ))}
                    {events.length > 3 && (
                      <small>+{events.length - 3} more</small>
                    )}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </section>
      <section className="selected-day">
        <div className="selected-day-heading">
          <div>
            <p className="eyebrow">DAY PLAN</p>
            <h2>
              {new Date(`${selected}T12:00:00`).toLocaleDateString([], {
                weekday: "long",
                month: "long",
                day: "numeric",
              })}
            </h2>
          </div>
          <span>
            {selectedEvents.length}{" "}
            {selectedEvents.length === 1 ? "session" : "sessions"}
          </span>
        </div>
        {loading ? (
          <div className="calendar-empty">
            <CalendarDays size={20} />
            <p>Loading this month…</p>
          </div>
        ) : error ? (
          <div className="calendar-empty calendar-error">
            <p>{error}</p>
            <button
              className="not-now"
              onClick={() => setRetry((value) => value + 1)}
            >
              Try again
            </button>
          </div>
        ) : selectedEvents.length ? (
          <div className="calendar-list">
            {selectedEvents.map((block) => (
              <article
                className={`calendar-row ${taskColor(block.task)}`}
                key={block.id}
              >
                <b>
                  {new Date(block.start_at).toLocaleTimeString([], {
                    hour: "numeric",
                    minute: "2-digit",
                  })}
                </b>
                <span>
                  <strong>{block.task_title}</strong>
                  <small>{block.goal_title}</small>
                </span>
                <small className="calendar-technique">
                  {block.technique.replace(/_/g, " ")}
                </small>
                <span className={`event-mark ${taskColor(block.task)}`} />
              </article>
            ))}
          </div>
        ) : (
          <div className="calendar-empty">
            <CalendarDays size={20} />
            <p>No sessions planned for this day.</p>
            <a href="#">Back to Today</a>
          </div>
        )}
      </section>
    </main>
  );
}

function CoachPage() {
  const [messages, setMessages] = useState<{ role: string; text: string }[]>(
    [],
  );
  const [text, setText] = useState("");
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState("offline");
  const [error, setError] = useState("");
  const messagesRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    api("/api/v1/coach/messages/")
      .then(async (r) => {
        if (!r.ok) throw new Error("Coach history could not load.");
        return r.json();
      })
      .then((d) => {
        setMessages(d.messages ?? []);
        setMode(d.llm_mode ?? "offline");
      })
      .catch(() => setError("Could not load the coach. Refresh and retry."));
  }, []);
  useEffect(() => {
    messagesRef.current?.scrollTo({
      top: messagesRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, busy, proposal]);
  async function send(e: React.FormEvent) {
    e.preventDefault();
    if (!text.trim() || busy) return;
    const value = text.trim();
    setText("");
    setError("");
    setMessages((m) => [...m, { role: "user", text: value }]);
    setBusy(true);
    try {
      const r = await api("/api/v1/coach/messages/", {
        method: "POST",
        body: JSON.stringify({ message: value }),
      });
      const d = await r.json();
      if (!r.ok)
        throw new Error(d.error?.message ?? "The coach could not respond.");
      if (d.reply)
        setMessages((m) => [...m, { role: "coach", text: d.reply.text }]);
      if (d.proposal) setProposal(d.proposal);
      setMode(d.llm_mode ?? "offline");
    } catch (e) {
      setError(e instanceof Error ? e.message : "The coach could not respond.");
    } finally {
      setBusy(false);
    }
  }
  async function accept() {
    if (!proposal) return;
    setBusy(true);
    try {
      const r = await api("/api/v1/proposals/" + proposal.id + "/accept/", {
        method: "POST",
      });
      if (!r.ok) {
        const d = await r.json();
        throw new Error(d.error?.message ?? "Could not apply this proposal.");
      }
      setProposal(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not apply proposal.");
    } finally {
      setBusy(false);
    }
  }
  const aiLabel =
    mode === "vertex"
      ? "Google AI"
      : mode === "vertex-fallback"
        ? "Offline backup"
        : "Offline agent";
  const privacyNote =
    mode === "vertex"
      ? "Your message, recent chat, profile preferences, scenario reflections, and non-temporary check-in patterns are sent to Google Cloud for a tailored reply. Your name, email, and schedule are not included."
      : mode === "vertex-fallback"
        ? "Vertex was attempted before the offline coach replied; your message and relevant profile context may have reached Google Cloud."
        : "Offline mode is active; replies are generated locally.";
  return (
    <main className="coach-main">
      <div className="coach-heading">
        <div>
          <p className="eyebrow">COACH · {aiLabel}</p>
          <h1>Talk it through.</h1>
        </div>
        <details className="coach-privacy">
          <summary>Privacy</summary>
          <p>{privacyNote}</p>
        </details>
      </div>
      <div className="chat-page coach-chat">
        <div className="coach-messages" ref={messagesRef}>
          {messages.length === 0 && (
            <div className="chat-empty">
              <Sparkles size={22} />
              <p>What’s taking up your mind today?</p>
              <small>
                Ask about relationships, stress, decisions, motivation, or
                anything else.
              </small>
            </div>
          )}
          {messages.map((m, i) => (
            <div className={"message " + m.role} key={i}>
              {m.text}
            </div>
          ))}
          {busy && (
            <div className="message coach typing">
              <LoaderCircle className="spin" size={17} /> Thinking through your
              context…
            </div>
          )}
          {proposal && (
            <ProposalCard
              proposal={proposal}
              onAccept={accept}
              onReject={() => setProposal(null)}
              busy={busy}
            />
          )}
          {error && <p className="form-error">{error}</p>}
        </div>
        <form className="chat-form coach-composer" onSubmit={send}>
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Ask about anything on your mind…"
            maxLength={2000}
            disabled={busy}
          />
          <button className="primary" disabled={busy || !text.trim()}>
            {busy ? (
              <>
                <LoaderCircle className="spin" size={16} /> Thinking…
              </>
            ) : (
              "Send"
            )}
          </button>
        </form>
      </div>
    </main>
  );
}

const HISTORIC_QUOTES = [
  {
    quote:
      "Nothing will stand in the way of acting justly and soberly and considerately.",
    author: "Marcus Aurelius",
    fit: (p: any) => p.structure * 0.6 + p.focus_minutes,
  },
  {
    quote: "If there is no struggle, there is no progress.",
    author: "Frederick Douglass",
    fit: (p: any) => p.start_friction + (p.motivation === "progress" ? 40 : 0),
  },
  {
    quote: "Alone we can do so little; together we can do so much.",
    author: "Helen Keller",
    fit: (p: any) => p.social_energy + p.decision_style * 0.2,
  },
  {
    quote: "The only thing we have to fear is fear itself.",
    author: "Franklin D. Roosevelt",
    fit: (p: any) => p.stress_sensitivity + p.start_friction * 0.2,
  },
];
function DailyQuoteCarousel() {
  const [profile, setProfile] = useState<any>(null);
  const [today] = useState(() => localDateKey(new Date()));
  const [index, setIndex] = useState(0);
  useEffect(() => {
    api("/api/v1/profile/")
      .then((r) => (r.ok ? r.json() : null))
      .then(setProfile);
  }, []);
  const quotes = profile
    ? [...HISTORIC_QUOTES].sort((a, b) => b.fit(profile) - a.fit(profile))
    : [];
  const rotation = quotes.length
    ? Math.floor(new Date(today + "T12:00:00").getTime() / 86400000) %
      quotes.length
    : 0;
  const dailyQuotes = quotes.length
    ? [...quotes.slice(rotation), ...quotes.slice(0, rotation)]
    : [];
  useEffect(() => setIndex(0), [today]);
  if (!profile)
    return (
      <section className="quote-loading">
        <LoaderCircle className="spin" size={18} /> Finding a thought that fits…
      </section>
    );
  const selected = dailyQuotes[index % dailyQuotes.length];
  return (
    <section className="daily-quote">
      <div className="daily-quote-label">
        <span className="quote-icon">
          <Quote size={20} />
        </span>
        <p className="eyebrow">A WORD FOR YOUR WAY OF THINKING</p>
      </div>
      <div className="quote-body">
        <div className="quote-copy">
          <blockquote>“{selected.quote}”</blockquote>
          <div className="quote-attribution">
            <strong>{selected.author}</strong>
          </div>
        </div>
        <div className="quote-controls">
          <button
            onClick={() =>
              setIndex((index + dailyQuotes.length - 1) % dailyQuotes.length)
            }
            aria-label="Previous quote"
          >
            <ChevronLeft size={20} />
          </button>
          <span>
            {index + 1} / {dailyQuotes.length}
          </span>
          <button
            onClick={() => setIndex((index + 1) % dailyQuotes.length)}
            aria-label="Next quote"
          >
            <ChevronRight size={20} />
          </button>
        </div>
      </div>
    </section>
  );
}

const scenarioModules = [
  {
    id: "day",
    title: "Everyday situations",
    description: "Existing quick scenarios.",
    research: "Planning choices",
  },
  {
    id: "values",
    title: "Goals that feel like yours",
    description: "Meaning and motivation.",
    research: "Goal alignment",
  },
  {
    id: "starting",
    title: "Starting and getting unstuck",
    description: "How you begin difficult work.",
    research: "Action planning",
  },
  {
    id: "habits",
    title: "Habits and surroundings",
    description: "Cues and context.",
    research: "Cues & context",
  },
  {
    id: "energy",
    title: "Time, energy, and boundaries",
    description: "Capacity and recovery.",
    research: "Time management",
  },
  {
    id: "learning",
    title: "Learning and support",
    description: "Feedback and decisions.",
    research: "Support",
  },
];
const scenarioQuestions = [
  {
    id: "unexpected_time",
    module: "day",
    question:
      "You unexpectedly get 30 free minutes. What do you usually do first?",
    options: [
      "Start the most urgent task",
      "Choose a small task I can finish",
      "Pause and decide what matters",
    ],
  },
  {
    id: "unclear_task",
    module: "day",
    question:
      "A task is important, but the instructions are vague. Your first move?",
    options: [
      "Ask someone for an example",
      "Research until I understand",
      "Write what I know and clarify the gaps",
    ],
  },
  {
    id: "interruption",
    module: "day",
    question:
      "You’re interrupted halfway through focused work. What helps you return?",
    options: [
      "Leave an exact resume note",
      "Take a short reset",
      "Finish the interruption, then switch back",
    ],
  },
  {
    id: "low_energy",
    module: "day",
    question:
      "Your energy is lower than expected, but something still needs doing.",
    options: [
      "Make the task smaller",
      "Move it to a better time",
      "Choose a lighter related task",
    ],
  },
  {
    id: "feedback",
    module: "day",
    question: "Feedback feels hard to act on. What would help most?",
    options: [
      "A concrete example",
      "One clear priority",
      "A little space to think",
    ],
  },
  {
    id: "goal_reason",
    module: "values",
    question: "Which reason most often keeps a goal meaningful?",
    options: [
      "It matters personally",
      "It helps someone I care about",
      "It opens a future opportunity",
      "I’m still finding the reason",
    ],
  },
  {
    id: "goal_choice",
    module: "values",
    question: "A goal starts feeling obligatory. What helps you reconnect?",
    options: [
      "Choose the part that matters",
      "Change the goal",
      "Talk it through",
      "Pause it honestly",
    ],
  },
  {
    id: "progress_signal",
    module: "values",
    question: "What makes progress feel real?",
    options: [
      "A finished piece",
      "A skill I can use",
      "A routine I kept",
      "A positive effect on someone",
    ],
  },
  {
    id: "goal_conflict",
    module: "values",
    question: "Two goals matter, but you cannot give both full attention.",
    options: [
      "Choose one and name why",
      "Give each a small step",
      "Renegotiate a commitment",
      "Wait for priorities to clarify",
    ],
  },
  {
    id: "success_definition",
    module: "values",
    question: "What helps you decide what good enough means?",
    options: [
      "Clear requirements",
      "A strong example",
      "My own quality bar",
      "Feedback early",
    ],
  },
  {
    id: "first_step",
    module: "starting",
    question: "What usually makes starting easier?",
    options: [
      "A two-minute action",
      "A specific time and place",
      "Someone starting alongside me",
      "Breaking it into visible steps",
    ],
  },
  {
    id: "if_then",
    module: "starting",
    question: "What backup works when the usual obstacle appears?",
    options: [
      "If time is short, do one tiny step",
      "If interrupted, leave a resume note",
      "If stuck, ask one question",
      "Decide in the moment",
    ],
  },
  {
    id: "uncertainty",
    module: "starting",
    question: "You are unsure how to do the next step. What helps?",
    options: [
      "Find a worked example",
      "Try a rough version",
      "Ask for clarification",
      "List what I know and need",
    ],
  },
  {
    id: "overwhelm",
    module: "starting",
    question: "A project feels huge. What helps you act this week?",
    options: [
      "Choose a checkpoint",
      "Define the smallest deliverable",
      "Work backward",
      "Talk through the scope",
    ],
  },
  {
    id: "perfection",
    module: "starting",
    question: "What helps you stop polishing work that is good enough?",
    options: [
      "Use a checklist",
      "Set a stop time",
      "Get a second opinion",
      "Improve after a first submission",
    ],
  },
  {
    id: "routine_cue",
    module: "habits",
    question: "Which cue would naturally remind you to begin?",
    options: [
      "After a regular event",
      "At a clock time",
      "When I arrive somewhere",
      "A person or device reminder",
    ],
  },
  {
    id: "environment",
    module: "habits",
    question: "Which surroundings change helps focus most?",
    options: [
      "Reduce noise or clutter",
      "Prepare materials early",
      "Work near someone focused",
      "Change location",
    ],
  },
  {
    id: "routine_miss",
    module: "habits",
    question: "You miss a routine day. What helps you restart?",
    options: [
      "One small step",
      "Resume tomorrow",
      "Change the routine",
      "Ask for encouragement",
    ],
  },
  {
    id: "interruption_plan",
    module: "habits",
    question: "What helps you recover after a planned interruption?",
    options: [
      "Leave a resume note",
      "Set a restart alarm",
      "Keep the next step visible",
      "Accept a reset",
    ],
  },
  {
    id: "place_trigger",
    module: "habits",
    question: "Which place makes starting easiest?",
    options: [
      "A quiet desk",
      "A familiar shared space",
      "A library or workspace",
      "A place I can change freely",
    ],
  },
  {
    id: "deadline",
    module: "energy",
    question: "A deadline is close and you are low on energy.",
    options: [
      "Protect one focused block",
      "Ask for an extension",
      "Split the work",
      "Choose sleep and reset",
    ],
  },
  {
    id: "competing_demand",
    module: "energy",
    question: "Work and personal demands compete this week.",
    options: [
      "Set one priority",
      "Divide fixed time blocks",
      "Reduce nonessential tasks",
      "Ask for help",
    ],
  },
  {
    id: "recovery",
    module: "energy",
    question: "What restores you after a demanding day?",
    options: [
      "Quiet time alone",
      "A small trusted group",
      "Movement or nature",
      "A satisfying shared activity",
    ],
  },
  {
    id: "social_load",
    module: "energy",
    question: "Your calendar becomes socially full. What helps?",
    options: [
      "Plan recovery time",
      "Keep one shared event",
      "Prepare an exit plan",
      "Choose what matters",
    ],
  },
  {
    id: "energy_window",
    module: "energy",
    question: "When does your mind feel clearest?",
    options: [
      "Early morning",
      "Late morning or afternoon",
      "Evening or night",
      "It varies",
    ],
  },
  {
    id: "feedback_kind",
    module: "learning",
    question: "What makes feedback easiest to use?",
    options: [
      "A specific next step",
      "A clear point with context",
      "Encouragement first",
      "Time to examine it alone",
    ],
  },
  {
    id: "mistake",
    module: "learning",
    question: "When a mistake is public, what helps you learn?",
    options: [
      "Understand exactly what happened",
      "Ask for a private conversation",
      "Try again immediately",
      "Write down the lesson",
    ],
  },
  {
    id: "support_style",
    module: "learning",
    question: "Which support style suits a difficult task?",
    options: [
      "Space first, then a check-in",
      "Think it through together",
      "Give me a clear example",
      "Let me lead and ask as needed",
    ],
  },
  {
    id: "practice",
    module: "learning",
    question: "How do you prefer to build a new skill?",
    options: [
      "Repeated practice",
      "One real challenge",
      "Learn first, then attempt",
      "Teach it to someone",
    ],
  },
  {
    id: "setback",
    module: "learning",
    question: "After a setback, what usually helps you recover?",
    options: [
      "A fresh start",
      "Understanding what happened",
      "Encouragement",
      "Practical help",
    ],
  },
];

function ProfilePage({ user }: { user: User }) {
  const [message, setMessage] = useState("");
  async function exportData() {
    const r = await api("/api/v1/account/export/");
    if (r.ok) {
      const blob = new Blob([JSON.stringify(await r.json(), null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "mindweave-data.json";
      a.click();
      URL.revokeObjectURL(url);
      setMessage("Your data export is ready.");
    }
  }
  return (
    <main>
      <a className="back-link" href="#">
        ← Back to Today
      </a>
      <p className="eyebrow">PROFILE · YOUR DATA</p>
      <h1>{user.first_name}</h1>
      <p className="lens-intro">
        MindWeave keeps your planning data scoped to you. Export it whenever you
        want.
      </p>
      <div className="profile-card">
        <p className="eyebrow">ACCOUNT</p>
        <h3>{user.email}</h3>
        <p className="muted">
          Your profile is used to shape planning suggestions, never to diagnose
          you.
        </p>
        <button className="primary" onClick={exportData}>
          Export my data
        </button>
        {message && <p className="success-note">{message}</p>}
      </div>
    </main>
  );
}

function FeedbackPage() {
  const [category, setCategory] = useState("experience");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await api("/api/v1/feedback/", {
        method: "POST",
        body: JSON.stringify({ category, message }),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(
          data.error?.message ??
            data.detail ??
            `Feedback could not be sent (HTTP ${response.status}).`,
        );
      setMessage("");
      setSent(true);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Could not reach MindWeave. Try again.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="feedback-page">
      <a className="back-link" href="#">
        ← Back to Today
      </a>
      <p className="eyebrow">FEEDBACK · HELP SHAPE MINDWEAVE</p>
      <h1>What should we know?</h1>
      <p className="lens-intro">
        Share what worked, what felt confusing, or what would make this more
        useful. Your note goes to the MindWeave team.
      </p>
      <form className="feedback-card" onSubmit={submit}>
        {sent && (
          <p className="success-note">Thanks — your feedback was sent.</p>
        )}
        <label>
          What is this about?
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          >
            <option value="experience">My experience</option>
            <option value="idea">An idea</option>
            <option value="issue">Something is broken</option>
            <option value="other">Something else</option>
          </select>
        </label>
        <label>
          Your feedback
          <textarea
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            required
            minLength={5}
            maxLength={3000}
            rows={7}
            placeholder="Tell us what happened or what you would change…"
          />
          <small>{message.length} / 3,000</small>
        </label>
        {error && <p className="form-error">{error}</p>}
        <button
          className="primary"
          disabled={busy || message.trim().length < 5}
        >
          {busy ? (
            <>
              <LoaderCircle className="spin" size={16} /> Sending…
            </>
          ) : (
            "Send feedback"
          )}
        </button>
      </form>
    </main>
  );
}

function PlansPage({ goalId }: { goalId?: string }) {
  const [goals, setGoals] = useState<Goal[]>([]);
  const [selectedGoal, setSelectedGoal] = useState<Goal | null>(null);
  const [blocks, setBlocks] = useState<Block[]>([]);
  const [messages, setMessages] = useState<{ role: string; text: string }[]>(
    [],
  );
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [pageLoading, setPageLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const messagesRef = useRef<HTMLDivElement | null>(null);
  const goal = selectedGoal ?? goals.find((item) => String(item.id) === goalId);
  async function load(showSpinner = true) {
    if (showSpinner) {
      setPageLoading(true);
      setSelectedGoal(null);
    }
    setLoadError("");
    try {
      const response = await api("/api/v1/goals/");
      if (!response.ok)
        throw new Error(
          "Your plans could not load. Check your connection and retry.",
        );
      const allGoals: Goal[] = await response.json();
      setGoals(allGoals);
      setPageLoading(false);
      if (goalId) {
        setDetailLoading(true);
        const [goalResult, blockResult, messageResult] = await Promise.all([
          api("/api/v1/goals/" + goalId + "/"),
          api("/api/v1/blocks/?goal=" + goalId),
          api("/api/v1/goals/" + goalId + "/assistant/"),
        ]);
        if (!goalResult.ok)
          throw new Error(
            goalResult.status === 404
              ? "This plan does not belong to the signed-in account or no longer exists."
              : `Could not load this plan (HTTP ${goalResult.status}).`,
          );
        if (!blockResult.ok)
          throw new Error(
            `Plan sessions could not load (HTTP ${blockResult.status}).`,
          );
        if (!messageResult.ok)
          throw new Error(
            `Plan discussion could not load (HTTP ${messageResult.status}).`,
          );
        setSelectedGoal(await goalResult.json());
        setBlocks(await blockResult.json());
        const conversation = await messageResult.json();
        setMessages(conversation.messages ?? []);
        setProposal(conversation.proposal ?? null);
      }
    } catch (e) {
      setLoadError(
        e instanceof Error ? e.message : "Your plan could not load.",
      );
    } finally {
      setPageLoading(false);
      setDetailLoading(false);
    }
  }
  useEffect(() => {
    load();
  }, [goalId]);
  useEffect(() => {
    messagesRef.current?.scrollTo({
      top: messagesRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages, busy, proposal]);
  async function send(e: React.FormEvent) {
    e.preventDefault();
    const value = text.trim();
    if (!value || busy || !goal) return;
    setText("");
    setMessages((current) => [...current, { role: "user", text: value }]);
    setBusy(true);
    setError("");
    try {
      const r = await api("/api/v1/goals/" + goal.id + "/assistant/", {
        method: "POST",
        body: JSON.stringify({ message: value }),
      });
      const d = await r.json();
      if (!r.ok)
        throw new Error(
          d.error?.message ?? "MindWeave could not respond to this plan.",
        );
      setMessages((current) => [
        ...current,
        { role: "assistant", text: d.reply },
      ]);
      setProposal(d.action ?? null);
      await load(false);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not reach MindWeave.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function resolvePlanChange(accept: boolean) {
    if (!proposal) return;
    setBusy(true);
    setError("");
    try {
      const response = await api(
        "/api/v1/proposals/" +
          proposal.id +
          "/" +
          (accept ? "accept" : "reject") +
          "/",
        { method: "POST" },
      );
      if (!response.ok) {
        const d = await response.json();
        throw new Error(d.error?.message ?? "Could not update this proposal.");
      }
      setProposal(null);
      await load(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not reach MindWeave.");
    } finally {
      setBusy(false);
    }
  }
  if (pageLoading)
    return (
      <main className="plans-page">
        <a className="back-link" href={goalId ? "#plans" : "#"}>
          ← {goalId ? "All plans" : "Back to Today"}
        </a>
        <section className="plan-loading">
          <LoaderCircle className="spin" />
          <span>Loading your plans…</span>
        </section>
      </main>
    );
  if (loadError && !goals.length)
    return (
      <main className="plans-page">
        <a className="back-link" href="#">
          ← Back to Today
        </a>
        <div className="empty">
          <h3>Plans could not load</h3>
          <p>{loadError}</p>
          <button className="primary" onClick={() => load()}>
            Try again
          </button>
        </div>
      </main>
    );
  if (!goalId)
    return (
      <main className="plans-page">
        <a className="back-link" href="#">
          ← Back to Today
        </a>
        <p className="eyebrow">YOUR THREADS · PLANS</p>
        <h1>Plans that move with you.</h1>
        <p className="lens-intro">
          Open a plan to see its steps and sessions, then discuss changes with
          your agent.
        </p>
        {loadError && (
          <p className="form-error">
            {loadError}
            <button className="not-now" onClick={() => load()}>
              Retry
            </button>
          </p>
        )}
        {goals.length ? (
          <div className="plans-list">
            {goals.map((item) => (
              <a
                className="plan-list-card"
                key={item.id}
                href={"#plans/" + item.id}
              >
                <span className={"thread-dot " + item.color} />
                <span>
                  <strong>{item.title}</strong>
                  <small>
                    {item.tasks.length} steps ·{" "}
                    {item.tasks.filter((t) => t.status === "done").length}{" "}
                    completed
                  </small>
                </span>
                <ChevronRight className="plan-open" size={17} />
              </a>
            ))}
          </div>
        ) : (
          <div className="empty">
            <BookOpen size={24} />
            <h3>Your plans will appear here.</h3>
            <p>Draft your first goal from Today and approve its steps.</p>
            <a className="primary" href="#">
              Go to Today
            </a>
          </div>
        )}
      </main>
    );
  if (!goal)
    return (
      <main className="plans-page">
        <a className="back-link" href="#plans">
          ← All plans
        </a>
        <div className="empty">
          <h3>Plan not found</h3>
          <p>
            This plan may have been removed or is not available in this account.
          </p>
          <a className="primary" href="#plans">
            Show my plans
          </a>
        </div>
      </main>
    );
  return (
    <main className="plans-page">
      <a className="back-link" href="#plans">
        ← All plans
      </a>
      <p className="eyebrow">
        PLAN · {goal.category?.toUpperCase() ?? "YOUR THREAD"}
      </p>
      <h1>{goal.title}</h1>
      {goal.why && <p className="lens-intro">{goal.why}</p>}
      {loadError && (
        <p className="form-error">
          {loadError}
          <button className="not-now" onClick={() => load(false)}>
            Retry
          </button>
        </p>
      )}
      <div className="plan-detail-grid">
        <section className="plan-detail-card">
          <div className="section-head">
            <h2>Plan steps</h2>
            <span>{goal.tasks.length} steps</span>
          </div>
          {goal.tasks.map((task, index) => (
            <article className="plan-task" key={task.id}>
              <span>{index + 1}</span>
              <div>
                <strong>{task.title}</strong>
                <small>
                  {task.est_minutes} min ·{" "}
                  {task.status?.replace("_", " ") ?? "to do"}
                </small>
              </div>
            </article>
          ))}
          <div className="section-head plan-sessions-head">
            <h2>Scheduled sessions</h2>
            <a href="#calendar">Open calendar</a>
          </div>
          {detailLoading ? (
            <p className="muted">
              <LoaderCircle className="spin" size={15} /> Loading sessions…
            </p>
          ) : blocks.length ? (
            blocks.map((block) => (
              <article className="plan-session" key={block.id}>
                <span className={"thread-dot " + goal.color} />
                <div>
                  <strong>{block.task_title}</strong>
                  <small>
                    {new Date(block.start_at).toLocaleString([], {
                      weekday: "short",
                      month: "short",
                      day: "numeric",
                      hour: "numeric",
                      minute: "2-digit",
                    })}{" "}
                    ·{" "}
                    {Math.round(
                      (new Date(block.end_at).getTime() -
                        new Date(block.start_at).getTime()) /
                        60000,
                    )}{" "}
                    min
                  </small>
                </div>
              </article>
            ))
          ) : (
            <p className="muted">
              No sessions are scheduled for this plan yet.
            </p>
          )}
        </section>
        <section className="plan-chat-card">
          <div className="section-head">
            <span>
              <p className="eyebrow">YOUR PLAN AGENT</p>
              <h2>Discuss this plan</h2>
            </span>
            <Sparkles size={18} />
          </div>
          <p className="plan-chat-intro">
            Ask why a step fits, talk through study methods or breaks, or
            request a specific change. Changes appear below for your approval
            before they affect the plan or calendar.
          </p>
          <div className="plan-chat-messages" ref={messagesRef}>
            {messages.length ? (
              messages.map((m, i) => (
                <div
                  className={
                    "message " + (m.role === "user" ? "user" : "coach")
                  }
                  key={i}
                >
                  {m.text}
                </div>
              ))
            ) : (
              <div className="chat-empty">
                <Sparkles size={22} />
                <p>
                  Your agent has this plan’s steps and sessions for context.
                </p>
                <small>
                  Try: “I’m tired after work. Could we move my next session to
                  Saturday morning?”
                </small>
              </div>
            )}
            {busy && (
              <div className="message coach typing">
                <LoaderCircle className="spin" size={16} /> Reviewing your plan…
              </div>
            )}
            {proposal && (
              <article className="plan-edit-proposal">
                <p className="eyebrow">SUGGESTED CHANGE · REVIEW FIRST</p>
                <strong>{proposal.summary}</strong>
                {proposal.payload.action?.type === "move_block" && (
                  <small>
                    Proposed:{" "}
                    {new Date(proposal.payload.action.start_at).toLocaleString(
                      [],
                      {
                        weekday: "long",
                        month: "short",
                        day: "numeric",
                        hour: "numeric",
                        minute: "2-digit",
                      },
                    )}{" "}
                    –{" "}
                    {new Date(
                      proposal.payload.action.end_at,
                    ).toLocaleTimeString([], {
                      hour: "numeric",
                      minute: "2-digit",
                    })}
                  </small>
                )}
                {proposal.payload.action?.type === "update_task" && (
                  <small>
                    {proposal.payload.action.title ??
                      proposal.payload.action.notes ??
                      proposal.payload.action.est_minutes + " minute session"}
                  </small>
                )}
                <div className="proposal-actions">
                  <button
                    className="not-now"
                    disabled={busy}
                    onClick={() => resolvePlanChange(false)}
                  >
                    Decline
                  </button>
                  <button
                    className="primary"
                    disabled={busy}
                    onClick={() => resolvePlanChange(true)}
                  >
                    {busy ? (
                      <>
                        <LoaderCircle className="spin" size={15} /> Applying…
                      </>
                    ) : (
                      "Approve change"
                    )}
                  </button>
                </div>
              </article>
            )}
          </div>
          {error && <p className="form-error">{error}</p>}
          <form className="chat-form plan-chat-form" onSubmit={send}>
            <input
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Ask, discuss, or suggest a plan change…"
              maxLength={2000}
              disabled={busy}
            />
            <button
              className="primary"
              disabled={busy || !text.trim()}
              aria-label="Send message"
            >
              {busy ? (
                <LoaderCircle className="spin" size={16} />
              ) : (
                <Send size={16} />
              )}
              <span>Send</span>
            </button>
          </form>
          <p className="provider-notice compact">
            Plan details, messages, and relevant Mind profile preferences are
            sent to Google Cloud when AI is active.
          </p>
        </section>
      </div>
    </main>
  );
}

function MindPage() {
  const [profile, setProfile] = useState<any>(null);
  const [notice, setNotice] = useState("");
  const [open, setOpen] = useState(false);
  const [activeModule, setActiveModule] = useState<string | null>(null);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [saving, setSaving] = useState(false);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [notes, setNotes] = useState<Record<string, string>>({});
  async function refresh() {
    const r = await api("/api/v1/profile/");
    if (r.ok) {
      const p = await r.json();
      setProfile(p);
      const saved = p.reflection_answers?.additional_scenarios ?? {};
      setAnswers(saved.answers ?? {});
      setNotes(saved.notes ?? {});
    }
  }
  useEffect(() => {
    refresh();
  }, []);
  async function saveScenarios() {
    setSaving(true);
    setNotice("");
    const current = profile.reflection_answers ?? {};
    const updated = {
      ...current,
      additional_scenarios: {
        answers,
        notes,
        updated_at: new Date().toISOString(),
      },
    };
    try {
      const r = await api("/api/v1/profile/", {
        method: "PATCH",
        body: JSON.stringify({ reflection_answers: updated }),
      });
      const d = await r.json();
      if (!r.ok)
        throw new Error(
          d.error?.message ?? "Could not save these reflections.",
        );
      setProfile(d);
      setNotice(
        "Saved. Future plans and coaching can now use these scenario reflections.",
      );
      setOpen(false);
      setActiveModule(null);
    } catch (e) {
      setNotice(
        e instanceof Error ? e.message : "Could not save these reflections.",
      );
    } finally {
      setSaving(false);
    }
  }
  async function undo(id: number) {
    const r = await api(`/api/v1/profile/insights/${id}/undo/`, {
      method: "POST",
    });
    const d = await r.json();
    setNotice(
      r.ok
        ? "Adaptation undone. Your previous setting has been restored."
        : (d.error?.message ?? "Could not undo that change."),
    );
    await refresh();
  }
  if (!profile)
    return (
      <main>
        <div className="loading">Reading your mind…</div>
      </main>
    );
  const traits = [
    ["Social energy", profile.social_energy],
    ["Structure", profile.structure],
    ["Starting friction", profile.start_friction],
    ["Stress sensitivity", profile.stress_sensitivity],
  ];
  const scenarioCount = Object.keys(answers).length;
  const activeQuestions = scenarioQuestions.filter(
    (item) => item.module === activeModule,
  );
  const currentQuestion = activeQuestions[questionIndex];
  const answeredInModule = activeQuestions.filter(
    (item) => answers[item.id],
  ).length;
  return (
    <main>
      <a className="back-link" href="#">
        ← Back to Today
      </a>
      <p className="eyebrow">YOUR MIND · LIVING PROFILE</p>
      <h1>
        {profile.type_code} · {profile.chronotype}
      </h1>
      <p className="lens-intro">
        A planning profile, not a psychological assessment. Your answers,
        scenarios, and real check-ins help future plans and coaching fit you
        better.
      </p>
      <div className="mind-grid">
        <div className="mind-card">
          <p className="eyebrow">CURRENT RHYTHM</p>
          <div className="big-stat">
            {profile.focus_minutes}
            <small>min focus rhythm</small>
          </div>
          <p className="muted">
            {profile.coaching_style} coaching · {profile.daily_focus_cap} min
            daily cap
          </p>
        </div>
        <div className="mind-card">
          <p className="eyebrow">WHAT I’M LEARNING</p>
          <div className="learned">
            <Sparkles size={18} />
            <span>
              Repeated, non-temporary check-ins can adjust planning preferences.
            </span>
          </div>
          <div className="learned">
            <Check size={18} />
            <span>Every adjustment shows its evidence and can be undone.</span>
          </div>
          <small className="muted">
            Your profile context improves future prompts; this does not train or
            change Google’s model.
          </small>
        </div>
      </div>
      <div className="trait-card">
        <p className="eyebrow">TRAIT SIGNALS · SELF-REPORTED</p>
        {traits.map(([label, value]) => (
          <div className="trait" key={String(label)}>
            <div>
              <span>{label}</span>
              <b>{value}</b>
            </div>
            <div className="trait-track">
              <i style={{ width: `${value}%` }} />
            </div>
          </div>
        ))}
      </div>
      <section className="scenario-card">
        <div className="scenario-head">
          <div>
            <p className="eyebrow">MORE ABOUT HOW YOU WORK</p>
            <h2>30 optional real-life scenarios</h2>
            <p>
              Explore six short topics, one question at a time. These original
              prompts draw on goal alignment, action planning, habits, time
              management, and supportive learning research. They aren’t a scored
              personality test or diagnosis.
            </p>
          </div>
          <button
            className="primary"
            onClick={() => {
              setOpen(!open);
              setActiveModule(null);
            }}
          >
            {open ? "Close questions" : "Explore questions"}
          </button>
        </div>
        <div className="scenario-progress">
          {scenarioCount} of {scenarioQuestions.length} answered · saved
          reflections shape future plans and coach replies
        </div>
        {notice && <p className="success-note">{notice}</p>}
        {open && (
          <div className="scenario-list">
            {!activeModule ? (
              <>
                <div className="scenario-module-grid">
                  {scenarioModules.map((module) => {
                    const qs = scenarioQuestions.filter(
                      (item) => item.module === module.id,
                    );
                    const count = qs.filter((item) => answers[item.id]).length;
                    return (
                      <button
                        className="scenario-module"
                        key={module.id}
                        onClick={() => {
                          setActiveModule(module.id);
                          setQuestionIndex(0);
                        }}
                      >
                        <span className="eyebrow">{module.research}</span>
                        <b>{module.title}</b>
                        <small>{module.description}</small>
                        <em>
                          {count} / {qs.length} answered →
                        </em>
                      </button>
                    );
                  })}
                </div>
                <div className="research-note">
                  <b>Why these questions?</b>
                  <span>
                    Research links goal ownership to persistence, specific
                    if–then plans to acting on intentions, and time-management
                    skills to wellbeing and reduced distress. MindWeave uses
                    these as planning ideas; it does not score or diagnose you.
                  </span>
                  <div>
                    <a
                      href="https://pubmed.ncbi.nlm.nih.gov/10101878/"
                      target="_blank"
                      rel="noreferrer"
                    >
                      Goal alignment study
                    </a>
                    <a
                      href="https://pubmed.ncbi.nlm.nih.gov/25965276/"
                      target="_blank"
                      rel="noreferrer"
                    >
                      If–then planning meta-analysis
                    </a>
                    <a
                      href="https://pmc.ncbi.nlm.nih.gov/articles/PMC7799745/"
                      target="_blank"
                      rel="noreferrer"
                    >
                      Time-management meta-analysis
                    </a>
                  </div>
                </div>
              </>
            ) : (
              currentQuestion && (
                <>
                  <div className="scenario-quiz-top">
                    <button
                      className="quiz-back"
                      onClick={() => setActiveModule(null)}
                    >
                      ← All topics
                    </button>
                    <span>
                      {activeQuestions[0]?.module &&
                        scenarioModules.find((x) => x.id === activeModule)
                          ?.title}
                    </span>
                    <b>
                      {questionIndex + 1} / {activeQuestions.length}
                    </b>
                  </div>
                  <div className="quiz-progress">
                    <i
                      style={{
                        width: `${((questionIndex + 1) / activeQuestions.length) * 100}%`,
                      }}
                    />
                  </div>
                  <article className="scenario-question active-question">
                    <p>
                      <b>{String(questionIndex + 1).padStart(2, "0")}</b>
                      {currentQuestion.question}
                    </p>
                    <div className="scenario-options">
                      {currentQuestion.options.map((option) => (
                        <button
                          className={
                            answers[currentQuestion.id] === option
                              ? "chosen"
                              : ""
                          }
                          key={option}
                          onClick={() =>
                            setAnswers({
                              ...answers,
                              [currentQuestion.id]: option,
                            })
                          }
                        >
                          {option}
                        </button>
                      ))}
                    </div>
                    <label>
                      Anything to add?{" "}
                      <span className="optional">Optional</span>
                      <textarea
                        value={notes[currentQuestion.id] ?? ""}
                        onChange={(e) =>
                          setNotes({
                            ...notes,
                            [currentQuestion.id]: e.target.value.slice(0, 300),
                          })
                        }
                        placeholder="Add a little context if it changes your answer…"
                        maxLength={300}
                      />
                    </label>
                  </article>
                  <p className="provider-notice compact">
                    Saved reflections may be sent with relevant profile details
                    to Google Cloud when you ask the AI to plan or coach. Share
                    only what you’re comfortable sending.
                  </p>
                  <div className="scenario-actions">
                    <button
                      className="quiz-back"
                      onClick={() =>
                        setQuestionIndex(Math.max(0, questionIndex - 1))
                      }
                      disabled={questionIndex === 0}
                    >
                      ← Previous
                    </button>
                    {questionIndex < activeQuestions.length - 1 ? (
                      <button
                        className="primary"
                        onClick={() => setQuestionIndex(questionIndex + 1)}
                      >
                        Next question →
                      </button>
                    ) : (
                      <button
                        className="primary"
                        onClick={saveScenarios}
                        disabled={saving || answeredInModule === 0}
                      >
                        {saving ? (
                          <>
                            <LoaderCircle className="spin" size={16} /> Saving…
                          </>
                        ) : (
                          "Save this topic"
                        )}
                      </button>
                    )}
                  </div>
                </>
              )
            )}
          </div>
        )}
      </section>
      <section className="insight-history">
        <div className="section-head">
          <h2>Learning history</h2>
          <span>
            {profile.insights?.filter((x: any) => !x.undone_at).length ?? 0}{" "}
            active changes
          </span>
        </div>
        {notice && <p className="success-note">{notice}</p>}
        {profile.insights?.length ? (
          profile.insights.map((item: any) => (
            <article
              className={`insight-row ${item.undone_at ? "undone" : ""}`}
              key={item.id}
            >
              <div>
                <p className="eyebrow">
                  {item.rule_code} ·{" "}
                  {new Date(item.created_at).toLocaleDateString()}
                </p>
                <h3>{item.reason}</h3>
                <p className="muted">
                  {item.field.replace(/_/g, " ")}: {item.old_value} →{" "}
                  {item.new_value} · based on {item.evidence.length} check-ins
                </p>
              </div>
              {!item.undone_at && (
                <button className="not-now" onClick={() => undo(item.id)}>
                  Undo change
                </button>
              )}
            </article>
          ))
        ) : (
          <div className="empty insight-empty">
            <Sparkles size={20} />
            <h3>No changes yet</h3>
            <p>
              Keep checking in after sessions. MindWeave will explain any
              adjustment before it appears here.
            </p>
          </div>
        )}
      </section>
    </main>
  );
}

const mindPositions: Record<
  string,
  { x: number; y: number; className: string }
> = {
  energy: { x: 27, y: 18, className: "pos-energy" },
  focus: { x: 73, y: 18, className: "pos-focus" },
  people: { x: 86, y: 50, className: "pos-people" },
  pressure: { x: 73, y: 82, className: "pos-pressure" },
  strengths: { x: 27, y: 82, className: "pos-strengths" },
  growth: { x: 14, y: 50, className: "pos-growth" },
};
function MindMapPage() {
  const [mind, setMind] = useState<any>(null);
  const [selected, setSelected] = useState<string | null>(null);
  useEffect(() => {
    api("/api/v1/profile/mind-map/")
      .then((r) => (r.ok ? r.json() : null))
      .then((result) => {
        setMind(result);
        if (result?.branches?.length) setSelected(result.branches[0].id);
      });
  }, []);
  if (!mind)
    return (
      <main>
        <div className="loading">Laying out your mind map…</div>
      </main>
    );
  const active = mind.branches.find((branch: any) => branch.id === selected);
  const axes = mind.dimensions ?? [];
  const point = (index: number, radius: number) => {
    const angle = -Math.PI / 2 + (index * 2 * Math.PI) / axes.length;
    return [200 + Math.cos(angle) * radius, 200 + Math.sin(angle) * radius];
  };
  return (
    <main className="mind-map-page">
      <a className="back-link" href="#">
        ← Back to Today
      </a>
      <div className="map-heading">
        <div>
          <p className="eyebrow">MIND MAP · YOUR INNER CONSTELLATION</p>
          <h1>How your mind moves.</h1>
          <p className="lens-intro">
            A living map of your self-described patterns, strengths, and chosen
            growth edges. Explore as many dimensions as you like; nothing here
            is a fixed label.
          </p>
        </div>
        <div className="map-key">
          <span>
            <i className="key-dot trait-dot" />
            Your reflection
          </span>
          <a className="map-edit" href="#reflect">
            ✦ Update my reflection
          </a>
        </div>
      </div>
      <section className="radar-card">
        <div>
          <p className="eyebrow">YOUR PLANNING SHAPE · 8 DIMENSIONS</p>
          <h2>A fuller picture of you.</h2>
          <p className="muted">
            Each axis is a planning signal derived from your answers and
            settings. Higher is not better—just a different preference to
            explore.
          </p>
          <a className="map-edit" href="#mind">
            Explore your learning history →
          </a>
        </div>
        <div className="radar-wrap">
          <svg
            viewBox="0 0 400 400"
            role="img"
            aria-label="Radar chart of eight self-described planning dimensions"
          >
            {[40, 80, 120, 160].map((radius) => (
              <polygon
                key={radius}
                points={axes
                  .map((_: any, i: number) => point(i, radius))
                  .join(" ")}
                fill="none"
                stroke="#d9d5e3"
              />
            ))}
            {axes.map((axis: any, i: number) => (
              <line
                key={axis.label}
                x1="200"
                y1="200"
                x2={
                  200 +
                  Math.cos(-Math.PI / 2 + (i * 2 * Math.PI) / axes.length) * 160
                }
                y2={
                  200 +
                  Math.sin(-Math.PI / 2 + (i * 2 * Math.PI) / axes.length) * 160
                }
                stroke="#d9d5e3"
              />
            ))}
            <polygon
              points={axes
                .map((axis: any, i: number) =>
                  point(i, Math.max(18, Math.min(160, axis.score * 1.6))).join(
                    " ",
                  ),
                )
                .join(" ")}
              fill="rgba(91,87,176,.19)"
              stroke="#5753a8"
              strokeWidth="3"
              strokeLinejoin="round"
            />
            {axes.map((axis: any, i: number) => {
              const angle = -Math.PI / 2 + (i * 2 * Math.PI) / axes.length;
              return (
                <g key={axis.label}>
                  <circle
                    cx={
                      200 +
                      Math.cos(angle) *
                        Math.max(18, Math.min(160, axis.score * 1.6))
                    }
                    cy={
                      200 +
                      Math.sin(angle) *
                        Math.max(18, Math.min(160, axis.score * 1.6))
                    }
                    r="4"
                    fill="#5753a8"
                  />
                  <text
                    x={200 + Math.cos(angle) * 190}
                    y={200 + Math.sin(angle) * 190}
                    textAnchor="middle"
                    dominantBaseline="middle"
                  >
                    {axis.label}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      </section>
      <div className="map-scroll">
        <div className="map-canvas">
          <svg
            className="map-links"
            viewBox="0 0 1000 650"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            <path d="M500 325 Q390 220 270 117" />
            <path d="M500 325 Q610 220 730 117" />
            <path d="M500 325 Q690 325 860 325" />
            <path d="M500 325 Q610 430 730 533" />
            <path d="M500 325 Q390 430 270 533" />
            <path d="M500 325 Q310 325 140 325" />
          </svg>
          <div className="map-core">
            <span className="core-orbit">
              <Orbit size={20} />
            </span>
            <b>{mind.type_code}</b>
            <small>your mind · in motion</small>
          </div>
          {mind.branches.map((branch: any) => (
            <button
              key={branch.id}
              onClick={() => setSelected(branch.id)}
              className={`map-node ${mindPositions[branch.id]?.className ?? ""} ${selected === branch.id ? "chosen" : ""} ${branch.id === "growth" ? "growth-node" : ""}`}
            >
              <span className="node-label">{branch.title}</span>
              <span className="node-summary">{branch.summary}</span>
              <span className="node-hint">
                {selected === branch.id
                  ? "SELECTED · OPEN BELOW"
                  : "SELECT TO EXPLORE"}
              </span>
            </button>
          ))}
        </div>
      </div>
      {active && (
        <section className="map-detail">
          <div className="detail-heading">
            <div>
              <p className="eyebrow">NODE INSIGHT</p>
              <h2>{active.title}</h2>
            </div>
            <span className="detail-spark">✦</span>
          </div>
          <p className="detail-summary">{active.summary}</p>
          <div className="detail-threads">
            {active.details.map((detail: string, i: number) => (
              <div key={i}>
                <span>{String(i + 1).padStart(2, "0")}</span>
                {detail}
              </div>
            ))}
          </div>
        </section>
      )}
      <p className="map-disclaimer">
        {mind.disclaimer} Your responses can shift with context and time. These
        signals are a starting point for self-discovery, not a personality
        verdict.
      </p>
    </main>
  );
}

function ImpactPage() {
  const [data, setData] = useState<any>(null);
  useEffect(() => {
    api("/api/v1/impact/")
      .then((r) => (r.ok ? r.json() : null))
      .then(setData);
  }, []);
  return (
    <main>
      <a className="back-link" href="#">
        ← Back to Today
      </a>
      <p className="eyebrow">PROOF OF IMPACT · YOUR EVIDENCE</p>
      <h1>Did the plan fit better?</h1>
      <p className="lens-intro">
        Compare completion before and after each profile adaptation. We show the
        evidence window, not a claim that the change caused the result.
      </p>
      {data?.adaptations?.length ? (
        data.adaptations.map((item: any) => (
          <article className="impact-card" key={item.id}>
            <p className="eyebrow">
              {item.rule_code} ·{" "}
              {new Date(item.created_at).toLocaleDateString()}
            </p>
            <h2>{item.reason}</h2>
            <p className="muted">
              Adapted {item.field.replace(/_/g, " ")}: {item.old_value} →{" "}
              {item.new_value}
            </p>
            <div className="impact-columns">
              <div>
                <small>BEFORE · {item.before.count} check-ins</small>
                <strong>
                  {item.before.completion === null
                    ? "—"
                    : `${item.before.completion}%`}
                </strong>
                <span>completion score</span>
              </div>
              <div>
                <small>AFTER · {item.after.count} check-ins</small>
                <strong>
                  {item.after.completion === null
                    ? "Waiting"
                    : `${item.after.completion}%`}
                </strong>
                <span>completion score</span>
              </div>
            </div>
            <p className="muted">
              {item.evidence_count} check-ins informed this change.
            </p>
          </article>
        ))
      ) : (
        <div className="empty impact-card">
          <TrendingUp size={24} />
          <h3>
            Your first comparison will appear after MindWeave learns from
            check-ins.
          </h3>
          <p>
            Each adaptation keeps its before evidence; later check-ins show what
            happened next.
          </p>
        </div>
      )}
      {data?.note && <p className="muted impact-note">{data.note}</p>}
    </main>
  );
}

function SideNav({
  active,
  user,
  onLogout,
  theme,
  onToggleTheme,
}: {
  active: string;
  user: User;
  onLogout: () => void;
  theme: string;
  onToggleTheme: () => void;
}) {
  const items = [
    { href: "#", label: "Today", icon: LayoutDashboard },
    { href: "#plans", label: "Plans", icon: BookOpen },
    { href: "#calendar", label: "Calendar", icon: CalendarDays },
    { href: "#map", label: "Mind map", icon: Orbit },
    { href: "#coach", label: "Coach", icon: MessageCircle },
    { href: "#mind", label: "Your mind", icon: Sparkles },
    { href: "#impact", label: "Proof of impact", icon: TrendingUp },
    { href: "#profile", label: "Profile", icon: CircleUserRound },
    { href: "#feedback", label: "Feedback", icon: Send },
  ];
  return (
    <aside>
      <a className="brand" href="#" aria-label="MindWeave home">
        <span className="brand-mark">✦</span>
        MindWeave
      </a>
      <nav aria-label="Primary navigation">
        {items.map(({ href, label, icon: Icon }) => {
          const isActive =
            href === "#"
              ? !active || active === "#"
              : href === "#plans"
                ? active === href || active.startsWith("#plans/")
                : active === href;
          return (
            <a key={href} href={href} className={isActive ? "active" : ""}>
              <Icon size={18} aria-hidden="true" />
              <span>{label}</span>
            </a>
          );
        })}
      </nav>
      <div className="aside-foot">
        <strong>{user.first_name}</strong>
        <br />
        <small>{user.email}</small>
      </div>
      <div className="aside-actions">
        <button className="theme-toggle" onClick={onToggleTheme}>
          <span>
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
          </span>
          {theme === "dark" ? "Light theme" : "Dark theme"}
        </button>
        <button className="logout" onClick={onLogout}>
          <LogOut size={16} /> Sign out
        </button>
      </div>
    </aside>
  );
}

function App() {
  const [user, setUser] = useState<User | null>(null);
  const [data, setData] = useState<Dashboard | null>(null);
  const [checking, setChecking] = useState(true);
  const [showGoal, setShowGoal] = useState(false);
  const [checkInBlock, setCheckInBlock] = useState<Block | null>(null);
  const [checkInNotice, setCheckInNotice] = useState("");
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [proposalError, setProposalError] = useState("");
  const [proposalBusy, setProposalBusy] = useState(false);
  const [agentStatus, setAgentStatus] = useState("");
  const [hash, setHash] = useState(window.location.hash);
  const [theme, setTheme] = useState(
    () => localStorage.getItem("mindweave-theme") ?? "light",
  );
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("mindweave-theme", theme);
  }, [theme]);
  const refresh = () =>
    api("/api/v1/dashboard/")
      .then((r) => (r.ok ? r.json() : null))
      .then(setData);
  useEffect(() => {
    api("/api/v1/auth/me/")
      .then((r) => (r.ok ? r.json() : null))
      .then((u) => {
        setUser(u);
        if (u) refresh();
      })
      .finally(() => setChecking(false));
  }, []);
  async function createGoal(goal: Goal) {
    setShowGoal(false);
    if (window.location.hash !== "#") window.location.hash = "#";
    setProposalError("");
    setAgentStatus("Reading your goal, details, and Mind profile…");
    try {
      const r = await api(`/api/v1/goals/${goal.id}/draft_plan/`, {
        method: "POST",
        body: JSON.stringify({ details: goal.why ?? "" }),
      });
      const result = await r.json();
      if (!r.ok)
        throw new Error(
          result.error?.message ??
            `The plan request failed (HTTP ${r.status}).`,
        );
      setProposal(result);
    } catch (e) {
      setProposalError(
        e instanceof Error
          ? e.message
          : "Could not draft your plan. Please try again.",
      );
    } finally {
      setAgentStatus("");
    }
  }
  async function refineProposal(details: string) {
    if (!proposal?.payload.goal_id) return;
    setProposalBusy(true);
    setProposalError("");
    setAgentStatus(
      "Reworking the draft around your feedback and Mind profile…",
    );
    try {
      const r = await api(
        `/api/v1/goals/${proposal.payload.goal_id}/draft_plan/`,
        { method: "POST", body: JSON.stringify({ details }) },
      );
      const result = await r.json();
      if (!r.ok)
        throw new Error(
          result.error?.message ??
            `Could not regenerate the plan (HTTP ${r.status}).`,
        );
      await api(`/api/v1/proposals/${proposal.id}/reject/`, { method: "POST" });
      setProposal(result);
    } catch (e) {
      throw e;
    } finally {
      setAgentStatus("");
      setProposalBusy(false);
    }
  }
  async function refineSchedule(details: string) {
    if (!proposal?.payload.goal_id) return;
    setProposalBusy(true);
    setProposalError("");
    setAgentStatus("Adjusting only the proposed session times…");
    try {
      const r = await api("/api/v1/schedule/propose/", {
        method: "POST",
        body: JSON.stringify({ goal_id: proposal.payload.goal_id, details }),
      });
      const result = await r.json();
      if (!r.ok)
        throw new Error(
          result.error?.message ??
            `Could not adjust this schedule (HTTP ${r.status}).`,
        );
      await api(`/api/v1/proposals/${proposal.id}/reject/`, { method: "POST" });
      setProposal(result);
    } catch (e) {
      throw e;
    } finally {
      setAgentStatus("");
      setProposalBusy(false);
    }
  }
  async function acceptProposal() {
    if (!proposal) return;
    setProposalBusy(true);
    setProposalError("");
    const r = await api(`/api/v1/proposals/${proposal.id}/accept/`, {
      method: "POST",
    });
    if (!r.ok) {
      let d: any = {};
      try {
        d = await r.json();
      } catch {}
      setProposalError(
        d.error?.message ??
          `Could not accept this proposal (HTTP ${r.status}). Not now will dismiss it.`,
      );
      setProposalBusy(false);
      return;
    }
    if (proposal.kind === "goal_plan") {
      setAgentStatus("Placing the new tasks around your energy…");
      const next = await api("/api/v1/schedule/propose/", {
        method: "POST",
        body: JSON.stringify({ goal_id: proposal.payload.goal_id }),
      });
      setAgentStatus("");
      if (next.ok) {
        setProposal(await next.json());
        setProposalBusy(false);
        return;
      }
    }
    setProposal(null);
    setProposalBusy(false);
    await refresh();
  }
  async function rejectProposal() {
    if (proposal)
      await api(`/api/v1/proposals/${proposal.id}/reject/`, { method: "POST" });
    setProposal(null);
    setProposalError("");
  }
  async function checkIn(
    block: Block,
    values: { outcome: string; blocker: string; energy: number },
  ) {
    try {
      const r = await api(`/api/v1/blocks/${block.id}/check-in/`, {
        method: "POST",
        body: JSON.stringify(values),
      });
      let d: any = {};
      try {
        d = await r.json();
      } catch {}
      if (r.ok) {
        setCheckInNotice(
          d.learned
            ? `${d.learned.rule_code}: ${d.learned.reason} Your setting changed from ${d.learned.old_value} to ${d.learned.new_value}. Undo is available in Your Mind.`
            : "Check-in saved. Thanks for helping MindWeave understand how that session went.",
        );
        await refresh();
      } else
        setCheckInNotice(
          d.error?.message ?? `Could not save the check-in (HTTP ${r.status}).`,
        );
    } catch {
      setCheckInNotice(
        "Could not reach the server. Check that the backend is running, then retry.",
      );
    } finally {
      setCheckInBlock(null);
    }
  }
  useEffect(() => {
    const onHash = () => {
      setHash(window.location.hash);
      if (user) refresh();
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, [user]);
  const logout = () =>
    api("/api/v1/auth/logout/", { method: "POST" }).finally(() => {
      localStorage.removeItem("mindweave-bearer");
      setUser(null);
      setData(null);
    });
  const nav = user ? (
    <SideNav
      active={hash}
      user={user}
      onLogout={logout}
      theme={theme}
      onToggleTheme={() =>
        setTheme((value) => (value === "dark" ? "light" : "dark"))
      }
    />
  ) : null;
  const renderPage = (content: React.ReactNode) => (
    <div className="app">
      {nav}
      {content}
      <button
        className="floating-goal"
        onClick={() => setShowGoal(true)}
        aria-label="Create a new goal"
        title="New goal"
      >
        <Plus size={25} />
      </button>
      {showGoal && (
        <GoalModal onClose={() => setShowGoal(false)} onCreated={createGoal} />
      )}
    </div>
  );
  if (checking) return <div className="loading">Winding the loom…</div>;
  if (!user)
    return (
      <Auth
        theme={theme}
        onToggleTheme={() =>
          setTheme((value) => (value === "dark" ? "light" : "dark"))
        }
        onLogin={(u, bearerToken) => {
          localStorage.setItem("mindweave-bearer", bearerToken);
          setUser(u);
          refresh();
        }}
      />
    );
  if (hash === "#reflect" || !user.onboarding_complete)
    return (
      <Onboarding
        theme={theme}
        onToggleTheme={() =>
          setTheme((value) => (value === "dark" ? "light" : "dark"))
        }
        user={user}
        onComplete={() => {
          setUser({ ...user, onboarding_complete: true });
          window.location.hash = "#map";
          refresh();
        }}
      />
    );
  if (hash === "#calendar") return renderPage(<CalendarView />);
  if (hash === "#map") return renderPage(<MindMapPage />);
  if (hash === "#coach") return renderPage(<CoachPage />);
  if (hash === "#mind") return renderPage(<MindPage />);
  if (hash === "#impact") return renderPage(<ImpactPage />);
  if (hash === "#profile") return renderPage(<ProfilePage user={user} />);
  if (hash === "#feedback") return renderPage(<FeedbackPage />);
  if (hash === "#plans" || hash.startsWith("#plans/"))
    return renderPage(
      <PlansPage
        goalId={hash.startsWith("#plans/") ? hash.slice(7) : undefined}
      />,
    );
  return renderPage(
    <>
      <main className="today-page">
        <DailyQuoteCarousel />
        {checkInNotice && (
          <p className="success-note">
            {checkInNotice}
            <button className="not-now" onClick={() => setCheckInNotice("")}>
              Dismiss
            </button>
          </p>
        )}
        {agentStatus && (
          <div className="agent-working">
            <LoaderCircle className="spin" size={18} />
            <span>{agentStatus}</span>
          </div>
        )}
        {proposalError && !proposal && (
          <p className="form-error">{proposalError}</p>
        )}
        {proposal && (
          <ProposalCard
            proposal={proposal}
            onAccept={acceptProposal}
            onReject={rejectProposal}
            onRefine={
              proposal.kind === "goal_plan"
                ? refineProposal
                : proposal.kind === "schedule"
                  ? refineSchedule
                  : undefined
            }
            busy={proposalBusy}
            error={proposalError}
          />
        )}
        <div className="grid">
          <section>
            <div className="section-head">
              <h3>Today’s weave</h3>
              <span>{data?.today.length ?? 0} sessions</span>
            </div>
            {data?.today.length ? (
              data.today.map((block) => (
                <article className="block" key={block.id}>
                  <div className="time">
                    {new Date(block.start_at).toLocaleTimeString([], {
                      hour: "numeric",
                      minute: "2-digit",
                    })}
                  </div>
                  <div className="thread" />
                  <div className="block-body">
                    <div className="tag">
                      {block.technique.replace("_", " ")}
                    </div>
                    <h4>{block.task_title}</h4>
                    <p>{block.reasons?.[0]?.text}</p>
                  </div>
                  <button
                    className="check"
                    onClick={() => setCheckInBlock(block)}
                    aria-label={`Check in about ${block.task_title}`}
                  >
                    <Check size={17} />
                  </button>
                </article>
              ))
            ) : (
              <div className="empty">
                <Sparkles size={22} />
                <h4>Your day is still unwoven.</h4>
                <p>Tap the + in the corner to start a goal.</p>
              </div>
            )}
          </section>
          <section>
            <div className="section-head">
              <h3>Your threads</h3>
              <span>{data?.goals.length ?? 0} active</span>
            </div>
            {data?.goals.map((goal) => (
              <div className="goal-card" key={goal.id}>
                <div className={`thread-dot ${goal.color}`} />
                <div>
                  <h4>{goal.title}</h4>
                  <p>{goal.tasks.length} steps · 6 weeks left</p>
                </div>
                <div className="progress">
                  <span
                    style={{
                      width:
                        (goal.tasks.length
                          ? (goal.tasks.filter((task) => task.status === "done")
                              .length /
                              goal.tasks.length) *
                            100
                          : 0) + "%",
                    }}
                  />
                </div>
              </div>
            ))}
          </section>
        </div>
      </main>
      {checkInBlock && (
        <CheckInModal
          block={checkInBlock}
          onClose={() => setCheckInBlock(null)}
          onSave={(values) => checkIn(checkInBlock, values)}
        />
      )}
    </>,
  );
}
createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
