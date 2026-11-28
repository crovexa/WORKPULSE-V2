import { FormEvent, useState } from "react";
import { useAuth } from "../auth";

export default function Login() {
  const { login } = useAuth();
  const [email, setEmail] = useState("holder@workpulse.com");
  const [password, setPassword] = useState("Holder@123");
  const [code, setCode] = useState("");
  const [err, setErr] = useState("");

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setErr("");
    try {
      await login(email, password, code);
    } catch (ex: any) {
      setErr(ex.message || "Login failed");
    }
  };

  return (
    <div className="flex items-center justify-center min-h-screen p-6">
      <form
        onSubmit={submit}
        className="glass rounded-3xl p-8 w-full max-w-sm fade-in"
      >
        <div className="flex items-center gap-3 mb-6">
          <img src="/workpulse_logo.png" className="w-11 h-11 rounded-xl" alt="logo" />
          <div>
            <h1 className="text-2xl font-bold accent-text leading-none">WorkPulse</h1>
            <p className="text-xs text-gray-400 uppercase tracking-widest">
              Holder Portal
            </p>
          </div>
        </div>
        <label className="block text-sm text-gray-300 mb-1">Email</label>
        <input
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="w-full mb-3 px-3 py-2 rounded-xl bg-white/5 border border-white/10 focus:border-blue-400 outline-none"
        />
        <label className="block text-sm text-gray-300 mb-1">Password</label>
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="w-full mb-3 px-3 py-2 rounded-xl bg-white/5 border border-white/10 focus:border-blue-400 outline-none"
        />
        <label className="block text-sm text-gray-300 mb-1">
          MFA code (if enabled)
        </label>
        <input
          value={code}
          onChange={(e) => setCode(e.target.value)}
          className="w-full mb-4 px-3 py-2 rounded-xl bg-white/5 border border-white/10 focus:border-blue-400 outline-none"
        />
        {err && <div className="text-red-400 text-sm mb-3">{err}</div>}
        <button className="btn-accent w-full py-2.5 rounded-xl font-semibold text-white">
          Sign in
        </button>
        <p className="text-[11px] text-gray-500 mt-4 text-center">
          Authorized platform-owner access only. Actions are audited.
        </p>
      </form>
    </div>
  );
}