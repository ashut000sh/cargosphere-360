import { FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errText, list } from "../api/client";
import { Badge, ErrorBox, Field, fmt, Page } from "../components/ui";

export default function Bookings() {
  const [rows, setRows] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [show, setShow] = useState(false);
  const [customers, setCustomers] = useState<any[]>([]);
  const [suppliers, setSuppliers] = useState<any[]>([]);
  const [form, setForm] = useState<any>({ origin: "Guangzhou, China", nepal_destination: "Kathmandu", expected_packages: 1 });
  const [err, setErr] = useState<string | null>(null);

  const load = () => list(`/bookings/?q=${encodeURIComponent(q)}`).then(setRows);
  useEffect(() => { load(); }, [q]);
  useEffect(() => {
    if (show) { list("/customers/").then(setCustomers); list("/suppliers/").then(setSuppliers); }
  }, [show]);

  async function create(e: FormEvent) {
    e.preventDefault();
    try { await api("/bookings/", { body: form }); setShow(false); setErr(null); load(); }
    catch (x) { setErr(errText(x)); }
  }
  const set = (k: string) => (e: any) => setForm({ ...form, [k]: e.target.value });

  return (
    <Page title="Import bookings" actions={<button className="btn" onClick={() => setShow(!show)}>New import booking</button>}>
      {show && (
        <form onSubmit={create} className="card grid md:grid-cols-3 gap-3">
          <Field label="Customer"><select className="input" onChange={set("customer")} required defaultValue="">
            <option value="" disabled>Select…</option>{customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
          <Field label="Overseas supplier"><select className="input" onChange={set("supplier")} required defaultValue="">
            <option value="" disabled>Select…</option>{suppliers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
          <Field label="Origin"><input className="input" value={form.origin} onChange={set("origin")} /></Field>
          <Field label="Nepal destination"><input className="input" value={form.nepal_destination} onChange={set("nepal_destination")} /></Field>
          <Field label="Expected packages"><input className="input" type="number" min={1} value={form.expected_packages} onChange={set("expected_packages")} /></Field>
          <Field label="Shipping reference"><input className="input" onChange={set("shipping_reference")} /></Field>
          <Field label="Total weight (kg)"><input className="input" type="number" step="0.01" onChange={set("total_weight_kg")} /></Field>
          <Field label="Total volume (cbm)"><input className="input" type="number" step="0.001" onChange={set("total_volume_cbm")} /></Field>
          <Field label="Goods description"><input className="input" required onChange={set("goods_description")} /></Field>
          <div className="md:col-span-3"><ErrorBox error={err} /></div>
          <div><button className="btn">Create booking</button></div>
        </form>
      )}
      <input className="input max-w-md" placeholder="Search booking number, customer or package code" value={q} onChange={(e) => setQ(e.target.value)} />
      <div className="card overflow-x-auto">
        <table>
          <thead><tr><th>Booking</th><th>Customer</th><th>Supplier</th><th>Origin</th><th>Packages</th><th>Status</th><th>Created</th></tr></thead>
          <tbody>{rows.map((b) => (
            <tr key={b.id}>
              <td><Link className="text-blue-700 font-medium" to={`/bookings/${b.id}`}>{b.booking_number}</Link></td>
              <td>{b.customer_name}</td><td>{b.supplier_name}</td><td>{b.origin}</td>
              <td>{b.package_count}/{b.expected_packages}</td><td><Badge value={b.status} /></td><td>{fmt(b.created_at)}</td>
            </tr>))}
          </tbody>
        </table>
      </div>
    </Page>
  );
}
