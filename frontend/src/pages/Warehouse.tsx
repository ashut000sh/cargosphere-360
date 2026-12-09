import { useEffect, useState } from "react";
import { api, errText, list } from "../api/client";
import { Badge, ErrorBox, fmt, Page } from "../components/ui";

export default function Warehouse() {
  const [trips, setTrips] = useState<any[]>([]);
  const [trip, setTrip] = useState("");
  const [value, setValue] = useState("");
  const [condition, setCondition] = useState("good");
  const [loc, setLoc] = useState("");
  const [log, setLog] = useState<any[]>([]);
  const [exceptions, setExceptions] = useState<any[]>([]);
  const [err, setErr] = useState<string | null>(null);

  const loadEx = () => list("/warehouse-movements/?exceptions=1").then(setExceptions);
  useEffect(() => { list("/trips/").then((t) => setTrips(t.filter((x: any) => ["active", "at_border"].includes(x.status)))); loadEx(); }, []);

  async function receive() {
    try {
      const r = await api("/warehouse-movements/receive_scan/", { body: { trip, value, condition, storage_location: loc } });
      setLog([r, ...log]); setValue(""); setErr(null); loadEx();
    } catch (x) { setErr(errText(x)); }
  }
  async function close() {
    try { const r = await api("/warehouse-movements/close_receiving/", { body: { trip } }); alertMsg(`Receiving closed. Missing packages: ${r.missing}`); loadEx(); }
    catch (x) { setErr(errText(x)); }
  }
  const [note, alertMsg] = useState<string | null>(null);
  async function resolve(id: string) { await api(`/warehouse-movements/${id}/`, { method: "PATCH", body: { resolved: true } }); loadEx(); }

  return (
    <Page title="Nepal warehouse receiving">
      <div className="card space-y-3 max-w-xl">
        <select className="input" value={trip} onChange={(e) => setTrip(e.target.value)}>
          <option value="">Select arriving trip…</option>{trips.map((t) => <option key={t.id} value={t.id}>{t.trip_number} · {t.truck_plate}</option>)}
        </select>
        <input className="input" placeholder="Scan QR value" value={value} onChange={(e) => setValue(e.target.value)} onKeyDown={(e) => e.key === "Enter" && receive()} />
        <div className="grid grid-cols-2 gap-2">
          <select className="input" value={condition} onChange={(e) => setCondition(e.target.value)}><option value="good">Good</option><option value="damaged">Damaged</option></select>
          <input className="input" placeholder="Storage location (e.g. A-03)" value={loc} onChange={(e) => setLoc(e.target.value)} />
        </div>
        <div className="flex gap-2">
          <button className="btn" disabled={!trip || !value} onClick={receive}>Record receipt</button>
          <button className="btn-light" disabled={!trip} onClick={close}>Close receiving (mark unscanned as missing)</button>
        </div>
        <ErrorBox error={err} />
        {note && <div className="text-sm text-green-700">{note}</div>}
        <ul className="text-sm">{log.map((l) => <li key={l.id}><Badge value={l.result} /> {l.package_code ?? l.scanned_value} {l.storage_location}</li>)}</ul>
      </div>
      <div className="card">
        <h2 className="font-semibold mb-2">Open exceptions</h2>
        <table>
          <thead><tr><th>When</th><th>Package / scan</th><th>Result</th><th>Note</th><th></th></tr></thead>
          <tbody>{exceptions.map((e) => (
            <tr key={e.id}><td>{fmt(e.created_at)}</td><td className="font-mono">{e.package_code ?? e.scanned_value}</td><td><Badge value={e.result} /></td><td>{e.note}</td>
              <td><button className="text-blue-700 text-sm" onClick={() => resolve(e.id)}>Mark resolved</button></td></tr>))}
          </tbody>
        </table>
      </div>
    </Page>
  );
}
