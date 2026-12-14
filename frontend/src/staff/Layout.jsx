import { NavLink, Outlet, useNavigate } from "react-router-dom";
import Logo from "../components/Logo";
import { IkonDashboard, IkonGrafik, IkonKeluar, IkonKiosk, IkonKotak, IkonPengguna, IkonPindai, IkonStok, IkonStruk } from "../components/Ikon";
import { useAuth } from "../auth";

export default function Layout() {
  const { pengguna, keluar } = useAuth();
  const nav = useNavigate();
  const admin = pengguna?.peran === "admin";
  const menu = [
    ...(admin ? [["dashboard", "Dashboard", <IkonDashboard key="d" />]] : []),
    ["produk", "Produk", <IkonKotak key="p" ukuran={18} />],
    ["stok", "Stok", <IkonStok key="s" />],
    ["transaksi", "Transaksi", <IkonStruk key="t" />],
    ...(admin ? [["laporan", "Laporan", <IkonGrafik key="l" />], ["deteksi", "Deteksi", <IkonPindai key="x" ukuran={18} />], ["pelatihan", "Pelatihan", <IkonPindai key="training" ukuran={18} />], ["pengguna", "Pengguna", <IkonPengguna key="u" />]] : []),
  ];
  return (
    <div className="staff">
      <aside className="sidebar">
        <div className="sidebar-logo"><Logo varian="vertikal" terang tagline /></div>
        <nav>
          {menu.map(([k, n, ikon]) => <NavLink key={k} to={`/petugas/${k}`}>{ikon}<span>{n}</span></NavLink>)}
        </nav>
        <div className="sidebar-bawah">
          <button onClick={() => nav("/selamat-datang")}><IkonKiosk /><span>Mode Kiosk</span></button>
          <button onClick={() => { keluar(); nav("/masuk"); }}><IkonKeluar /><span>Keluar</span></button>
        </div>
      </aside>
      <div className="staff-utama">
        <div className="staff-bar">
          <div className="chip-pengguna"><span className="avatar">{(pengguna?.nama || "?").slice(0, 1).toUpperCase()}</span>{pengguna?.nama}<small>{pengguna?.peran}</small></div>
        </div>
        <main className="staff-isi"><Outlet /></main>
      </div>
    </div>
  );
}
