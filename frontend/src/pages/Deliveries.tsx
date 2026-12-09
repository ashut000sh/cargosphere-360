import { useEffect, useState } from "react";
import { api, errText, list } from "../api/client";
import { Badge, ErrorBox, fmt, Page } from "../components/ui";

export default function Deliveries() {
  const [rows, setRows] = useState<any[]>([]);
  const [customers, setCustomers] = useState<any[]>([]);
  const [customer, setCustomer] = useState("");
  const [inventory, setInventory] = useState<any[]>([]);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [address, setAddress] = useState("");
  const [err, setErr] = useState<string | null>(null);

  const load = () => list("/deliveries/").then(setRows);
  useEffect(() => { load(); list("/customers/").then(setCustomers).catch(() => {}); }, []);
  useEffect(() => { if (customer) api(`/customers/${customer}/inventory/`).then(setInventory).catch(() => setInventory([])); }, [customer]);

  const toggle = (id: string) => { const s = new Set(picked); s.has(id) ? s.delete(id) : s.add(id); setPicked(s); };
  async function create() {
    try { await api("/deliveries/", { body: { customer, address, package_ids: [...picked] } }); setPicked(new Set()); setErr(null); load(); setCustomer(""); }
    catch (x) { setErr(errText(x)); }
  }

  return (
    <Page title="Customer inventory & delivery">
      {customers.length > 0 && (
        <div className="card space-y-3">
          <h2 className="font-semibold">Plan a delivery</h2>
          <select className="input max-w-md" value={customer} onChange={(e) => setCustomer(e.target.value)}>
            <option value="">Select customer…</option>{customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          {customer && <>
            <table>
              <thead><tr><th></th><th>Package</th><th>Booking</th><th>Status</th><th>Location</th></tr></thead>
              <tbody>{inventory.map((p) => (
                <tr key={p.id}><td><input type="checkbox" disabled={!["received", "ready_to_dispatch"].includes(p.status)} checked={picked.has(p.id)} onChange={() => toggle(p.id)} /></td>
                  <td className="font-mono">{p.package_code}</td><td>{p.booking_number}</td><td><Badge value={p.status} /></td><td>{p.storage_location || "—"}</td></tr>))}
              </tbody>
            </table>
            <input className="input" placeholder="Delivery address" value={address} onChange={(e) => setAddress(e.target.value)} />
            <button className="btn" disabled={!picked.size || !address} onClick={create}>Create delivery ({picked.size})</button>
          </>}
          <ErrorBox error={err} />
        </div>
      )}
      <div className="space-y-3">{rows.map((d) => <DeliveryCard key={d.id} d={d} onDone={load} />)}</div>
    </Page>
  );
}

function DeliveryCard({ d, onDone }: { d: any; onDone: () => void }) {
  const [done, setDone] = useState<Set<string>>(new Set());
  const [recipient, setRecipient] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const open = ["planned", "out"].includes(d.status);

  async function complete() {
    const fd = new FormData();
    done.forEach((id) => fd.append("delivered_ids", id));
    fd.append("recipient_name", recipient);
    if (file) fd.append("proof_of_delivery", file);
    try { await api(`/deliveries/${d.id}/complete/`, { form: fd, method: "POST" }); onDone(); } catch (x) { setErr(errText(x)); }
  }
  return (
    <div className="card space-y-2">
      <div className="flex justify-between"><div className="font-semibold">{d.customer_name} — {d.address}</div><Badge value={d.status} /></div>
      <ul className="text-sm">{d.items.map((i: any) => (
        <li key={i.id}>{open ? <input type="checkbox" className="mr-2" onChange={() => { const s = new Set(done); s.has(i.package) ? s.delete(i.package) : s.add(i.package); setDone(s); }} /> : null}
          <span className="font-mono">{i.package_code}</span> {!open && (i.delivered ? "✓ delivered" : "pending")}</li>))}
      </ul>
      {open ? (
        <div className="grid md:grid-cols-3 gap-2">
          <input className="input" placeholder="Recipient name" value={recipient} onChange={(e) => setRecipient(e.target.value)} />
          <input className="input" type="file" accept=".pdf,.jpg,.jpeg,.png" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          <button className="btn" onClick={complete}>Record result</button>
        </div>
      ) : <div className="text-sm text-slate-500">Recipient: {d.recipient_name || "—"} · {fmt(d.completed_at)}</div>}
      <ErrorBox error={err} />
    </div>
  );
}
