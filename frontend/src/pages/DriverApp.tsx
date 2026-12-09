import { useEffect, useRef, useState } from "react";
import { api, errText, list, Me } from "../api/client";
import { Badge, ErrorBox, fmt } from "../components/ui";

type Point = { client_event_id: string; latitude: number; longitude: number; accuracy_m: number; recorded_at: string };
const QKEY = "cs360_gps_queue";
const readQ = (): Point[] => { try { return JSON.parse(localStorage.getItem(QKEY) || "[]"); } catch { return []; } };
const writeQ = (q: Point[]) => { try { localStorage.setItem(QKEY, JSON.stringify(q)); } catch { /* ignore */ } };

export default function DriverApp({ me }: { me: Me }) {
  const [trips, setTrips] = useState<any[]>([]);
  const [active, setActive] = useState<any>(null);
  const [consent, setConsent] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [last, setLast] = useState<string | null>(null);
  const [queued, setQueued] = useState(readQ().length);
  const [scan, setScan] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const watch = useRef<number | null>(null);

  useEffect(() => { list("/trips/").then((t) => setTrips(t.filter((x: any) => x.status !== "closed"))); }, []);
  useEffect(() => () => stop(), []);

  async function flush(tripId: string) {
    const q = readQ();
    if (!q.length) return;
    try { await api(`/trips/${tripId}/gps/`, { body: q }); writeQ([]); setQueued(0); }
    catch { setQueued(q.length); }  // offline: keep queue, retry on next point
  }

  function start() {
    if (!navigator.geolocation) { setErr("This phone/browser does not support location."); return; }
    setSharing(true);
    watch.current = navigator.geolocation.watchPosition(async (pos) => {
      const pt: Point = {
        client_event_id: crypto.randomUUID(), latitude: +pos.coords.latitude.toFixed(6), longitude: +pos.coords.longitude.toFixed(6),
        accuracy_m: pos.coords.accuracy, recorded_at: new Date(pos.timestamp).toISOString(),
      };
      writeQ([...readQ(), pt]);
      setLast(pt.recorded_at);
      await flush(active.id);
    }, (e) => setErr(`Location error: ${e.message}`), { enableHighAccuracy: true, maximumAge: 60000, timeout: 30000 });
  }
  function stop() {
    if (watch.current !== null) navigator.geolocation.clearWatch(watch.current);
    watch.current = null; setSharing(false);
  }
  async function loadScan() {
    try { const r = await api(`/trips/${active.id}/load_scan/`, { body: { value: scan } }); setMsg(`Loaded ${r.package_code}`); setScan(""); setErr(null); }
    catch (x) { setErr(errText(x)); }
  }

  if (!active) return (
    <div className="space-y-3 max-w-md">
      <h1 className="text-2xl font-semibold">Hi {me.first_name || me.username} — your trips</h1>
      {trips.length === 0 && <div className="card text-sm">No assigned trips.</div>}
      {trips.map((t) => (
        <button key={t.id} className="card w-full text-left" onClick={() => setActive(t)}>
          <div className="font-semibold">{t.trip_number}</div>
          <div className="text-sm text-slate-500">{t.truck_plate} · {t.origin} → {t.border_point}</div>
          <Badge value={t.status} />
        </button>))}
    </div>
  );

  return (
    <div className="space-y-3 max-w-md">
      <button className="text-sm text-blue-700" onClick={() => { stop(); setActive(null); }}>← My trips</button>
      <h1 className="text-xl font-semibold">{active.trip_number}</h1>
      <ErrorBox error={err} />
      <div className="card space-y-2">
        <h2 className="font-semibold">Location sharing</h2>
        <p className="text-sm text-slate-600">
          While this trip is active, your phone's location is sent to CargoSphere 360 so operations can see where the truck last was.
          It is collected only for this assigned trip and stops when you press Stop or leave this screen.
        </p>
        {!sharing ? (
          <>
            <label className="flex gap-2 text-sm"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />I understand and agree to share location for this trip</label>
            <button className="btn w-full" disabled={!consent} onClick={start}>Start sharing</button>
          </>
        ) : <button className="btn w-full bg-red-700" onClick={stop}>Stop sharing</button>}
        <div className="text-sm">Last sent: {fmt(last)} · Waiting to upload: {queued}</div>
      </div>
      <div className="card space-y-2">
        <h2 className="font-semibold">Load packages</h2>
        <input className="input" placeholder="Scan or type QR value" value={scan} onChange={(e) => setScan(e.target.value)} />
        <button className="btn w-full" onClick={loadScan}>Confirm loaded</button>
        {msg && <div className="text-sm text-green-700">{msg}</div>}
      </div>
      <div className="card space-y-2">
        <h2 className="font-semibold">Checkpoints</h2>
        <button className="btn-light w-full" onClick={() => api(`/trips/${active.id}/checkpoint/`, { body: { kind: "departed" } }).then(() => setMsg("Departure recorded"))}>Departed origin</button>
        <button className="btn-light w-full" onClick={() => api(`/trips/${active.id}/checkpoint/`, { body: { kind: "border_arrived" } }).then(() => setMsg("Border arrival recorded"))}>Arrived at border</button>
      </div>
    </div>
  );
}
