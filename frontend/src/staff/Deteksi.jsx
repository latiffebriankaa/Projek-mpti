import { useCallback, useEffect, useState } from "react";
import { api, tgl } from "../api";
import { Galat, Modal } from "../components/Umum";

export default function Deteksi() {
  const [daftar, setDaftar] = useState([]);
  const [status, setStatus] = useState(null);
  const [galat, setGalat] = useState("");
  const [koreksi, setKoreksi] = useState(null);
  const [produk, setProduk] = useState([]);
  const [itemKoreksi, setItemKoreksi] = useState([]);
  const [foto, setFoto] = useState(null);
  useEffect(() => () => { if (foto) URL.revokeObjectURL(foto); }, [foto]);
  const muat = useCallback(() => {
    api.get("/api/deteksi/riwayat?limit=100").then(setDaftar).catch((e) => setGalat(e.message));
    api.get("/api/model/status").then(setStatus).catch(() => {});
    api.get("/api/produk?semua=true").then(setProduk).catch((e) => setGalat(e.message));
  }, []);
  useEffect(() => { muat(); }, [muat]);

  async function tandai(r) {
    try { await api.patch(`/api/deteksi/${r.id}/tandai`, { dipakai_latih: !r.dipakai_latih }); muat(); } catch (e) { setGalat(e.message); }
  }

  async function lihatFoto(r) {
    try { setFoto(URL.createObjectURL(await api.unduh(r.foto))); } catch (e) { setGalat(e.message); }
  }

  function bukaKoreksi(r) {
    setKoreksi(r);
    setItemKoreksi((r.hasil_akhir || []).map((i) => ({ produk_id: i.produk_id, jumlah: i.jumlah })));
  }

  function ubahItem(index, field, value) {
    setItemKoreksi((items) => items.map((item, i) => i === index ? { ...item, [field]: value } : item));
  }

  async function simpanKoreksi() {
    if (!koreksi || itemKoreksi.length === 0) return;
    try {
      await api.patch(`/api/deteksi/${koreksi.id}/koreksi`, {
        item: itemKoreksi.map((i) => ({ produk_id: Number(i.produk_id), jumlah: Number(i.jumlah) })),
      });
      setKoreksi(null);
      muat();
    } catch (e) {
      setGalat(e.message);
    }
  }

  async function aktifkanKandidat() {
    try {
      await api.post(`/api/model/versi/${status.candidate_version.id}/aktifkan`);
      muat();
    } catch (e) {
      setGalat(e.message);
    }
  }

  return (
    <>
      <div className="judul-baris"><h2>Riwayat Deteksi</h2></div>
      {status && (
        <div className="kartu status-model">
          <span>Mode deteksi: <b>{status.mode}</b></span>
          <span>Berkas model: <b>{status.model_ada ? "ada" : "belum ada"}</b></span>
          <span>Ambang terima: <b>{status.ambang_terima}</b></span>
          <span>Ambang ragu: <b>{status.ambang_ragu}</b></span>
          <span>Versi aktif: <b>{status.active_version?.versi || "belum ada"}</b></span>
          {status.candidate_version && (
            <span>Kandidat: <b>{status.candidate_version.versi}</b> (mAP@0.5 {status.candidate_version.metrics?.map50})</span>
          )}
          {status.latest_metrics && (
            <span>Training terbaru: <b>{status.latest_metrics.status}</b>
              {status.latest_metrics.metrics?.map50 !== undefined && ` (mAP@0.5 ${status.latest_metrics.metrics.map50})`}
            </span>
          )}
          {status.candidate_version && (
            <button className="tombol tipis" onClick={aktifkanKandidat}>Aktifkan kandidat</button>
          )}
          {status.mode === "simulasi" && <em className="lencana">Hasil deteksi masih simulasi</em>}
        </div>
      )}
      <Galat pesan={galat} />
      <p className="redup">Tandai foto yang bagus (terutama yang dikoreksi kasir) untuk dipakai melatih ulang model.</p>
      <div className="kartu tabel-bungkus">
        <table className="tabel">
          <thead><tr><th>Waktu</th><th>Foto</th><th>Mode</th><th className="kn">Kotak</th><th className="kn">Waktu proses</th><th>Transaksi</th><th>Koreksi</th><th>Pakai latih</th></tr></thead>
          <tbody>
            {daftar.map((r) => (
              <tr key={r.id}>
                <td>{tgl(r.waktu)}</td>
                <td><button className="tautan" onClick={() => lihatFoto(r)}>Lihat</button></td>
                <td>{r.mode}</td><td className="kn">{r.jumlah_kotak}</td><td className="kn">{r.waktu_proses_ms} ms</td>
                <td>{r.transaksi_id ? `TRX-${String(r.transaksi_id).padStart(3, "0")}` : "-"} {r.dikoreksi && <em className="lencana">Dikoreksi</em>}</td>
                <td><button className="tautan" onClick={() => bukaKoreksi(r)}>Koreksi hasil</button></td>
                <td><input type="checkbox" checked={r.dipakai_latih} onChange={() => tandai(r)} aria-label="Pakai untuk latih ulang" /></td>
              </tr>
            ))}
            {daftar.length === 0 && <tr><td colSpan="8" className="redup">Belum ada riwayat deteksi.</td></tr>}
          </tbody>
        </table>
      </div>
      {koreksi && (
        <Modal judul="Koreksi hasil deteksi" tutup={() => setKoreksi(null)} lebar={620}>
          <p className="redup">Pilih produk dan jumlah yang benar. Koreksi ini otomatis ditandai sebagai data training.</p>
          {itemKoreksi.map((item, index) => (
            <div className="baris-form" key={index}>
              <select className="isian" value={item.produk_id} onChange={(e) => ubahItem(index, "produk_id", e.target.value)}>
                {produk.map((p) => <option key={p.id} value={p.id}>{p.nama}</option>)}
              </select>
              <input className="isian" type="number" min="1" max="99" value={item.jumlah}
                onChange={(e) => ubahItem(index, "jumlah", e.target.value)} aria-label="Jumlah produk" />
              <button className="tautan" onClick={() => setItemKoreksi((items) => items.filter((_, i) => i !== index))}>Hapus</button>
            </div>
          ))}
          <button className="tautan" onClick={() => setItemKoreksi((items) => [...items, { produk_id: produk[0]?.id || "", jumlah: 1 }])}>+ Tambah produk</button>
          <div className="aksi-modal">
            <button className="tombol tipis" onClick={() => setKoreksi(null)}>Batal</button>
            <button className="tombol" disabled={itemKoreksi.length === 0} onClick={simpanKoreksi}>Simpan koreksi</button>
          </div>
        </Modal>
      )}
      {foto && (
        <Modal judul="Foto deteksi" tutup={() => setFoto(null)} lebar={800}>
          <img src={foto} alt="Foto deteksi" style={{ display: "block", maxWidth: "100%", maxHeight: "70vh", margin: "auto" }} />
        </Modal>
      )}
    </>
  );
}
