import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useKiosk } from "../kiosk";
import { Modal } from "./Umum";

const BATAS_DIAM = window.__KV_DIAM ?? 120;   // detik tanpa aktivitas sebelum dialog muncul
const HITUNG_MUNDUR = 15; // detik untuk menjawab sebelum sesi diakhiri

// Menanyakan "Masih di sini?" bila kiosk dibiarkan, lalu mengakhiri sesi dan melepas stok yang ditahan.
export default function SesiTidakAktif({ batas = BATAS_DIAM }) {
  const nav = useNavigate();
  const { reset } = useKiosk();
  const [sisa, setSisa] = useState(null);
  const terakhir = useRef(Date.now());

  useEffect(() => {
    const tandai = () => { if (sisa === null) terakhir.current = Date.now(); };
    const ev = ["pointerdown", "keydown", "touchstart", "mousemove"];
    ev.forEach((e) => window.addEventListener(e, tandai, { passive: true }));
    const id = setInterval(() => {
      if (sisa === null && Date.now() - terakhir.current > batas * 1000) setSisa(HITUNG_MUNDUR);
    }, 1000);
    return () => { ev.forEach((e) => window.removeEventListener(e, tandai)); clearInterval(id); };
  }, [sisa, batas]);

  useEffect(() => {
    if (sisa === null) return undefined;
    if (sisa <= 0) { reset(); nav("/selamat-datang", { replace: true }); return undefined; }
    const t = setTimeout(() => setSisa((s) => (s === null ? s : s - 1)), 1000);
    return () => clearTimeout(t);
  }, [sisa, reset, nav]);

  if (sisa === null) return null;
  const lanjut = () => { terakhir.current = Date.now(); setSisa(null); };
  const akhiri = () => { reset(); nav("/selamat-datang", { replace: true }); };
  return (
    <Modal judul="Masih di sini?" tutup={lanjut} lebar={560}>
      <div className="dialog-sesi">
        <div className="lingkar" aria-hidden="true">
          <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>
        </div>
        <p>Sesi akan berakhir dalam <b>{sisa} detik</b> karena tidak ada aktivitas. Produk yang ditahan akan dikembalikan ke stok.</p>
        <div className="baris-aksi">
          <button className="tombol tipis" onClick={akhiri}>Akhiri Sesi</button>
          <button className="tombol" onClick={lanjut} autoFocus>Lanjutkan</button>
        </div>
      </div>
    </Modal>
  );
}
