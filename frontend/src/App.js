import { useEffect, useState, useCallback, useRef } from "react";
import "./styles.css";

const API = process.env.REACT_APP_API_URL || "http://localhost:5000/api";

// ── Toast ─────────────────────────────────────────────────────────────────────
let _tid = 0;
function useToast() {
  const [toasts, setToasts] = useState([]);
  const push = useCallback((msg, type = "info") => {
    const id = ++_tid;
    setToasts(t => [...t, { id, msg, type }]);
    setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 4500);
  }, []);
  return { toasts, push };
}

// ── Helpers ───────────────────────────────────────────────────────────────────
const Spinner = () => <span className="spinner" />;
const Badge   = ({ status }) => (
  <span className={`badge badge-${(status||"pending").toLowerCase()}`}>{status||"pending"}</span>
);

function StatsBar({ stats, schedulerStatus }) {
  const items = [
    { label: "Total",   value: stats.total,   cls: "stat-total"   },
    { label: "Pending", value: stats.pending, cls: "stat-pending" },
    { label: "Sent",    value: stats.sent,    cls: "stat-sent"    },
    { label: "Failed",  value: stats.failed,  cls: "stat-failed"  },
  ];
  return (
    <div className="stats-row">
      <div className="stats-bar">
        {items.map(s => (
          <div key={s.label} className={`stat-card ${s.cls}`}>
            <span className="stat-value">{s.value ?? 0}</span>
            <span className="stat-label">{s.label}</span>
          </div>
        ))}
      </div>
      <div className={`scheduler-badge ${schedulerStatus.running ? "active" : "inactive"}`}>
        <span className="scheduler-dot" />
        <div>
          <div className="scheduler-title">Auto-Scheduler</div>
          <div className="scheduler-sub">
            {schedulerStatus.running
              ? `Next: ${schedulerStatus.next_run
                  ? new Date(schedulerStatus.next_run).toLocaleTimeString()
                  : "–"}`
              : "Offline"}
          </div>
        </div>
      </div>
    </div>
  );
}

