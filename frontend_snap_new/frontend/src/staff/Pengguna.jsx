import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { Galat, Modal } from "../components/Umum";

export default function Pengguna() {
  const [daftar, setDaftar] = useState([]);
  const [galat, setGalat] = useState("");
  const [form, setForm] = useState(null);
  const muat = useCallback(() => api.get("/api/pengguna").then(setDaftar).catch((e) => setGalat(e.message)), []);
  useEffect(() => { muat(); }, [muat]);

  return (
    <>
      <div className="judul-baris"><h2>Pengguna</h2><button className="tombol kecil" onClick={() => setForm({ nama: "", nama_pengguna: "", kata_sandi: "", peran: "kasir" })}>+ Tambah pengguna</button></div>
      <Galat pesan={galat} />
      <div className="kartu tabel-bungkus">
        <table className="tabel">
          <thead><tr><th>Nama</th><th>Nama pengguna</th><th>Peran</th><th>Status</th><th /></tr></thead>
          <tbody>{daftar.map((p) => (
            <tr key={p.id} className={p.aktif ? "" : "nonaktif"}>
              <td><b>{p.nama}</b></td><td>{p.nama_pengguna}</td><td>{p.peran}</td><td>{p.aktif ? "Aktif" : "Nonaktif"}</td>
              <td className="aksi"><button className="tautan" onClick={() => setForm({ id: p.id, nama: p.nama, peran: p.peran, aktif: p.aktif, kata_sandi: "" })}>Ubah</button></td>
            </tr>))}</tbody>
        </table>
      </div>
      {form && <FormPengguna awal={form} tutup={() => setForm(null)} selesai={() => { setForm(null); muat(); }} />}
    </>
  );
}

function FormPengguna({ awal, tutup, selesai }) {
  const [f, setF] = useState(awal);
  const [galat, setGalat] = useState("");
  const baru = !awal.id;
  const ubah = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function simpan(e) {
    e.preventDefault(); setGalat("");
    try {
      if (baru) await api.post("/api/pengguna", { nama: f.nama, nama_pengguna: f.nama_pengguna, kata_sandi: f.kata_sandi, peran: f.peran });
      else {
        const d = { nama: f.nama, peran: f.peran, aktif: f.aktif };
        if (f.kata_sandi) d.kata_sandi = f.kata_sandi;
        await api.patch(`/api/pengguna/${awal.id}`, d);
      }
      selesai();
    } catch (er) { setGalat(er.message); }
  }
  return (
    <Modal judul={baru ? "Tambah pengguna" : "Ubah pengguna"} tutup={tutup}>
      <form className="form" onSubmit={simpan}>
        <Galat pesan={galat} />
        <label>Nama<input className="isian" value={f.nama} onChange={ubah("nama")} required /></label>
        {baru && <label>Nama pengguna<input className="isian" value={f.nama_pengguna} onChange={ubah("nama_pengguna")} pattern="[A-Za-z0-9_.\-]{3,50}" title="3 sampai 50 karakter: huruf, angka, titik, garis bawah, atau strip" required /></label>}
        <label>{baru ? "Kata sandi" : "Kata sandi baru (kosongkan bila tidak diganti)"}
          <input className="isian" type="password" minLength={6} maxLength={72} value={f.kata_sandi} onChange={ubah("kata_sandi")} required={baru} autoComplete="new-password" /></label>
        <label>Peran<select className="isian" value={f.peran} onChange={ubah("peran")}><option value="kasir">Kasir</option><option value="admin">Admin</option></select></label>
        {!baru && <label className="centang"><input type="checkbox" checked={f.aktif} onChange={(e) => setF({ ...f, aktif: e.target.checked })} /> Akun aktif</label>}
        <div className="aksi-form"><button type="button" className="tombol tipis" onClick={tutup}>Batal</button><button className="tombol">Simpan</button></div>
      </form>
    </Modal>
  );
}
