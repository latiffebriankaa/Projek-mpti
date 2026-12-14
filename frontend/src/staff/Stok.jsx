import { useCallback, useEffect, useState } from "react";
import { api, tgl } from "../api";
import { Galat } from "../components/Umum";
import { useAuth } from "../auth";

const namaJenis = { masuk: "Stok masuk", penjualan: "Penjualan", penyesuaian: "Penyesuaian", pembatalan: "Pembatalan" };

export default function Stok() {
  const { pengguna } = useAuth();
  const admin = pengguna.peran === "admin";
  const [produk, setProduk] = useState([]);
  const [riwayat, setRiwayat] = useState([]);
  const [galat, setGalat] = useState("");
  const [ok, setOk] = useState("");

  const muat = useCallback(() => {
    api.get("/api/produk").then(setProduk).catch((e) => setGalat(e.message));
    api.get("/api/stok/riwayat?limit=100").then(setRiwayat).catch((e) => setGalat(e.message));
  }, []);
  useEffect(() => { muat(); }, [muat]);

  return (
    <>
      <div className="judul-baris"><h2>Stok</h2></div>
      <Galat pesan={galat} />{ok && <div className="sukses-kecil">{ok}</div>}
      {admin && (
        <div className="dua-kolom">
          <FormStok judul="Stok masuk" produk={produk} jenis="masuk" label="Jumlah masuk" muat={muat} setGalat={setGalat} setOk={setOk} />
          <FormStok judul="Penyesuaian stok (hasil hitung fisik)" produk={produk} jenis="penyesuaian" label="Stok sebenarnya" muat={muat} setGalat={setGalat} setOk={setOk} />
        </div>
      )}
      <h3 className="sub">Riwayat pergerakan stok</h3>
      <div className="kartu tabel-bungkus">
        <table className="tabel">
          <thead><tr><th>Waktu</th><th>Produk</th><th>Jenis</th><th className="kn">Jumlah</th><th className="kn">Stok setelah</th><th>Keterangan</th><th>Oleh</th></tr></thead>
          <tbody>
            {riwayat.map((g) => (
              <tr key={g.id}><td>{tgl(g.waktu)}</td><td>{g.produk}</td><td>{namaJenis[g.jenis] || g.jenis}</td>
                <td className={`kn ${g.jumlah < 0 ? "negatif" : ""}`}>{g.jumlah > 0 ? `+${g.jumlah}` : g.jumlah}</td>
                <td className="kn">{g.stok_setelah}</td><td>{g.referensi || g.catatan || "-"}</td><td>{g.oleh || "-"}</td></tr>
            ))}
            {riwayat.length === 0 && <tr><td colSpan="7" className="redup">Belum ada pergerakan stok.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}

function FormStok({ judul, produk, jenis, label, muat, setGalat, setOk }) {
  const [pid, setPid] = useState("");
  const [n, setN] = useState("");
  const [cat, setCat] = useState("");
  async function kirim(e) {
    e.preventDefault(); setGalat(""); setOk("");
    try {
      const body = jenis === "masuk" ? { produk_id: Number(pid), jumlah: Number(n), catatan: cat || null }
        : { produk_id: Number(pid), stok_baru: Number(n), catatan: cat || null };
      const r = await api.post(`/api/stok/${jenis}`, body);
      setOk(`Stok tersimpan. Stok sekarang: ${r.stok}.`); setN(""); setCat(""); muat();
    } catch (er) { setGalat(er.message); }
  }
  return (
    <form className="kartu form" onSubmit={kirim}>
      <h3>{judul}</h3>
      <label>Produk
        <select className="isian" value={pid} onChange={(e) => setPid(e.target.value)} required>
          <option value="">Pilih produk…</option>
          {produk.map((p) => <option key={p.id} value={p.id}>{p.nama} (stok {p.stok})</option>)}
        </select></label>
      <label>{label}<input className="isian" type="number" min={jenis === "masuk" ? 1 : 0} value={n} onChange={(e) => setN(e.target.value)} required /></label>
      <label>Catatan<input className="isian" value={cat} onChange={(e) => setCat(e.target.value)} maxLength={200} /></label>
      <button className="tombol kecil">Simpan</button>
    </form>
  );
}
