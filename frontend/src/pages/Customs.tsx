import { useEffect, useState } from "react";
import { api, errText, list } from "../api/client";
import { Badge, ErrorBox, fmt, Page } from "../components/ui";

const STATUSES = ["pending", "submitted", "under_review", "query", "charges_pending", "cleared", "on_hold"];

export default function Customs() {
  const [rows, setRows] = useState<any[]>([]);
  const [sel, setSel] = useState<any>(null);
  const [status, setStatus] = useState("submitted");
  const [evidence, setEvidence] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const load = () => list("/customs/").then((r) => { setRows(r); if (sel) setSel(r.find((x) => x.id === sel.id)); });
  useEffect(() => { load(); }, []);

  async function save() {
    try {
      await api(`/customs/${sel.id}/set_status/`, { body: { status, evidence_note: evidence } });
      setEvidence(""); setErr(null); load();
    } catch (x) { setErr(errText(x)); }
  }
  async function saveRef(field: string, value: string) {
    await api(`/customs/${sel.id}/`, { method: "PATCH", body: { [field]: value } }); load();
  }

  return (
    <Page title="Customs & documents">
      <p className="text-sm text-slate-500">Internal coordination record only. Formal declaration, assessment, payment and legal clearance remain with the licensed customs agent and government systems.</p>
      <div className="grid md:grid-cols-2 gap-4">
        <div className="card overflow-x-auto">
          <table>
            <thead><tr><th>Booking</th><th>Reference</th><th>Border</th><th>Status</th></tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.id} className={`cursor-pointer ${sel?.id === r.id ? "bg-blue-50" : ""}`} onClick={() => setSel(r)}>
                <td>{r.booking_number}</td><td>{r.customs_reference || "—"}</td><td>{r.border_point || "—"}</td><td><Badge value={r.status} /></td>
              </tr>))}
            </tbody>
          </table>
        </div>
        {sel && (
          <div className="card space-y-3">
            <h2 className="font-semibold">{sel.booking_number}</h2>
            <div className="grid grid-cols-2 gap-2">
              <input className="input" placeholder="Customs reference" defaultValue={sel.customs_reference} onBlur={(e) => saveRef("customs_reference", e.target.value)} />
              <input className="input" placeholder="Border point" defaultValue={sel.border_point} onBlur={(e) => saveRef("border_point", e.target.value)} />
              <input className="input col-span-2" placeholder="Licensed customs agent" defaultValue={sel.customs_agent} onBlur={(e) => saveRef("customs_agent", e.target.value)} />
            </div>
            <div className="flex gap-2">
              <select className="input" value={status} onChange={(e) => setStatus(e.target.value)}>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select>
              <button className="btn" onClick={save}>Update</button>
            </div>
            <textarea className="input" rows={2} placeholder="Evidence (required): e.g. agent confirmation, document reference" value={evidence} onChange={(e) => setEvidence(e.target.value)} />
            <ErrorBox error={err} />
            <h3 className="font-medium text-sm">Status history</h3>
            <ul className="text-sm space-y-1">{sel.history.map((h: any) => (
              <li key={h.id}>{fmt(h.changed_at)}: {h.old_status} → <b>{h.new_status}</b> — {h.evidence_note}</li>))}
            </ul>
          </div>
        )}
      </div>
    </Page>
  );
}
