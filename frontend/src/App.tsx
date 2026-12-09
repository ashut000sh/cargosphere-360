import { useEffect, useState } from "react";
import { Link, Navigate, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { api, auth, Me, Role } from "./api/client";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Bookings from "./pages/Bookings";
import BookingDetail from "./pages/BookingDetail";
import Trips from "./pages/Trips";
import TripDetail from "./pages/TripDetail";
import DriverApp from "./pages/DriverApp";
import Customs from "./pages/Customs";
import Warehouse from "./pages/Warehouse";
import Deliveries from "./pages/Deliveries";
import Masters from "./pages/Masters";
import PublicTracking from "./pages/PublicTracking";

const NAV: { to: string; label: string; roles: Role[] }[] = [
  { to: "/", label: "Dashboard", roles: ["admin", "operations", "customs", "warehouse"] },
  { to: "/bookings", label: "Import bookings", roles: ["admin", "operations", "origin", "customs", "warehouse", "delivery"] },
  { to: "/trips", label: "Trips", roles: ["admin", "operations", "warehouse", "customs"] },
  { to: "/driver", label: "My trips", roles: ["driver"] },
  { to: "/customs", label: "Customs", roles: ["admin", "operations", "customs"] },
  { to: "/warehouse", label: "Warehouse", roles: ["admin", "operations", "warehouse"] },
  { to: "/deliveries", label: "Deliveries", roles: ["admin", "operations", "warehouse", "delivery"] },
  { to: "/masters", label: "Customers & setup", roles: ["admin", "operations", "origin"] },
];

export default function App() {
  const loc = useLocation();
  const [me, setMe] = useState<Me | null>(null);

  useEffect(() => {
    if (auth.token && !loc.pathname.startsWith("/track")) api<Me>("/users/me/").then(setMe).catch(() => setMe(null));
  }, [loc.pathname === "/login"]);

  if (loc.pathname.startsWith("/track/")) return <Routes><Route path="/track/:token" element={<PublicTracking />} /></Routes>;
  if (!auth.token) return <Routes><Route path="*" element={<Login onLogin={setMe} />} /></Routes>;
  if (!me) return <div className="p-8 text-slate-500">Loading…</div>;

  const nav = NAV.filter((n) => me.role === "admin" || n.roles.includes(me.role));
  const home = me.role === "driver" ? "/driver" : nav[0]?.to ?? "/";

  return (
    <div className="min-h-screen md:flex">
      <aside className="md:w-56 bg-slate-900 text-slate-100 p-4 md:min-h-screen">
        <Link to={home} className="block font-bold text-lg mb-1">CargoSphere 360</Link>
        <div className="text-xs text-slate-400 mb-4">Import operations · {me.username} ({me.role})</div>
        <nav className="flex md:flex-col gap-1 overflow-x-auto">
          {nav.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === "/"}
              className={({ isActive }) => `px-3 py-2 rounded-lg text-sm whitespace-nowrap ${isActive ? "bg-slate-700" : "hover:bg-slate-800"}`}>
              {n.label}
            </NavLink>
          ))}
          <button className="px-3 py-2 text-left text-sm text-slate-400 hover:text-white" onClick={() => { auth.set(null); location.href = "/login"; }}>
            Sign out
          </button>
        </nav>
      </aside>
      <main className="flex-1 p-4 md:p-8 max-w-6xl">
        <Routes>
          <Route path="/" element={me.role === "driver" ? <Navigate to="/driver" /> : <Dashboard />} />
          <Route path="/bookings" element={<Bookings />} />
          <Route path="/bookings/:id" element={<BookingDetail />} />
          <Route path="/trips" element={<Trips />} />
          <Route path="/trips/:id" element={<TripDetail />} />
          <Route path="/driver" element={<DriverApp me={me} />} />
          <Route path="/customs" element={<Customs />} />
          <Route path="/warehouse" element={<Warehouse />} />
          <Route path="/deliveries" element={<Deliveries />} />
          <Route path="/masters" element={<Masters />} />
          <Route path="*" element={<Navigate to={home} />} />
        </Routes>
      </main>
    </div>
  );
}
