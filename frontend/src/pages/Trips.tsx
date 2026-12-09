import { FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errText, list } from "../api/client";
import { Badge, ErrorBox, Field, fmt, Page } from "../components/ui";

export default function Trips() {
  const [rows, setRows] = useState<any[]>([]);
  const [show, setShow] = useState(false);
  const [trucks, setTrucks] = useState<any[]>([]);
  const [drivers, setDrivers] = useState<any[]>([]);
  const [whs, setWhs] = useState<any[]>([]);
  const [form, setForm] = useState<any>({ origin: "Kerung, China", border_point: "Rasuwagadhi" });
  const [err, setErr] = useState<string | null>(null);
  const load = () => list("/trips/").then(setRows);
  useEffect(() => { load(); }, []);
  useEffect(() => {
    if (!show) return;
    list("/trucks/").then(setTrucks); list("/warehouses/").then(setWhs);
    list("/users/").then((u) => setDrivers(u.filter((x: any) => x.role === "driver"))).catch(() => setDrivers([]));
  }, [show]);
  const set = (k: string) => (e: any) => setForm({ ...form, [k]: e.target.value });

  async function create(e: FormEvent) {
    e.preventDefault();
    try { await api("/trips/", { body: form }); setShow(false); load(); } catch (x) { setErr(errText(x)); }
  }

  return (
    <Page title="Trips & consolidation" actions={<button className="btn" onClick={() => setShow(!show)}>Plan trip</button>}>
      {show && (
        <form onSubmit={create} className="card grid md:grid-cols-3 gap-3">
          <Field label="Truck"><select className="input" required defaultValue="" onChange={set("truck")}><option value="" disabled>Select…</option>
            {trucks.map((t) => <option key={t.id} value={t.id}>{t.plate_number} ({t.capacity_kg} kg)</option>)}</select></Field>
          <Field label="Driver"><select className="input" required defaultValue="" onChange={set("driver")}><option value="" disabled>Select…</option>
            {drivers.map((d) => <option key={d.id} value={d.id}>{d.first_name || d.username}</option>)}</select></Field>
          <Field label="Destination warehouse"><select className="input" required defaultValue="" onChange={set("destination_warehouse")}><option value="" disabled>Select…</option>
            {whs.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}</select></Field>
          <Field label="Origin"><input className="input" value={form.origin} onChange={set("origin")} /></Field>
          <Field label="Border point"><input className="input" value={form.border_point} onChange={set("border_point")} /></Field>
          <div className="md:col-span-3"><ErrorBox error={err} /></div>
          <div><button className="btn">Create trip</button></div>
        </form>
      )}
      <div className="card overflow-x-auto">
        <table>
          <thead><tr><th>Trip</th><th>Truck</th><th>Driver</th><th>Packages</th><th>Status</th><th>Last location</th></tr></thead>
          <tbody>{rows.map((t) => (
            <tr key={t.id}>
              <td><Link className="text-blue-700 font-medium" to={`/trips/${t.id}`}>{t.trip_number}</Link></td>
              <td>{t.truck_plate}</td><td>{t.driver_name}</td><td>{t.package_count}</td><td><Badge value={t.status} /></td>
              <td>{t.last_location ? <>{fmt(t.last_location.recorded_at)} {t.last_location.stale && <Badge value="stale" />}</> : "No GPS yet"}</td>
            </tr>))}
          </tbody>
        </table>
      </div>
    </Page>
  );
}