// ── Api Fetch Helper ──────────────────────────────────────────────────────────
async function apiFetch(url, options = {}, token = null, onUnauthorized = null) {
  const headers = { ...(options.headers || {}) };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (options.body && !(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(url, { ...options, headers });
  if (res.status === 401 && onUnauthorized) {
    onUnauthorized();
  }
  return res;
}

// ── Auth Wall (Login/Signup) ──────────────────────────────────────────────────
function AuthWall({ onLogin, push }) {
  const [isRegister, setIsRegister] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!username.trim() || !password.trim()) {
      push("Username and password are required.", "error");
      return;
    }
    setLoading(true);
    const endpoint = isRegister ? "register" : "login";
    try {
      const res = await fetch(`${API}/auth/${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password })
      });
      const data = await res.json();
      setLoading(false);
      if (res.ok) {
        if (isRegister) {
          push("Registration successful! Please sign in.", "success");
          setIsRegister(false);
          setPassword("");
        } else {
          push(`Welcome back, ${data.user.username}!`, "success");
          onLogin(data.token, data.user);
        }
      } else {
        push(data.error || "Authentication failed.", "error");
      }
    } catch {
      setLoading(false);
      push("Cannot connect to backend server.", "error");
    }
  };

  return (
    <div className="auth-container">
      <div className="auth-card">
        <div className="auth-logo">🤖</div>
        <h2>{isRegister ? "Create Account" : "Sign In to JobApplyBot"}</h2>
        <form onSubmit={handleSubmit}>
          <label className="form-label">
            <span>Username</span>
            <input type="text" value={username} onChange={e => setUsername(e.target.value)} required />
          </label>
          <label className="form-label mt-12">
            <span>Password</span>
            <input type="password" value={password} onChange={e => setPassword(e.target.value)} required />
          </label>
          <button type="submit" className="btn btn-primary w-full mt-24" disabled={loading}>
            {loading ? <Spinner /> : isRegister ? "Sign Up" : "Sign In"}
          </button>
        </form>
        <div className="auth-footer mt-12">
          {isRegister ? (
            <button className="btn-link" onClick={() => setIsRegister(false)}>
              Already have an account? Sign In
            </button>
          ) : (
            <button className="btn-link" onClick={() => setIsRegister(true)}>
              Don't have an account? Register Here
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

// ── Add/Edit Modal ────────────────────────────────────────────────────────────
const EMPTY_FORM = {
  company_name:"", hr_name:"Hiring Manager", hr_email:"",
  job_title:"", skills:"", portal:"", job_link:"",
  apply_date: new Date().toISOString().slice(0,10),
  apply_time:"09:00", notes:"",
};

function AppModal({ initial, apiFetch, onClose, onSaved, push }) {
  const isEdit = !!initial?.id;
  const [form, setForm] = useState(isEdit ? { ...initial } : { ...EMPTY_FORM });
  const [saving, setSaving] = useState(false);

  const set = (k, v) => setForm(f => ({ ...f, [k]: v }));

  const save = async () => {
    if (!form.company_name?.trim()) { push("Company name is required.", "error"); return; }
    if (!form.hr_email?.trim())     { push("HR Email is required.", "error");     return; }
    if (!form.job_title?.trim())    { push("Job Title is required.", "error");    return; }
    setSaving(true);
    const url    = isEdit ? `${API}/applications/${initial.id}` : `${API}/applications`;
    const method = isEdit ? "PUT" : "POST";
    const res    = await apiFetch(url, {
      method,
      body: JSON.stringify(form),
    });
    const data = await res.json();
    setSaving(false);
    if (res.ok) { push(isEdit ? "Updated!" : "Application added!", "success"); onSaved(); onClose(); }
    else push(data.error || "Failed.", "error");
  };

  const FIELDS = [
    { key:"company_name", label:"Company Name *",          span:1 },
    { key:"hr_name",      label:"HR Contact Person",       span:1 },
    { key:"hr_email",     label:"HR Email *", type:"email",span:1 },
    { key:"job_title",    label:"Job Title *",             span:1 },
    { key:"skills",       label:"Key Skills (comma-sep)",  span:2 },
    { key:"portal",       label:"Job Portal / Source",     span:1 },
    { key:"job_link",     label:"Job Link (URL)",          span:1 },
    { key:"apply_date",   label:"Apply Date", type:"date", span:1 },
    { key:"apply_time",   label:"Apply Time", type:"time", span:1 },
    { key:"notes",        label:"Notes / Remarks",         span:2 },
  ];

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal modal-wide" onClick={e => e.stopPropagation()}>
        <div className="modal-header">
          <h3>{isEdit ? `Edit — ${initial.company_name}` : "➕ Add New Application"}</h3>
          <button className="icon-btn" onClick={onClose}>✕</button>
        </div>
        <div className="modal-body">
          <div className="form-grid-2">
            {FIELDS.map(({ key, label, type = "text", span }) => (
              <label key={key} className="form-label" style={{ gridColumn: `span ${span}` }}>
                <span>{label}</span>
                <input
                  type={type}
                  value={form[key] || ""}
                  onChange={e => set(key, e.target.value)}
                  placeholder={label.replace(" *", "")}
                />
              </label>
            ))}
          </div>
        </div>
        <div className="modal-footer">
          <button className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" onClick={save} disabled={saving}>
            {saving ? <Spinner /> : isEdit ? "💾 Save Changes" : "➕ Add Application"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Preview Modal ─────────────────────────────────────────────────────────────
function PreviewModal({ appId, companyName, apiFetch, onClose, push }) {
  const [preview, setPreview] = useState(null);
  useEffect(() => {
    apiFetch(`${API}/preview/${appId}`)
      .then(r => r.json())
      .then(d => { if (d.error) push(d.error, "error"); else setPreview(d); })
      .catch(() => push("Preview failed.", "error"));
  }, [appId, apiFetch, push]);
  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal modal-wide" onClick={e => e.stopPropagation()}>
        <div className="modal-header">
          <h3>👁 Email Preview — {companyName}</h3>
          <button className="icon-btn" onClick={onClose}>✕</button>
        </div>
        <div className="modal-body">
          {!preview ? <div className="empty-state"><Spinner /></div> : (
            <>
              <div className="preview-subject">
                <span className="preview-label">Subject</span>
                <strong>{preview.subject}</strong>
              </div>
              <div className="preview-body">
                <span className="preview-label">Body</span>
                <pre>{preview.body}</pre>
              </div>
            </>
          )}
        </div>
        <div className="modal-footer">
          <button className="btn btn-ghost" onClick={onClose}>Close</button>
        </div>
      </div>
    </div>
  );
}

// ── Template Editor ───────────────────────────────────────────────────────────
function TemplateEditor({ apiFetch, push }) {
  const [tpl, setTpl] = useState({ subject: "", body: "" });
  const [saving, setSaving] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (open) {
      apiFetch(`${API}/template`).then(r => r.json()).then(setTpl).catch(() => {});
    }
  }, [open, apiFetch]);

  const save = async () => {
    setSaving(true);
    const res  = await apiFetch(`${API}/template`, { method:"POST", body:JSON.stringify(tpl) });
    const data = await res.json();
    setSaving(false);
    push(data.message || "Saved!", "success");
  };

  return (
    <div className="card">
      <div className="card-header clickable" onClick={() => setOpen(o => !o)}>
        <h2>✉️ Email Template</h2>
        <span className="chevron">{open ? "▲" : "▼"}</span>
      </div>
      {open && (
        <div className="card-body">
          <p className="hint">
            Placeholders: <code>{"{company_name}"}</code> <code>{"{job_title}"}</code>{" "}
            <code>{"{hr_name}"}</code> <code>{"{job_description_keywords}"}</code>{" "}
            <code>{"{signature}"}</code>
          </p>
          <label className="form-label"><span>Subject</span>
            <input value={tpl.subject} onChange={e => setTpl({ ...tpl, subject: e.target.value })} />
          </label>
          <label className="form-label mt-12"><span>Body</span>
            <textarea rows={14} value={tpl.body} onChange={e => setTpl({ ...tpl, body: e.target.value })} />
          </label>
          <div className="mt-12">
            <button className="btn btn-primary" onClick={save} disabled={saving}>
              {saving ? <Spinner /> : "💾 Save Template"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Settings Panel ────────────────────────────────────────────────────────────
function SettingsPanel({ apiFetch, push }) {
  const [cfg, setCfg] = useState({ sender_email:"", app_password:"", smtp_host:"smtp.gmail.com", smtp_port:587, signature:"", resume_filename:"", has_resume:false });
  const [saving, setSaving] = useState(false);
  const [open, setOpen] = useState(false);
  const [uploading, setUploading] = useState(false);

  const loadConfig = useCallback(() => {
    apiFetch(`${API}/config`)
      .then(r => r.json())
      .then(setCfg)
      .catch(() => {});
  }, [apiFetch]);

  useEffect(() => {
    if (open) {
      loadConfig();
    }
  }, [open, loadConfig]);

  const save = async () => {
    setSaving(true);
    const res  = await apiFetch(`${API}/config`, { method:"POST", body:JSON.stringify(cfg) });
    const data = await res.json();
    setSaving(false);
    if (res.ok) push(data.message, "success"); else push(data.error || "Failed.", "error");
  };

  const uploadResume = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    setUploading(true);
    const form = new FormData();
    form.append("resume", file);
    const res = await apiFetch(`${API}/user/resume`, {
      method: "POST",
      body: form
    });
    const data = await res.json();
    setUploading(false);
    if (res.ok) {
      push(data.message, "success");
      loadConfig();
    } else {
      push(data.error || "Resume upload failed.", "error");
    }
  };

  return (
    <div className="card">
      <div className="card-header clickable" onClick={() => setOpen(o => !o)}>
        <h2>⚙️ User Configuration & SMTP Settings</h2>
        <span className="chevron">{open ? "▲" : "▼"}</span>
      </div>
      {open && (
        <div className="card-body">
          <div className="form-grid">
            <label className="form-label"><span>Gmail Address</span>
              <input type="email" value={cfg.sender_email||""} onChange={e => setCfg({...cfg, sender_email:e.target.value})} />
            </label>
            <label className="form-label"><span>Gmail App Password</span>
              <input type="password" value={cfg.app_password||""} placeholder="16-char app password"
                onChange={e => setCfg({...cfg, app_password:e.target.value})} />
            </label>
            <label className="form-label"><span>SMTP Host</span>
              <input value={cfg.smtp_host||""} onChange={e => setCfg({...cfg, smtp_host:e.target.value})} />
            </label>
            <label className="form-label"><span>SMTP Port</span>
              <input type="number" value={cfg.smtp_port||""} onChange={e => setCfg({...cfg, smtp_port:e.target.value})} />
            </label>
            
            <label className="form-label" style={{gridColumn:"1/-1"}}>
              <span>PDF Resume Upload</span>
              <div className="resume-upload-zone" style={{display:"flex", alignItems:"center", marginTop:"8px"}}>
                <input type="file" accept=".pdf" onChange={uploadResume} style={{display:"none"}} id="resume-upload-input" />
                <label htmlFor="resume-upload-input" className="btn btn-ghost" style={{cursor:"pointer", display:"inline-block", border:"1px dashed var(--border)"}}>
                  {uploading ? <Spinner /> : "📎 Choose PDF Resume"}
                </label>
                <span style={{marginLeft:"12px", fontSize:"14px", color:"var(--text-muted)"}}>
                  {cfg.has_resume ? `✅ Uploaded: ${cfg.resume_filename}` : "❌ No resume uploaded yet (PDF required)"}
                </span>
              </div>
            </label>
            
            <label className="form-label" style={{gridColumn:"1/-1"}}><span>Email Signature</span>
              <textarea rows={4} value={cfg.signature||""} onChange={e => setCfg({...cfg, signature:e.target.value})} placeholder="Signature appended to emails" />
            </label>
          </div>
          <div className="mt-12">
            <button className="btn btn-primary" onClick={save} disabled={saving}>
              {saving ? <Spinner /> : "💾 Save Settings"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}


// ── Main App ──────────────────────────────────────────────────────────────────
export default function App() {
  const { toasts, push } = useToast();
  const [token, setToken] = useState(() => localStorage.getItem("token"));
  const [user, setUser] = useState(() => {
    try {
      const u = localStorage.getItem("user");
      return u ? JSON.parse(u) : null;
    } catch {
      return null;
    }
  });

  const [rows, setRows]               = useState([]);
  const [stats, setStats]             = useState({});
  const [schedulerStatus, setScheduler] = useState({ running: false, next_run: null });
  const [loading, setLoading]         = useState(true);
  const [filter, setFilter]           = useState("all");

  const [showAdd,     setShowAdd]     = useState(false);
  const [editRow,     setEditRow]     = useState(null);
  const [previewId,   setPreviewId]   = useState(null);
  const [previewComp, setPreviewComp] = useState("");

  const [uploadLoading, setUploadLoading] = useState(false);
  const [sendingId,     setSendingId]     = useState(null);
  const [deletingId,    setDeletingId]    = useState(null);
  const [sendingAll,    setSendingAll]    = useState(false);
  const pollRef = useRef(null);

  // ── Logout helper ───────────────────────────────────────────────────────────
  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    push("Session expired. Please log in again.", "error");
  }, [push]);

  // ── Authenticated Fetch Wrapper ─────────────────────────────────────────────
  const authedFetch = useCallback((url, options = {}) => {
    return apiFetch(url, options, token, logout);
  }, [token, logout]);

  // ── Data load ───────────────────────────────────────────────────────────────
  const loadData = useCallback(async (silent = false) => {
    if (!token) return;
    if (!silent) setLoading(true);
    try {
      const [rApps, rStats, rSched] = await Promise.all([
        authedFetch(`${API}/applications`).then(r => r.ok ? r.json() : []),
        authedFetch(`${API}/stats`).then(r => r.ok ? r.json() : {}),
        authedFetch(`${API}/scheduler/status`).then(r => r.ok ? r.json() : { running: false, next_run: null }),
      ]);
      setRows(Array.isArray(rApps) ? rApps : []);
      setStats(rStats || {});
      setScheduler(rSched || { running: false, next_run: null });
    } catch {
      if (!silent) push("Cannot reach backend on port 5000. Is it running?", "error");
    }
    if (!silent) setLoading(false);
  }, [authedFetch, token, push]);

  // Initial load
  useEffect(() => { 
    if (token) {
      loadData(); 
    }
  }, [loadData, token]);

  // Auto-poll every 10 seconds (silent refresh so table updates in real-time)
  useEffect(() => {
    if (!token) return;
    pollRef.current = setInterval(() => loadData(true), 10000);
    return () => clearInterval(pollRef.current);
  }, [loadData, token]);

  // ── CSV Upload ──────────────────────────────────────────────────────────────
  const uploadCsv = async e => {
    const file = e.target.files[0];
    if (!file) return;
    setUploadLoading(true);
    const form = new FormData();
    form.append("csv", file);
    const res  = await authedFetch(`${API}/upload-csv`, { method:"POST", body:form });
    const data = await res.json();
    setUploadLoading(false);
    if (res.ok) { push(data.message, "success"); loadData(); }
    else push(data.error || "Upload failed.", "error");
    e.target.value = "";
  };

  // ── Send one ────────────────────────────────────────────────────────────────
  const sendOne = async row => {
    setSendingId(row.id);
    const res  = await authedFetch(`${API}/send-one/${row.id}`, { method:"POST" });
    const data = await res.json();
    setSendingId(null);
    if (res.ok) push(`✅ Email sent to ${row.company_name}!`, "success");
    else push(`❌ ${data.error || "Failed."}`, "error");
    loadData(true);
  };

  // ── Send all / due ──────────────────────────────────────────────────────────
  const sendBulk = async path => {
    setSendingAll(true);
    const res  = await authedFetch(`${API}/${path}`, { method:"POST" });
    const data = await res.json();
    setSendingAll(false);
    push(`Sent: ${data.sent}  |  Failed: ${data.failed}`, data.failed > 0 ? "error" : "success");
    if (data.errors?.length) data.errors.slice(0,3).forEach(e => push(e, "error"));
    loadData(true);
  };

  // ── Delete ──────────────────────────────────────────────────────────────────
  const deleteRow = async row => {
    if (!window.confirm(`Delete application for ${row.company_name}?`)) return;
    setDeletingId(row.id);
    const res  = await authedFetch(`${API}/applications/${row.id}`, { method:"DELETE" });
    const data = await res.json();
    setDeletingId(null);
    if (res.ok) { push("Deleted.", "info"); loadData(true); }
    else push(data.error || "Delete failed.", "error");
  };

  const handleLogin = (newToken, newUser) => {
    setToken(newToken);
    setUser(newUser);
    localStorage.setItem("token", newToken);
    localStorage.setItem("user", JSON.stringify(newUser));
  };

  const handleLogout = () => {
    setToken(null);
    setUser(null);
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    push("Logged out successfully.", "info");
  };

  if (!token) {
    return (
      <div className="app-shell">
        <div className="toast-container">
          {toasts.map(t => <div key={t.id} className={`toast toast-${t.type}`}>{t.msg}</div>)}
        </div>
        <AuthWall onLogin={handleLogin} push={push} />
      </div>
    );
  }

  const filteredRows = rows.filter(r => filter === "all" || (r.status||"pending").toLowerCase() === filter);

  return (
    <div className="app-shell">
      {/* Toasts */}
      <div className="toast-container">
        {toasts.map(t => <div key={t.id} className={`toast toast-${t.type}`}>{t.msg}</div>)}
      </div>

      {/* Header */}
      <header className="topbar">
        <div className="topbar-left">
          <div className="topbar-icon">🤖</div>
          <div>
            <h1>JobApplyBot</h1>
            <p>PostgreSQL · Auto-Scheduler · Bulk Email System</p>
          </div>
        </div>
        <div className="topbar-right" style={{gap:"12px"}}>
          <div style={{display:"flex", alignItems:"center", marginRight:"12px"}}>
            <span style={{color:"var(--text-muted)", fontSize:"14px"}}>Welcome, <strong>{user?.username}</strong></span>
          </div>
          <label className="btn btn-upload">
            {uploadLoading ? <Spinner /> : "📂 Import CSV"}
            <input type="file" accept=".csv" onChange={uploadCsv} hidden />
          </label>
          <button className="btn btn-add" onClick={() => setShowAdd(true)}>➕ Add Job</button>
          <button className="btn btn-success" onClick={() => sendBulk("send-due")} disabled={sendingAll}>
            {sendingAll ? <Spinner /> : "⏰ Send Due"}
          </button>
          <button className="btn btn-primary" onClick={() => sendBulk("send-all-now")} disabled={sendingAll}>
            {sendingAll ? <Spinner /> : "🚀 Send All Now"}
          </button>
          <button className="btn btn-ghost" onClick={handleLogout}>Logout</button>
        </div>
      </header>

      {/* Stats + Scheduler Badge */}
      <StatsBar stats={stats} schedulerStatus={schedulerStatus} />

      {/* Table */}
      <div className="card table-card">
        <div className="card-header">
          <h2>📋 Applications</h2>
          <div className="filter-tabs">
            {["all","pending","sent","failed"].map(f => (
              <button key={f}
                className={`filter-tab ${filter === f ? "active" : ""}`}
                onClick={() => setFilter(f)}>
                {f.charAt(0).toUpperCase() + f.slice(1)}
                {f !== "all" && stats[f] > 0 && <span className="tab-count">{stats[f]}</span>}
              </button>
            ))}
          </div>
        </div>

        <div className="table-scroll">
          {loading ? (
            <div className="empty-state"><Spinner /><p>Loading from database...</p></div>
          ) : filteredRows.length === 0 ? (
            <div className="empty-state">
              <span className="empty-icon">{rows.length === 0 ? "📭" : "🔍"}</span>
              <p>{rows.length === 0
                ? "No applications yet. Import a CSV or click ➕ Add Job."
                : `No ${filter} applications.`}
              </p>
              {rows.length === 0 && (
                <button className="btn btn-primary mt-12" onClick={() => setShowAdd(true)}>
                  ➕ Add Your First Job
                </button>
              )}
            </div>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>Company</th>
                  <th>HR Email</th>
                  <th>Job Title</th>
                  <th>Skills</th>
                  <th>Portal</th>
                  <th>Schedule</th>
                  <th>Status</th>
                  <th>Sent At</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredRows.map(row => (
                  <tr key={row.id} className={`row-${(row.status||"pending").toLowerCase()}`}>
                    <td className="td-num">{row.id}</td>
                    <td>
                      <strong>{row.company_name}</strong>
                      <br /><small className="muted">{row.hr_name}</small>
                    </td>
                    <td className="td-email">{row.hr_email}</td>
                    <td>{row.job_title}</td>
                    <td className="td-skills">
                      {(row.skills||"").split(",").filter(Boolean).slice(0,3).map(s => (
                        <span key={s} className="skill-tag">{s.trim()}</span>
                      ))}
                    </td>
                    <td><span className="portal-tag">{row.portal || "—"}</span></td>
                    <td className="td-schedule">
                      {row.apply_date}<br />
                      <small className="muted">{row.apply_time}</small>
                    </td>
                    <td>
                      <Badge status={row.status} />
                      {row.error_msg && (
                        <span className="error-tip" title={row.error_msg}>⚠</span>
                      )}
                    </td>
                    <td className="td-schedule">
                      {row.sent_at
                        ? new Date(row.sent_at).toLocaleString("en-IN", { hour12:true, hour:"2-digit", minute:"2-digit", day:"2-digit", month:"short" })
                        : "—"}
                    </td>
                    <td>
                      <div className="action-row">
                        <button className="icon-btn" title="Preview email"
                          onClick={() => { setPreviewId(row.id); setPreviewComp(row.company_name); }}>👁</button>
                        <button className="icon-btn" title="Edit" onClick={() => setEditRow(row)}>✏️</button>
                        <button className="icon-btn icon-btn-send" title="Send now"
                          onClick={() => sendOne(row)} disabled={sendingId === row.id}>
                          {sendingId === row.id ? <Spinner /> : "📨"}
                        </button>
                        <button className="icon-btn icon-btn-danger" title="Delete"
                          onClick={() => deleteRow(row)} disabled={deletingId === row.id}>
                          {deletingId === row.id ? <Spinner /> : "🗑"}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* Template + Settings */}
      <TemplateEditor apiFetch={authedFetch} push={push} />
      <SettingsPanel  apiFetch={authedFetch} push={push} />

      {/* Modals */}
      {showAdd  && <AppModal apiFetch={authedFetch} onClose={() => setShowAdd(false)} onSaved={() => loadData(true)} push={push} />}
      {editRow  && <AppModal apiFetch={authedFetch} initial={editRow} onClose={() => setEditRow(null)} onSaved={() => loadData(true)} push={push} />}
      {previewId && <PreviewModal apiFetch={authedFetch} appId={previewId} companyName={previewComp} onClose={() => setPreviewId(null)} push={push} />}
    </div>
  );
}

