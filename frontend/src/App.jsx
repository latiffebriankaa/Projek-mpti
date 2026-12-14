import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth";
import Splash from "./pages/Splash";
import Selamat from "./pages/Selamat";
import Mulai from "./pages/Mulai";
import Cara from "./pages/Cara";
import Scan from "./pages/Scan";
import Bayar from "./pages/Bayar";
import Selesai from "./pages/Selesai";`nimport BayarKembali from "./pages/BayarKembali";
import Masuk from "./pages/Masuk";
import Layout from "./staff/Layout";
import Dashboard from "./staff/Dashboard";
import Produk from "./staff/Produk";
import Stok from "./staff/Stok";
import Transaksi from "./staff/Transaksi";
import Laporan from "./staff/Laporan";
import Pengguna from "./staff/Pengguna";
import Deteksi from "./staff/Deteksi";
import Pelatihan from "./staff/Pelatihan";

function Wajib({ admin = false }) {
  const { pengguna, memuat } = useAuth();
  const lok = useLocation();
  if (memuat) return <div className="layar tengah"><span className="putar besar" /></div>;
  if (!pengguna) return <Navigate to="/masuk" replace state={{ dari: lok.pathname }} />;
  if (admin && pengguna.peran !== "admin") return <Navigate to="/petugas/produk" replace />;
  return <Outlet />;
}

function Awal() {
  const { pengguna } = useAuth();
  return <Navigate to={pengguna?.peran === "admin" ? "dashboard" : "produk"} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/masuk" element={<Masuk />} />
      <Route element={<Wajib />}>
        <Route path="/" element={<Splash />} />
        <Route path="/selamat-datang" element={<Selamat />} />
        <Route path="/mulai" element={<Mulai />} />
        <Route path="/cara" element={<Cara />} />
        <Route path="/scan" element={<Scan />} />
        <Route path="/bayar" element={<Bayar />} />
        <Route path="/selesai" element={<Selesai />} />`n        <Route path="/pembayaran/kembali" element={<BayarKembali />} />
        <Route path="/petugas" element={<Layout />}>
          <Route index element={<Awal />} />
          <Route path="produk" element={<Produk />} />
          <Route path="stok" element={<Stok />} />
          <Route path="transaksi" element={<Transaksi />} />
          <Route element={<Wajib admin />}>
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="laporan" element={<Laporan />} />
            <Route path="deteksi" element={<Deteksi />} />
            <Route path="pelatihan" element={<Pelatihan />} />
            <Route path="pengguna" element={<Pengguna />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
