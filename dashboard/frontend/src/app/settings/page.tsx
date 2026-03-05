"use client";

import { useState } from "react";
import { Settings, User, Database, Bell, Shield, Key, Save, CheckCircle2 } from "lucide-react";
import toast from "react-hot-toast";

function Section({ title, icon: Icon, children }: {
  title: string; icon: React.ElementType; children: React.ReactNode
}) {
  return (
    <div className="rounded-xl border border-gray-700 bg-gray-800/60 p-6 space-y-4">
      <div className="flex items-center gap-2 border-b border-gray-700 pb-3">
        <Icon className="h-5 w-5 text-violet-400" />
        <h2 className="text-base font-semibold text-white">{title}</h2>
      </div>
      {children}
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-3 items-center gap-4">
      <label className="text-sm text-gray-400 col-span-1">{label}</label>
      <div className="col-span-2">{children}</div>
    </div>
  );
}

const inputCls = "w-full bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:ring-2 focus:ring-violet-500";
const toggleBase = "relative inline-flex h-5 w-9 items-center rounded-full transition-colors cursor-pointer";

export default function SettingsPage() {
  const [profile, setProfile] = useState({ name: "Admin User", email: "admin@demo.com", timezone: "UTC" });
  const [db, setDb] = useState({ url: "postgresql+asyncpg://idp_user:***@localhost:5433/idp_db", poolSize: "10", timeout: "30" });
  const [notif, setNotif] = useState({ email: true, slack: false, failureOnly: true });
  const [security, setSecurity] = useState({ mfa: false, sessionTimeout: "60", apiRateLimit: "1000" });
  const [saved, setSaved] = useState(false);

  function handleSave() {
    toast.success("Settings saved");
    setSaved(true);
    setTimeout(() => setSaved(false), 3000);
  }

  const Toggle = ({ checked, onChange }: { checked: boolean; onChange: () => void }) => (
    <button
      onClick={onChange}
      className={`${toggleBase} ${checked ? "bg-violet-600" : "bg-gray-700"}`}
    >
      <span className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform ${checked ? "translate-x-5" : "translate-x-1"}`} />
    </button>
  );

  return (
    <div className="p-6 space-y-6 max-w-3xl">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Settings className="h-6 w-6 text-violet-400" />
          <h1 className="text-2xl font-bold text-white">Settings</h1>
        </div>
        <button
          onClick={handleSave}
          className="flex items-center gap-2 px-5 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-sm transition"
        >
          {saved ? <><CheckCircle2 className="h-4 w-4" /> Saved</> : <><Save className="h-4 w-4" /> Save Changes</>}
        </button>
      </div>

      {/* Profile */}
      <Section title="Profile" icon={User}>
        <Field label="Full Name">
          <input value={profile.name} onChange={e => setProfile(p => ({ ...p, name: e.target.value }))} className={inputCls} />
        </Field>
        <Field label="Email">
          <input type="email" value={profile.email} onChange={e => setProfile(p => ({ ...p, email: e.target.value }))} className={inputCls} />
        </Field>
        <Field label="Timezone">
          <select value={profile.timezone} onChange={e => setProfile(p => ({ ...p, timezone: e.target.value }))} className={inputCls}>
            {["UTC", "America/New_York", "America/Los_Angeles", "Europe/London", "Asia/Kolkata", "Asia/Tokyo"].map(tz => (
              <option key={tz}>{tz}</option>
            ))}
          </select>
        </Field>
        <Field label="Change Password">
          <button className="px-4 py-2 text-sm border border-gray-600 text-gray-300 hover:border-violet-500 hover:text-white rounded-lg transition">
            Update Password
          </button>
        </Field>
      </Section>

      {/* Database */}
      <Section title="Database" icon={Database}>
        <Field label="Connection URL">
          <input value={db.url} onChange={e => setDb(d => ({ ...d, url: e.target.value }))} className={`${inputCls} font-mono text-xs`} />
        </Field>
        <Field label="Pool Size">
          <input type="number" value={db.poolSize} onChange={e => setDb(d => ({ ...d, poolSize: e.target.value }))} className={inputCls} />
        </Field>
        <Field label="Timeout (s)">
          <input type="number" value={db.timeout} onChange={e => setDb(d => ({ ...d, timeout: e.target.value }))} className={inputCls} />
        </Field>
      </Section>

      {/* Notifications */}
      <Section title="Notifications" icon={Bell}>
        <Field label="Email Alerts">
          <Toggle checked={notif.email} onChange={() => setNotif(n => ({ ...n, email: !n.email }))} />
        </Field>
        <Field label="Slack Alerts">
          <Toggle checked={notif.slack} onChange={() => setNotif(n => ({ ...n, slack: !n.slack }))} />
        </Field>
        <Field label="Failures Only">
          <Toggle checked={notif.failureOnly} onChange={() => setNotif(n => ({ ...n, failureOnly: !n.failureOnly }))} />
        </Field>
      </Section>

      {/* Security */}
      <Section title="Security" icon={Shield}>
        <Field label="Two-Factor Auth">
          <Toggle checked={security.mfa} onChange={() => setSecurity(s => ({ ...s, mfa: !s.mfa }))} />
        </Field>
        <Field label="Session Timeout (min)">
          <input type="number" value={security.sessionTimeout} onChange={e => setSecurity(s => ({ ...s, sessionTimeout: e.target.value }))} className={inputCls} />
        </Field>
        <Field label="API Rate Limit (req/hr)">
          <input type="number" value={security.apiRateLimit} onChange={e => setSecurity(s => ({ ...s, apiRateLimit: e.target.value }))} className={inputCls} />
        </Field>
      </Section>

      {/* API Keys */}
      <Section title="API Keys" icon={Key}>
        <div className="space-y-3">
          {[
            { name: "Production Key", key: "idp_prod_••••••••••••3f9a", created: "Jan 12, 2026" },
            { name: "Development Key", key: "idp_dev_••••••••••••7c2b", created: "Feb 3, 2026" },
          ].map(k => (
            <div key={k.name} className="flex items-center justify-between py-2 border-b border-gray-700 last:border-0">
              <div>
                <p className="text-sm text-white">{k.name}</p>
                <p className="text-xs text-gray-500 font-mono mt-0.5">{k.key}</p>
                <p className="text-xs text-gray-600">Created {k.created}</p>
              </div>
              <button className="text-xs text-red-400 hover:text-red-300 border border-red-800 hover:border-red-600 px-3 py-1.5 rounded-lg transition">
                Revoke
              </button>
            </div>
          ))}
          <button className="mt-2 px-4 py-2 text-sm border border-violet-700 text-violet-300 hover:bg-violet-900/20 rounded-lg transition">
            + Generate New Key
          </button>
        </div>
      </Section>
    </div>
  );
}
