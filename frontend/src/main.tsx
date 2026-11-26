import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { CalendarDays, Check, CircleUserRound, LayoutDashboard, Plus, Sparkles } from "lucide-react";
import "./styles.css";

type Goal = { id: string; title: string; color: string; tasks: { id: string; title: string; est_minutes: number }[] };
type Block = { id: string; task_title: string; goal_title: string; start_at: string; end_at: string; technique: string; reasons: { text: string }[]; status: string };
type Dashboard = { greeting: string; coach_line: string; goals: Goal[]; today: Block[]; llm_mode: string };

function App() {
  const [data, setData] = useState<Dashboard | null>(null);
  useEffect(() => { fetch("/api/v1/dashboard/").then(r => r.ok ? r.json() : null).then(setData).catch(() => setData(null)); }, []);
  return <div className="app"><aside><div className="brand"><span className="brand-mark">✦</span><span>MindWeave</span></div><nav><a className="active"><LayoutDashboard size={18}/>Today</a><a><CalendarDays size={18}/>Calendar</a><a><Sparkles size={18}/>Persona Lens</a><a><CircleUserRound size={18}/>Your Mind</a></nav><div className="aside-foot">Offline-first planning<br/><small>Nothing changes without your approval.</small></div></aside><main><header><div><p className="eyebrow">TODAY · THE LOOM</p><h1>{data?.greeting ?? "Good day."}</h1><p className="coach">“{data?.coach_line ?? "One small start is enough today."}”</p></div><button className="avatar">S</button></header><section className="hero"><div><p className="eyebrow">YOUR THREADS</p><h2>Make progress that fits your mind.</h2><p>MindWeave turns goals into sessions shaped around your energy, focus, and real life.</p></div><button className="primary"><Plus size={17}/> New goal</button></section><div className="grid"><section><div className="section-head"><h3>Today’s weave</h3><span>{data?.today.length ?? 0} sessions</span></div>{data?.today.length ? data.today.map(block => <article className="block" key={block.id}><div className="time">{new Date(block.start_at).toLocaleTimeString([], {hour:"numeric", minute:"2-digit"})}</div><div className="thread"/><div className="block-body"><div className="tag">{block.technique.replace("_", " ")}</div><h4>{block.task_title}</h4><p>{block.reasons?.[0]?.text}</p></div><button className="check"><Check size={17}/></button></article>) : <div className="empty"><Sparkles size={22}/><h4>Your day is still unwoven.</h4><p>Create a goal and let the engine find a kind starting point.</p><button className="primary">Draft my first plan</button></div>}</section><section><div className="section-head"><h3>Your threads</h3><span>{data?.goals.length ?? 0} active</span></div>{data?.goals.map(goal => <div className="goal-card" key={goal.id}><div className={`thread-dot ${goal.color}`}/><div><h4>{goal.title}</h4><p>{goal.tasks.length} steps · 6 weeks left</p></div><div className="progress"><span style={{width:"18%"}}/></div></div>)}<div className="offline"><span>●</span> Offline mode: rule-based replies</div></section></div></main></div>
}
createRoot(document.getElementById("root")!).render(<React.StrictMode><App/></React.StrictMode>);

