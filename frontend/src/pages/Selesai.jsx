import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { kodeTrx, rupiah } from "../api";
import { IkonCentang } from "../components/Ikon";
import { useKiosk } from "../kiosk";

export default function Selesai() {
  const nav = useNavigate();
  const { transaksi, reset } = useKiosk();
  const selesai = () => { reset(); nav("/selamat-datang", { replace: true }); };

  useEffect(() => { if (!transaksi) nav("/selamat-datang", { replace: true }); }, [transaksi, nav]);
  useEffect(() => {
    const t = setTimeout(selesai, 30000); // kembali otomatis agar pelanggan berikutnya mulai dari awal
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  if (!transaksi) return null;
  const tunai = transaksi.metode_bayar === "tunai";
  const jenis = transaksi.pembayaran?.jenis_pembayaran;
  const labelMetode = tunai ? "Tunai" : transaksi.metode_bayar === "midtrans_snap" ? (jenis ? `Online (${jenis.replaceAll("_", " ")})` : "Online (Midtrans)") : "QRIS";

  return (
    <main className="layar tengah">
      <div className="sukses">
        <div className="lingkar-sukses"><IkonCentang ukuran={44} /></div>
        <h1>Pembayaran Berhasil!</h1>
        <p className="redup">Terima kasih telah berbelanja, silakan datang lagi.</p>
        <div className="kartu rincian">
          <div><span>ID Transaksi</span><b>{kodeTrx(transaksi.id)}</b></div>
          <div><span>Metode Pembayaran</span><b>{labelMetode}</b></div>
          {tunai && <div><span>Uang Diterima</span><b>{rupiah(transaksi.uang_diterima)}</b></div>}
          {tunai && <div><span>Kembalian</span><b>{rupiah(transaksi.kembalian)}</b></div>}
          <div className="total"><span>Total Pembayaran</span><b>{rupiah(transaksi.total)}</b></div>
        </div>
        <button className="tombol" onClick={selesai}>Selesai</button>
      </div>
    </main>
  );
}
