import { useCallback, useEffect, useState } from "react";
import { api, isoHari, kodeTrx, rupiah, tgl } from "../api";
import { Galat, Modal } from "../components/Umum";
import { useAuth } from "../auth";

const metodeBayar = (metode) => ({
  tunai: "Tunai",
  qris_simulasi: "QRIS",
  midtrans_snap: "Midtrans Snap",
}[metode] || metode);

const statusPembayaran = (status) => ({
  menunggu: "Menunggu",
  berhasil: "Berhasil",
  gagal: "Gagal",
  kedaluwarsa: "Kedaluwarsa",
}[status] || status);

export default function Transaksi() {
  const { pengguna } = useAuth();
  const admin = pengguna.peran === "admin";
  const hariIni = isoHari(new Date());
  const [dari, setDari] = useState(hariIni);
  const [sampai, setSampai] = useState(hariIni);
  const [status, setStatus] = useState("");
  const [daftar, setDaftar] = useState([]);
  const [galat, setGalat] = useState("");
  const [detail, setDetail] = useState(null);

  const muat = useCallback(() => {
    const q = new URLSearchParams({ dari, sampai, ...(status ? { status } : {}) });
    api.get(`/api/transaksi?${q}`).then((d) => { setDaftar(d); setGalat(""); }).catch((e) => setGalat(e.message));
  }, [dari, sampai, status]);
  useEffect(() => { muat(); }, [muat]);

  return (
    <>
      <div className="judul-baris"><h2>Transaksi</h2></div>
      <div className="kartu filter">
        <label>Dari<input className="isian" type="date" value={dari} onChange={(e) => setDari(e.target.value)} /></label>
        <label>Sampai<input className="isian" type="date" value={sampai} onChange={(e) => setSampai(e.target.value)} /></label>
        <label>Status<select className="isian" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">Semua</option><option value="menunggu_pembayaran">Menunggu pembayaran</option>
          <option value="selesai">Selesai</option><option value="batal">Dibatalkan</option></select></label>
      </div>
      <Galat pesan={galat} />
      <div className="kartu tabel-bungkus">
        <table className="tabel">
          <thead><tr><th>ID</th><th>Waktu</th><th>Kasir</th><th>Metode</th><th className="kn">Total</th><th>Status</th></tr></thead>
          <tbody>
            {daftar.map((t) => (
              <tr key={t.id} className="bisa-klik" onClick={() => setDetail(t)}>
                <td><b>{kodeTrx(t.id)}</b></td><td>{tgl(t.waktu)}</td><td>{t.kasir}</td>
                <td>{metodeBayar(t.metode_bayar)}</td><td className="kn">{rupiah(t.total)}</td>
                <td>{t.status === "batal" ? <em className="lencana">Dibatalkan</em>
                  : t.status === "menunggu_pembayaran" ? <em className="lencana">Menunggu pembayaran</em> : "Selesai"}</td>
              </tr>
            ))}
            {daftar.length === 0 && <tr><td colSpan="6" className="redup">Tidak ada transaksi pada rentang ini.</td></tr>}
          </tbody>
        </table>
      </div>
      {detail && <Detail t={detail} admin={admin} tutup={() => setDetail(null)} selesai={() => { setDetail(null); muat(); }} />}
    </>
  );
}

function Detail({ t, admin, tutup, selesai }) {
  const [alasan, setAlasan] = useState("");
  const [buka, setBuka] = useState(false);
  const [galat, setGalat] = useState("");
  async function batal(e) {
    e.preventDefault(); setGalat("");
    try { await api.post(`/api/transaksi/${t.id}/batal`, { alasan }); selesai(); } catch (er) { setGalat(er.message); }
  }
  return (
    <Modal judul={`Transaksi ${kodeTrx(t.id)}`} tutup={tutup} lebar={520}>
      <p className="redup">{tgl(t.waktu)} · kasir {t.kasir} · {metodeBayar(t.metode_bayar)}</p>
      {t.pembayaran && <p className="redup">Status pembayaran: {statusPembayaran(t.pembayaran.status)}</p>}
      <table className="tabel kecil-tabel">
        <thead><tr><th>Item</th><th className="kn">Jml</th><th className="kn">Harga</th><th className="kn">Subtotal</th></tr></thead>
        <tbody>{t.item.map((i, n) => <tr key={n}><td>{i.nama}</td><td className="kn">{i.jumlah}</td><td className="kn">{rupiah(i.harga_satuan)}</td><td className="kn">{rupiah(i.subtotal)}</td></tr>)}</tbody>
        <tfoot><tr><td colSpan="3"><b>Total</b></td><td className="kn"><b>{rupiah(t.total)}</b></td></tr>
          {t.metode_bayar === "tunai" && <tr><td colSpan="3">Uang diterima / kembalian</td><td className="kn">{rupiah(t.uang_diterima)} / {rupiah(t.kembalian)}</td></tr>}</tfoot>
      </table>
      {t.status === "batal" && <div className="galat">Dibatalkan: {t.alasan_batal} ({tgl(t.waktu_batal)})</div>}
      <Galat pesan={galat} />
      {admin && t.status === "selesai" && (buka ? (
        <form className="form" onSubmit={batal}>
          <label>Alasan pembatalan<input className="isian" value={alasan} onChange={(e) => setAlasan(e.target.value)} minLength={3} maxLength={200} required autoFocus /></label>
          <small>Stok barang akan dikembalikan otomatis.</small>
          <div className="aksi-form"><button type="button" className="tombol tipis" onClick={() => setBuka(false)}>Kembali</button><button className="tombol bahaya-solid">Batalkan transaksi</button></div>
        </form>
      ) : <button className="tombol tipis kecil" onClick={() => setBuka(true)}>Batalkan transaksi…</button>)}
    </Modal>
  );
}
