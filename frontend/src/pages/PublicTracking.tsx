import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { fmt } from "../components/ui";

export default function PublicTracking() {
  const { token } = useParams();
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    fetch(`/api/track/${token}/`).then(async (r) => (r.ok ? setD(await r.json()) : setErr(true))).catch(() => setErr(true));
  }, [token]);

  return (
    <div className="min-h-screen grid place-items-start justify-center p-4">
      <div className="card w-full max-w-lg mt-8 space-y-3">
        <h1 className="text-xl font-semibold">Shipment tracking</h1>
        {err && <p className="text-red-700">This tracking link is invalid or has expired.</p>}
        {d && <>
          <div><div className="text-sm text-slate-500">Booking</div><div className="font-mono text-lg">{d.booking_number}</div></div>
          <div><div className="text-sm text-slate-500">Current status</div><div className="text-lg font-medium">{d.status}</div></div>
          <div className="text-sm">{d.packages_delivered} of {d.packages} packages delivered</div>
          <ol className="border-l-2 border-blue-200 pl-4 space-y-2">
            {d.timeline.map((e: any, i: number) => <li key={i} className="text-sm"><b>{e.event}</b>{e.location && ` — ${e.location}`}<div className="text-slate-500">{fmt(e.at)}</div></li>)}
          </ol>
          <p className="text-xs text-slate-500">{d.note}</p>
        </>}
      </div>
    </div>
  );
}
