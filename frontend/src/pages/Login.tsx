import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth";

export default function Login() {
  const { login, user } = useAuth();
  const nav = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (user) {
    nav("/");
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(username, password);
      nav("/");
    } catch {
      setError("Invalid credentials");
    } finally {
      setBusy(false);
    }
  }

  const inputClass =
    "w-full border border-navy-700 rounded px-3 py-2 bg-navy-800 text-white placeholder:text-slate-400 focus:outline-none focus:border-gold";

  return (
    <div className="min-h-screen bg-navy flex flex-col items-center justify-center p-4">
      <div className="text-center mb-8 select-none">
        <h1 className="font-display text-6xl font-bold tracking-widest text-gold leading-none">CRS</h1>
        <p className="mt-2 font-display text-base tracking-[0.2em] text-white uppercase">
          Customer Recognition System
        </p>
      </div>
      <form
        onSubmit={submit}
        className="bg-navy-800 border border-navy-700 p-8 rounded-lg shadow-xl w-full max-w-sm space-y-4"
      >
        <p className="text-xs text-slate-300 uppercase tracking-wide">Staff sign-in</p>
        {error && <div className="text-sm text-red-400">{error}</div>}
        <input
          className={inputClass}
          type="text"
          autoCapitalize="none"
          autoCorrect="off"
          placeholder="Username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          required
        />
        <input
          className={inputClass}
          type="password"
          placeholder="Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
        <button
          disabled={busy}
          className="w-full bg-gold text-navy font-semibold rounded py-2 hover:opacity-90 disabled:opacity-50"
        >
          {busy ? "Signing in..." : "Sign in"}
        </button>
      </form>
      <p className="text-[11px] text-slate-400 mt-6">Educational use only - see PRIVACY.md</p>
    </div>
  );
}
