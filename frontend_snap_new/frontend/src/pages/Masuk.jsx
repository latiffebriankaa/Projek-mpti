import { useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import Logo from "../components/Logo";
import { Galat } from "../components/Umum";
import { useAuth } from "../auth";

function IlustrasiLogin() {
  return (
    <svg viewBox="0 0 380 300" className="ilustrasi-login" role="img" aria-label="Ilustrasi komputer dengan gembok pengaman">
      <path d="M60 170c-30-60 20-130 100-135 70-5 130 20 150 80 18 56-30 110-110 120-70 9-110-8-140-65z" fill="#F7DAD7" />
      <g stroke="#C0707A" strokeWidth="5" strokeLinecap="round"><path d="M70 62l-10-12M92 48l-4-15M52 82l-15-5" /></g>
      <g fill="#E58F99"><path d="M300 70l4 10 10 4-10 4-4 10-4-10-10-4 10-4z" /></g>
      <rect x="96" y="82" width="200" height="132" rx="12" fill="#D9808B" />
      <rect x="106" y="92" width="180" height="112" rx="6" fill="#F7D3D4" />
      <circle cx="196" cy="128" r="13" fill="#D9808B" /><path d="M170 176c2-18 13-26 26-26s24 8 26 26z" fill="#D9808B" />
      <rect x="128" y="186" width="136" height="6" rx="3" fill="#EBB8BA" opacity=".0" />
      <path d="M176 214h40l8 26h-56z" fill="#E7A2A8" /><rect x="140" y="238" width="112" height="9" rx="4.5" fill="#C9757F" />
      <g transform="translate(256 168)"><path d="M0 14c0-8 9-14 18-14s18 6 18 14v26c0 12-18 22-18 22S0 52 0 40z" fill="#C0707A" />
        <rect x="9" y="26" width="18" height="15" rx="3" fill="#fff" /><path d="M13 26v-4a5 5 0 0 1 10 0v4" fill="none" stroke="#fff" strokeWidth="3" /></g>
    </svg>
  );
}

export default function Masuk() {
  const { pengguna, masuk } = useAuth();
  const lok = useLocation();
  const [u, setU] = useState("");
  const [p, setP] = useState("");
  const [ingat, setIngat] = useState(true);
  const [galat, setGalat] = useState("");
  const [lupa, setLupa] = useState(false);
  const [proses, setProses] = useState(false);

  if (pengguna) return <Navigate to={lok.state?.dari || "/"} replace />;

  async function kirim(e) {
    e.preventDefault();
    setGalat(""); setProses(true);
    try { await masuk(u.trim(), p, ingat); } catch (er) { setGalat(er.message); } finally { setProses(false); }
  }

  return (
    <main className="layar login">
      <header className="login-atas">
        <Logo tagline />
        <span>Admin Dashboard</span>
      </header>
      <div className="login-isi">
        <section className="login-kiri">
          <IlustrasiLogin />
          <h1>Login Admin<br />KasirVision</h1>
          <p>Masuk untuk mengelola produk dan transaksi</p>
        </section>
        <form className="kartu-masuk" onSubmit={kirim}>
          <h2>Selamat Datang!</h2>
          <p className="redup">Silakan login untuk melanjutkan</p>
          <Galat pesan={galat} />
          <input className="isian" placeholder="Username" aria-label="Username" value={u} onChange={(e) => setU(e.target.value)} autoComplete="username" autoFocus required />
          <input className="isian" type="password" placeholder="Password" aria-label="Password" value={p} onChange={(e) => setP(e.target.value)} autoComplete="current-password" required />
          <div className="baris-masuk">
            <label className="centang"><input type="checkbox" checked={ingat} onChange={(e) => setIngat(e.target.checked)} /> Ingat saya</label>
            <button type="button" className="tautan kecil-teks" onClick={() => setLupa(!lupa)}>Lupa password?</button>
          </div>
          {lupa && <div className="info-kecil">Hubungi admin untuk mengatur ulang kata sandi (menu Pengguna).</div>}
          <button className="tombol lebar" disabled={proses}>{proses ? "Memproses…" : "Masuk"}</button>
        </form>
      </div>
    </main>
  );
}
