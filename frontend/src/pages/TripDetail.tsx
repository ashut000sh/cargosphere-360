import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api, errText, list } from "../api/client";
import { Badge, ErrorBox, fmt, Page } from "../components/ui";

export default function TripDetail() {
  const { id } = useParams();
  const [trip, setTrip] = useState<any>(null);
  const [manifest, setManifest] = useState<any[]>([]);
  const [available, setAvailable] = useState<any[]>([]);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [err, setErr] = useState<string | null>(null);

  const load = () => {
    api(`/trips/${id}/`).then(setTrip);
    api(`/trips/${id}/manifest/`).then(setManifest);
    list("/packages/?status=registered").then(setAvailable);
  };
  useEffect(load, [id]);

  async function assign() {
    try { await api(`/trips/${id}/assign_packages/`, { body: { package_ids: [...picked] } }); setPicked(new Set()); setErr(null); load(); }
    catch (x) { setErr(errText(x)); }
  }
  async function checkpoint(kind: string) {
    try { await api(`/trips/${id}/checkpoint/`, { body: { kind } }); load(); } catch (x) { setErr(errText(x)); }
  }
  const toggle = (pid: string) => { const s = new Set(picked); s.has(pid) ? s.delete(pid) : s.add(pid); setPicked(s); };
  const onTrip = new Set(manifest.map((m) => m.package));

  if (!trip) return <div>Loading…</div>;
  const loc = trip.last_location;
  const byCustomer = manifest.reduce((acc: Record<string, number>, m) => ({ ...acc, [m.customer_name]: (acc[m.customer_name] ?? 0) + 1 }), {});

  return (
    <Page title={`Trip ${trip.trip_number}`} actions={<>
      <button className="btn-light" onClick={() => checkpoint("departed")}>Mark departed</button>
      <button className="btn-light" onClick={() => checkpoint("border_arrived")}>Arrived at border</button>
    </>}>
      <ErrorBox error={err} />
      <div className="card grid md:grid-cols-4 gap-2 text-sm">
        <div><div className="text-slate-500">Truck / driver</div>{trip.truck_plate} · {trip.driver_name}</div>
        <div><div className="text-slate-500">Route</div>{trip.origin} → {trip.border_point}</div>
        <div><div className="text-slate-500">Status</div><Badge value={trip.status} /></div>
        <div><div className="text-slate-500">Last reported location</div>
          {loc ? <>{loc.latitude.toFixed(4)}, {loc.longitude.toFixed(4)} (±{Math.round(loc.accuracy_m ?? 0)} m)<br />{fmt(loc.recorded_at)} {loc.stale && <Badge value="stale" />}
            <br /><a className="text-blue-700" target="_blank" href={`https://www.openstreetmap.org/?mlat=${loc.latitude}&mlon=${loc.longitude}#map=12/${loc.latitude}/${loc.longitude}`}>Open map</a></> : "No GPS received"}
        </div>
        <div className="md:col-span-4 text-xs text-slate-500">GPS shows the vehicle's last reported position only. It is not proof of package location or customs clearance.</div>
      </div>
      <div className="card">
        <h2 className="font-semibold mb-2">Manifest — {manifest.length} packages · {Object.keys(byCustomer).length} customers</h2>
        <table>
          <thead><tr><th>Package</th><th>Booking</th><th>Customer</th><th>Weight</th><th>Loaded</th><th>Unloaded</th></tr></thead>
          <tbody>{manifest.map((m) => (
            <tr key={m.id}><td className="font-mono">{m.package_code}</td><td>{m.booking_number}</td><td>{m.customer_name}</td>
              <td>{m.weight_kg}</td><td>{fmt(m.loaded_at)}</td><td>{fmt(m.unloaded_at)}</td></tr>))}
          </tbody>
        </table>
      </div>
      {["planned", "active"].includes(trip.status) && (
        <div className="card">
          <div className="flex items-center mb-2"><h2 className="font-semibold mr-auto">Add packages (any customer)</h2>
            <button className="btn" disabled={!picked.size} onClick={assign}>Assign {picked.size} to trip</button></div>
          <table>
            <thead><tr><th></th><th>Package</th><th>Booking</th><th>Customer</th><th>Weight</th></tr></thead>
            <tbody>{available.filter((p) => !onTrip.has(p.id)).map((p) => (
              <tr key={p.id}><td><input type="checkbox" checked={picked.has(p.id)} onChange={() => toggle(p.id)} /></td>
                <td className="font-mono">{p.package_code}</td><td>{p.booking_number}</td><td>{p.customer_name}</td><td>{p.weight_kg}</td></tr>))}
            </tbody>
          </table>
        </div>
      )}
    </Page>
  );
}
