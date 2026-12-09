import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api, auth, errText, list } from "../api/client";
import { Badge, ErrorBox, fmt, Page } from "../components/ui";

async function openQr(id: string) {
  const res = await fetch(`/api/packages/${id}/qr/`, { headers: { Authorization: `Bearer ${auth.token}` } });
  window.open(URL.createObjectURL(await res.blob()), "_blank");
}

export default function BookingDetail() {
  const { id } = useParams();
  const [b, setB] = useState<any>(null);
  const [pkgs, setPkgs] = useState<any[]>([]);
  const [events, setEvents] = useState<any[]>([]);
  const [count, setCount] = useState(1);
  const [weight, setWeight] = useState("");
  const [link, setLink] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = () => {
    api(`/bookings/${id}/`).then(setB);
    list(`/packages/?booking=${id}`).then(setPkgs);
    api(`/bookings/${id}/timeline/`).then(setEvents);
  };
  useEffect(load, [id]);

  async function register() {
    try { await api("/packages/bulk_register/", { body: { booking: id, count, weight_kg: weight || 0 } }); load(); setErr(null); }
    catch (x) { setErr(errText(x)); }
  }
  async function makeLink() {
    const r = await api(`/bookings/${id}/tracking_link/`, { method: "POST" });
    setLink(`${location.origin}/track/${r.token}`);
  }

  if (!b) return <div>Loading…</div>;
  return (
    <Page title={`Booking ${b.booking_number}`} actions={<>
      <button className="btn-light" onClick={makeLink}>Create tracking link</button>
      <button className="btn-light" onClick={() => api(`/bookings/${id}/revoke_links/`, { method: "POST" }).then(() => setLink(null))}>Revoke links</button>
    </>}>
      {link && <div className="card text-sm break-all">Customer tracking link (one booking only): <a className="text-blue-700" href={link}>{link}</a></div>}
      <div className="card grid md:grid-cols-4 gap-2 text-sm">
        <div><div className="text-slate-500">Customer</div>{b.customer_name}</div>
        <div><div className="text-slate-500">Supplier</div>{b.supplier_name}</div>
        <div><div className="text-slate-500">Route</div>{b.origin} → {b.nepal_destination}</div>
        <div><div className="text-slate-500">Status</div><Badge value={b.status} /></div>
        <div className="md:col-span-4"><div className="text-slate-500">Goods</div>{b.goods_description}</div>
      </div>
      <div className="card space-y-3">
        <div className="flex flex-wrap items-end gap-2">
          <h2 className="font-semibold mr-auto">Packages ({pkgs.length}/{b.expected_packages})</h2>
          <input className="input w-24" type="number" min={1} value={count} onChange={(e) => setCount(+e.target.value)} />
          <input className="input w-32" placeholder="kg each" value={weight} onChange={(e) => setWeight(e.target.value)} />
          <button className="btn" onClick={register}>Register packages</button>
        </div>
        <ErrorBox error={err} />
        <table>
          <thead><tr><th>Code</th><th>Weight</th><th>Condition</th><th>Status</th><th>Location</th><th></th></tr></thead>
          <tbody>{pkgs.map((p) => (
            <tr key={p.id}><td className="font-mono">{p.package_code}</td><td>{p.weight_kg} kg</td><td><Badge value={p.condition} /></td>
              <td><Badge value={p.status} /></td><td>{p.storage_location || "—"}</td>
              <td><button className="text-blue-700 text-sm" onClick={() => openQr(p.id)}>QR label</button></td></tr>))}
          </tbody>
        </table>
      </div>
      <div className="card">
        <h2 className="font-semibold mb-2">Verified timeline</h2>
        <ul className="text-sm space-y-1">{events.map((e) => (
          <li key={e.id}>{fmt(e.created_at)} — {e.kind_label}{e.location_name && ` @ ${e.location_name}`}{e.note && ` (${e.note})`}{!e.customer_visible && <span className="badge ml-2">internal</span>}</li>))}
        </ul>
      </div>
    </Page>
  );
}
