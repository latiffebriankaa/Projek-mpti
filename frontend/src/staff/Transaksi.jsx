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

const statusRefund = (status) => ({
  menunggu: "Menunggu konfirmasi Midtrans",
  berhasil: "Refund berhasil",
  manual_perlu_diproses: "Perlu konfirmasi manual",
  manual_berhasil: "Refund manual selesai",
  gagal: "Refund gagal",
}[status] || status);

const lencanaRefund = (refund) => {
  if (!refund) return null;
  if (refund.status === "berhasil" || refund.status === "manual_berhasil") return "Direfund";
  if (refund.status === "menunggu") return "Refund menunggu";
  if (refund.status === "manual_perlu_diproses") return "Perlu konfirmasi refund";
  if (refund.status === "gagal") return "Refund gagal";
  return statusRefund(refund.status);
};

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
            {daftar.map((t) => {
              const badgeRefund = lencanaRefund(t.pembayaran?.refund);
              return (
                <tr key={t.id} className="bisa-klik" onClick={() => setDetail(t)}>
                  <td><b>{kodeTrx(t.id)}</b></td><td>{tgl(t.waktu)}</td><td>{t.kasir}</td>
                  <td>{metodeBayar(t.metode_bayar)}</td><td className="kn">{rupiah(t.total)}</td>
                  <td>{t.status === "batal" ? <em className="lencana">Dibatalkan</em>
                    : t.status === "menunggu_pembayaran" ? <em className="lencana">Menunggu pembayaran</em>
                    : badgeRefund ? <em className="lencana">{badgeRefund}</em> : "Selesai"}</td>
                </tr>
              );
            })}
            {daftar.length === 0 && <tr><td colSpan="6" className="redup">Tidak ada transaksi pada rentang ini.</td></tr>}
          </tbody>
        </table>
      </div>
      {detail && <Detail t={detail} admin={admin} tutup={() => setDetail(null)} selesai={() => { setDetail(null); muat(); }} />}
    </>
  );
}

function Detail({ t, admin, tutup, selesai }) {
  const refund = t.pembayaran?.refund;
  const [alasan, setAlasan] = useState("");
  const [kondisi, setKondisi] = useState("layak_jual");
  const [refManual, setRefManual] = useState(refund?.referensi_manual || "");
  const [buka, setBuka] = useState(false);
  const [sibuk, setSibuk] = useState(false);
  const [galat, setGalat] = useState("");

  async function kirimRefund(e) {
    e.preventDefault(); setGalat(""); setSibuk(true);
    try {
      await api.post(`/api/transaksi/${t.id}/refund`, {
        alasan,
        kondisi_barang: kondisi,
        referensi_manual: refManual.trim() || null,
      });
      selesai();
    } catch (er) { setGalat(er.message); } finally { setSibuk(false); }
  }

  async function konfirmasiManual(e) {
    e.preventDefault(); setGalat(""); setSibuk(true);
    try {
      await api.post(`/api/transaksi/${t.id}/refund/konfirmasi`, {
        referensi_manual: refManual.trim() || null,
      });
      selesai();
    } catch (er) { setGalat(er.message); } finally { setSibuk(false); }
  }

  async function periksaRefund() {
    setGalat(""); setSibuk(true);
    try {
      await api.get(`/api/pembayaran/${t.id}/status`);
      selesai();
    } catch (er) { setGalat(er.message); } finally { setSibuk(false); }
  }

  return (
    <Modal judul={`Transaksi ${kodeTrx(t.id)}`} tutup={tutup} lebar={540}>
      <p className="redup">{tgl(t.waktu)} · kasir {t.kasir} · {metodeBayar(t.metode_bayar)}</p>
      {t.pembayaran && <p className="redup">Status pembayaran: {statusPembayaran(t.pembayaran.status)}{t.pembayaran.jenis_pembayaran ? ` (${t.pembayaran.jenis_pembayaran})` : ""}</p>}
      <table className="tabel kecil-tabel">
        <thead><tr><th>Item</th><th className="kn">Jml</th><th className="kn">Harga</th><th className="kn">Subtotal</th></tr></thead>
        <tbody>{t.item.map((i, n) => <tr key={n}><td>{i.nama}</td><td className="kn">{i.jumlah}</td><td className="kn">{rupiah(i.harga_satuan)}</td><td className="kn">{rupiah(i.subtotal)}</td></tr>)}</tbody>
        <tfoot><tr><td colSpan="3"><b>Total</b></td><td className="kn"><b>{rupiah(t.total)}</b></td></tr>
          {t.metode_bayar === "tunai" && <tr><td colSpan="3">Uang diterima / kembalian</td><td className="kn">{rupiah(t.uang_diterima)} / {rupiah(t.kembalian)}</td></tr>}</tfoot>
      </table>
      {t.status === "batal" && <div className="galat">Dibatalkan: {t.alasan_batal} ({tgl(t.waktu_batal)})</div>}
      {refund && (
        <div className="kotak-status warn">
          <b>Refund: {statusRefund(refund.status)}</b>
          <div>Nominal: {rupiah(refund.jumlah)} · Barang: {refund.kondisi_barang === "susut" ? "Susut (tidak kembali ke stok)" : "Layak jual (stok kembali)"}</div>
          {refund.alasan && <div>Alasan: {refund.alasan}</div>}
          {(refund.referensi_manual || refund.provider_refund_id) && <div>Referensi: {refund.referensi_manual || refund.provider_refund_id}</div>}
          {refund.selesai_pada && <div>Selesai: {tgl(refund.selesai_pada)}</div>}
        </div>
      )}
      <Galat pesan={galat} />
      {admin && t.status === "selesai" && (!refund || refund.status === "gagal") && (buka ? (
        <form className="form" onSubmit={kirimRefund}>
          <label>Alasan refund<input className="isian" value={alasan} onChange={(e) => setAlasan(e.target.value)} minLength={3} maxLength={200} required autoFocus /></label>
          <label>Kondisi barang
            <select className="isian" value={kondisi} onChange={(e) => setKondisi(e.target.value)}>
              <option value="layak_jual">Layak jual (kembalikan ke stok)</option>
              <option value="susut">Susut / rusak (jangan kembalikan ke stok)</option>
            </select>
          </label>
          <label>Referensi manual (opsional untuk tunai/transfer manual)
            <input className="isian" value={refManual} onChange={(e) => setRefManual(e.target.value)} maxLength={100} />
          </label>
          <div className="aksi-form">
            <button type="button" className="tombol tipis" onClick={() => setBuka(false)} disabled={sibuk}>Kembali</button>
            <button className="tombol bahaya-solid" disabled={sibuk}>{sibuk ? "Memproses…" : "Ajukan refund penuh"}</button>
          </div>
        </form>
      ) : <button className="tombol tipis kecil" onClick={() => setBuka(true)}>Proses refund penuh…</button>)}
      {admin && refund?.status === "manual_perlu_diproses" && (
        <form className="form" onSubmit={konfirmasiManual}>
          <label>Referensi refund manual (opsional)
            <input className="isian" value={refManual} onChange={(e) => setRefManual(e.target.value)} maxLength={100} />
          </label>
          <button className="tombol bahaya-solid" disabled={sibuk}>{sibuk ? "Menyimpan…" : "Konfirmasi refund manual selesai"}</button>
        </form>
      )}
      {admin && refund?.status === "menunggu" && (
        <button className="tombol tipis kecil" onClick={periksaRefund} disabled={sibuk}>{sibuk ? "Memeriksa…" : "Periksa status refund"}</button>
      )}
    </Modal>
  );
}
