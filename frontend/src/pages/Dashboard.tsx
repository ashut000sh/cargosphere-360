import { useEffect, useState } from "react";
import { api } from "../api/client";
import { Badge, fmt, Page } from "../components/ui";

export default function Dashboard() {
  const [d, setD] = useState<any>(null);
  useEffect(() => { api("/dashboard/").then(setD); }, []);
  if (!d) return <Page title="Dashboard"><div>Loading…</div></Page>;

  const tiles = [
    ["Active trips", d.active_trips], ["Trips at border", d.trips_at_border],
    ["Packages in warehouse", d.packages_in_warehouse], ["Customs not cleared", d.customs_pending],
    ["Open exceptions", d.open_exceptions], ["Trips with stale GPS", d.stale_gps_trips.length],
  ];
  return (
    <Page title="Operations dashboard">
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        {tiles.map(([k, v]) => (
          <div key={k} className="card"><div className="text-sm text-slate-500">{k}</div><div className="text-3xl font-semibold">{v}</div></div>
        ))}
      </div>
      <div className="grid md:grid-cols-2 gap-4">
        <div className="card">
          <h2 className="font-semibold mb-2">Import bookings by stage</h2>
          <table><tbody>
            {Object.entries(d.bookings_by_status).map(([k, v]) => <tr key={k}><td><Badge value={k} /></td><td className="text-right">{v as number}</td></tr>)}
          </tbody></table>
        </div>
        <div className="card">
          <h2 className="font-semibold mb-2">Latest activity</h2>
          <ul className="text-sm space-y-1">
            {d.recent_events.map((e: any) => <li key={e.id}>{fmt(e.created_at)} — {e.kind_label} {e.location_name && `@ ${e.location_name}`}</li>)}
          </ul>
        </div>
      </div>
      {d.stale_gps_trips.length > 0 && (
        <div className="card text-sm">Stale GPS (no update recently): {d.stale_gps_trips.join(", ")}. Last reported location is shown on each trip.</div>
      )}
    </Page>
  );
}
