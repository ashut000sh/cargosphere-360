import { ReactNode } from "react";

export function Page({ title, actions, children }: { title: string; actions?: ReactNode; children: ReactNode }) {
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <h1 className="text-2xl font-semibold text-slate-900">{title}</h1>
        <div className="flex gap-2">{actions}</div>
      </div>
      {children}
    </div>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="block text-sm"><span className="text-slate-600">{label}</span><div className="mt-1">{children}</div></label>;
}

const COLORS: Record<string, string> = {
  delivered: "bg-green-100 text-green-800", cleared: "bg-green-100 text-green-800", received: "bg-green-100 text-green-800",
  completed: "bg-green-100 text-green-800", active: "bg-blue-100 text-blue-800", in_transit: "bg-blue-100 text-blue-800",
  at_border: "bg-amber-100 text-amber-800", query: "bg-amber-100 text-amber-800", on_hold: "bg-red-100 text-red-800",
  damaged: "bg-red-100 text-red-800", missing: "bg-red-100 text-red-800", extra: "bg-orange-100 text-orange-800",
  partial: "bg-amber-100 text-amber-800", stale: "bg-red-100 text-red-800",
};
export function Badge({ value }: { value: string }) {
  return <span className={`badge ${COLORS[value] ?? ""}`}>{value.replace(/_/g, " ")}</span>;
}

export function ErrorBox({ error }: { error: string | null }) {
  return error ? <div className="rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm p-3">{error}</div> : null;
}

export const fmt = (d?: string | null) => (d ? new Date(d).toLocaleString() : "—");
