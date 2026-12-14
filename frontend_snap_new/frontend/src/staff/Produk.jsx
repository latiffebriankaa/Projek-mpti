import { useCallback, useEffect, useState } from "react";
import { api, rupiah } from "../api";
import { Galat, Modal } from "../components/Umum";
import { useAuth } from "../auth";
import { useToast } from "../components/Toast";

const kosong = { nama: "", nama_kelas: "", kategori: "", harga: "", stok: "", stok_minimum: "" };

export default function Produk() {
  const { pengguna } = useAuth();
  const toast = useToast();
  const admin = pengguna.peran === "admin";
  const [daftar, setDaftar] = useState([]);
  const [galat, setGalat] = useState("");
  const [form, setForm] = useState(null); // null | {id?, ...}

  const muat = useCallback(() => api.get(`/api/produk${admin ? "?semua=true" : ""}`).then(setDaftar).catch((e) => setGalat(e.message)), [admin]);
  useEffect(() => { muat(); }, [muat]);

  // Aksi yang bisa dibatalkan tidak perlu dialog "Apakah Anda yakin?": jalankan, lalu beri tombol Urungkan.
  async function aktifkan(p, diam = false) {
    try {
      await api.patch(`/api/produk/${p.id}`, { aktif: true }); muat();
      if (!diam) toast(`${p.nama} diaktifkan kembali.`);
    } catch (e) { setGalat(e.message); }
  }
  async function nonaktif(p) {
    try {
      await api.hapus(`/api/produk/${p.id}`); muat();
      toast(`${p.nama} dinonaktifkan. Riwayat transaksi tetap tersimpan.`, { aksi: { label: "Urungkan", fn: () => aktifkan(p, true) } });
    } catch (e) { setGalat(e.message); }
  }

  return (
    <>
      <div className="judul-baris"><h2>Produk</h2>{admin && <button className="tombol kecil" onClick={() => setForm({ ...kosong })}>+ Tambah produk</button>}</div>
      <Galat pesan={galat} />
      <div className="kartu tabel-bungkus">
        <table className="tabel">
          <thead><tr><th>Nama</th><th>Kategori</th><th>Kelas model</th><th className="kn">Harga</th><th className="kn">Stok</th><th>Status</th>{admin && <th />}</tr></thead>
          <tbody>
            {daftar.map((p) => (
              <tr key={p.id} className={p.aktif ? "" : "nonaktif"}>
                <td><b>{p.nama}</b></td><td>{p.kategori}</td><td><code>{p.nama_kelas}</code></td>
                <td className="kn">{rupiah(p.harga)}</td>
                <td className="kn">{p.stok} {p.menipis && p.aktif && <em className="lencana">Menipis</em>}</td>
                <td><span className={`pil ${p.aktif ? "aktif" : "mati"}`}>{p.aktif ? "Aktif" : "Nonaktif"}</span></td>
                {admin && (
                  <td className="aksi">
                    <button className="tautan" onClick={() => setForm({ id: p.id, nama: p.nama, nama_kelas: p.nama_kelas, kategori: p.kategori, harga: p.harga, stok_minimum: p.stok_minimum })}>Ubah</button>
                    {p.aktif ? <button className="tautan bahaya" onClick={() => nonaktif(p)}>Nonaktifkan</button>
                      : <button className="tautan" onClick={() => aktifkan(p)}>Aktifkan</button>}
                  </td>
                )}
              </tr>
            ))}
            {daftar.length === 0 && <tr><td colSpan="7" className="redup">Belum ada produk.</td></tr>}
          </tbody>
        </table>
      </div>
      {form && <FormProduk awal={form} tutup={() => setForm(null)} selesai={() => { setForm(null); muat(); }} />}
    </>
  );
}

function FormProduk({ awal, tutup, selesai }) {
  const [f, setF] = useState(awal);
  const [galat, setGalat] = useState("");
  const [proses, setProses] = useState(false);
  const ubah = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const baru = !awal.id;

  async function simpan(e) {
    e.preventDefault(); setGalat(""); setProses(true);
    const data = { nama: f.nama.trim(), nama_kelas: f.nama_kelas.trim(), kategori: f.kategori.trim() || "Lainnya",
      harga: Number(f.harga), stok_minimum: Number(f.stok_minimum || 0) };
    try {
      if (baru) await api.post("/api/produk", { ...data, stok: Number(f.stok || 0) });
      else await api.patch(`/api/produk/${awal.id}`, data);
      selesai();
    } catch (er) { setGalat(er.message); } finally { setProses(false); }
  }

  return (
    <Modal judul={baru ? "Tambah produk" : "Ubah produk"} tutup={tutup}>
      <form className="form" onSubmit={simpan}>
        <Galat pesan={galat} />
        <label>Nama produk<input className="isian" value={f.nama} onChange={ubah("nama")} required /></label>
        <label>Nama kelas model<input className="isian" value={f.nama_kelas} onChange={ubah("nama_kelas")} pattern="[a-z0-9_]+" title="Huruf kecil, angka, dan garis bawah" required />
          <small>Harus sama dengan nama kelas pada dataset YOLO, contoh: roti_keju</small></label>
        <label>Kategori<input className="isian" value={f.kategori} onChange={ubah("kategori")} placeholder="Roti, Kue, Gorengan…" /></label>
        <div className="dua">
          <label>Harga (Rp)<input className="isian" type="number" min="0" value={f.harga} onChange={ubah("harga")} required /></label>
          <label>Stok minimum<input className="isian" type="number" min="0" value={f.stok_minimum} onChange={ubah("stok_minimum")} /></label>
        </div>
        {baru && <label>Stok awal<input className="isian" type="number" min="0" value={f.stok} onChange={ubah("stok")} /></label>}
        <div className="aksi-form"><button type="button" className="tombol tipis" onClick={tutup}>Batal</button><button className="tombol" disabled={proses}>Simpan</button></div>
      </form>
    </Modal>
  );
}
