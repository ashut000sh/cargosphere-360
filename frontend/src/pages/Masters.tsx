import { FormEvent, useEffect, useState } from "react";
import { api, errText, list } from "../api/client";
import { ErrorBox, Page } from "../components/ui";

type Spec = { path: string; title: string; fields: [string, string][]; show: (r: any) => string };
const SPECS: Spec[] = [
  { path: "/customers/", title: "Customers", fields: [["name", "Name"], ["contact_person", "Contact"], ["phone", "Phone"], ["email", "Email"]], show: (r) => `${r.name} · ${r.phone || ""}` },
  { path: "/suppliers/", title: "Overseas suppliers", fields: [["name", "Name"], ["country", "Country"], ["city", "City"]], show: (r) => `${r.name} · ${r.city || ""} ${r.country}` },
  { path: "/trucks/", title: "Trucks", fields: [["plate_number", "Plate"], ["capacity_kg", "Capacity kg"]], show: (r) => `${r.plate_number} · ${r.capacity_kg} kg` },
  { path: "/warehouses/", title: "Warehouses", fields: [["name", "Name"], ["city", "City"]], show: (r) => `${r.name} · ${r.city}` },
  { path: "/users/", title: "Staff accounts (admin)", fields: [["username", "Username"], ["first_name", "Name"], ["role", "Role (operations/origin/customs/driver/warehouse/delivery)"], ["password", "Password"]], show: (r) => `${r.username} · ${r.role}` },
];

function MasterList({ spec }: { spec: Spec }) {
  const [rows, setRows] = useState<any[] | null>(null);
  const [form, setForm] = useState<any>({});
  const [err, setErr] = useState<string | null>(null);
  const load = () => list(spec.path).then(setRows).catch(() => setRows(null));
  useEffect(() => { load(); }, []);
  if (rows === null) return null;  // no permission
  async function add(e: FormEvent) {
    e.preventDefault();
    try { await api(spec.path, { body: form }); setForm({}); setErr(null); load(); } catch (x) { setErr(errText(x)); }
  }
  return (
    <div className="card space-y-2">
      <h2 className="font-semibold">{spec.title}</h2>
      <form onSubmit={add} className="flex flex-wrap gap-2">
        {spec.fields.map(([k, l]) => <input key={k} className="input md:w-40" placeholder={l} type={k === "password" ? "password" : "text"} value={form[k] ?? ""} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />)}
        <button className="btn">Add</button>
      </form>
      <ErrorBox error={err} />
      <ul className="text-sm divide-y">{rows.map((r) => <li key={r.id} className="py-1">{spec.show(r)}</li>)}</ul>
    </div>
  );
}

export default function Masters() {
  return <Page title="Customers & setup"><div className="grid md:grid-cols-2 gap-4">{SPECS.map((s) => <MasterList key={s.path} spec={s} />)}</div></Page>;
}
