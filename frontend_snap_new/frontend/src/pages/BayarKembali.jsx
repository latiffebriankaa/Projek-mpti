import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { IkonCentang } from "../components/Ikon";
import { useKiosk } from "../kiosk";

const baca = () => { try { return JSON.parse(sessionStorage.getItem("kv_bayar") || "null"); } catch { return null; } };
const hapus = () => { try { sessionStorage.removeItem("kv_bayar"); } catch { /* abaikan */ } };
const SABAR_MS = 10 * 60 * 1000; // setelah ini berhenti memeriksa otomatis

// Halaman tujuan setelah pembayaran Midtrans. Alamat (query) dari Midtrans sengaja tidak dipercaya:
// keberhasilan hanya dari GET /api/pembayaran/{id}/status, yang diverifikasi backend ke Midtrans.
export default function BayarKembali() {
  const nav = useNavigate();
  const { setTransaksi, reset } = useKiosk();
  const data = useRef(baca());
  const mulai = useRef(Date.now());
  const [status, setStatus] = useState(data.current ? "menunggu" : "kosong");
  const [tertunda, setTertunda] = useState(false); // backend belum dapat memverifikasi
  const [memeriksa, setMemeriksa] = useState(false);
  const berhenti = useRef(false);

  const periksa = useCallback(async () => {
    if (!data.current) return "kosong";
    setMemeriksa(true);
    try {
      const r = await api.get(`/api/pembayaran/${data.current.id}/status`);
      setTertunda(false);
      if (r.payment_status === "berhasil") {
        const t = await api.get(`/api/transaksi/${data.current.id}`);
        berhenti.current = true; hapus(); setTransaksi(t);
        nav("/selesai", { replace: true });
        return "berhasil";
      }
      if (r.payment_status === "gagal" || r.payment_status === "kedaluwarsa") {
        berhenti.current = true; hapus(); setStatus(r.payment_status);
        return r.payment_status;
      }
      setStatus("menunggu");
      return "menunggu";
    } catch {
      setTertunda(true); // jaringan atau verifikasi Midtrans belum bisa: tetap menunggu, jangan dianggap gagal
      return "menunggu";
    } finally { setMemeriksa(false); }
  }, [nav, setTransaksi]);

  useEffect(() => {
    if (!data.current) return undefined;
    let timer;
    const putaran = async () => {
      if (berhenti.current) return;
      const umur = Date.now() - mulai.current;
      if (umur > SABAR_MS) return;
      await periksa();
      if (!berhenti.current) timer = setTimeout(putaran, umur < 30000 ? 3000 : 8000);
    };
    putaran();
    return () => { berhenti.current = true; clearTimeout(timer); };
  }, [periksa]);

  const ulang = () => { reset(); nav("/scan", { replace: true }); };

  if (status === "kosong") return (
    <main className="layar tengah">
      <div className="sukses status-bayar">
        <h1>Tidak ada pembayaran yang sedang diproses</h1>
        <p className="redup">Mulai pemindaian baru untuk membuat pesanan.</p>
        <button className="tombol" onClick={ulang}>Ke Pemindaian</button>
      </div>
    </main>
  );
  if (status === "gagal" || status === "kedaluwarsa") return (
    <main className="layar tengah">
      <div className="sukses status-bayar">
        <h1>{status === "gagal" ? "Pembayaran gagal" : "Waktu pembayaran habis"}</h1>
        <p className="redup">Pesanan tidak dikenakan biaya dan stok yang ditahan sudah dilepas. Anda dapat memindai ulang untuk mencoba lagi.</p>
        <button className="tombol" onClick={ulang}>Pindai Ulang</button>
      </div>
    </main>
  );
  return (
    <main className="layar tengah">
      <div className="sukses status-bayar" role="status" aria-live="polite">
        <span className="putar besar" />
        <h1>Menunggu konfirmasi pembayaran</h1>
        <p className="redup">Selesaikan pembayaran di halaman Midtrans. Halaman ini berpindah sendiri setelah pembayaran terkonfirmasi.</p>
        {tertunda && <div className="kotak-status warn"><b>Status belum bisa dipastikan</b>Kami akan mencoba lagi otomatis. Pesanan Anda tetap ditahan.</div>}
        <div className="baris-aksi-status">
          <button className="tombol tipis" onClick={periksa} disabled={memeriksa}>{memeriksa ? "Memeriksa…" : "Periksa Status"}</button>
          {data.current?.url && <button className="tombol" onClick={() => window.location.assign(data.current.url)}>Buka Halaman Pembayaran</button>}
        </div>
        <button className="tautan" onClick={ulang}>Batalkan dan pindai ulang</button>
      </div>
    </main>
  );
}
