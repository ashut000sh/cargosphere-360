import { FormEvent, useState } from "react";
import { api, errText, login, Me } from "../api/client";

export default function Login({ onLogin }: { onLogin: (m: Me) => void }) {
  const [u, setU] = useState("");
  const [p, setP] = useState("");
  const [err, setErr] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      await login(u, p);
      onLogin(await api<Me>("/users/me/"));
      history.replaceState(null, "", "/");
    } catch (x) { setErr(errText(x)); }
  }

  return (
    <div className="min-h-screen grid place-items-center p-4">
      <form onSubmit={submit} className="card w-full max-w-sm space-y-3">
        <h1 className="text-xl font-semibold">CargoSphere 360</h1>
        <p className="text-sm text-slate-500">Import cargo visibility platform — staff sign in</p>
        <input className="input" placeholder="Username" value={u} onChange={(e) => setU(e.target.value)} autoFocus />
        <input className="input" type="password" placeholder="Password" value={p} onChange={(e) => setP(e.target.value)} />
        {err && <div className="text-sm text-red-700">{err}</div>}
        <button className="btn w-full">Sign in</button>
      </form>
    </div>
  );
}
