import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, rupiah } from "../api";
import KodeQR from "../components/KodeQR";
import { Galat } from "../components/Umum";
import { useKiosk } from "../kiosk";

export default function Bayar() {
  const nav = useNavigate();
  const { keranjang, total, ubahJumlah, deteksi, setTransaksi, sesi } = useKiosk();
  const [metode, setMetode] = useState("qris_simulasi");
  const [uang, setUang] = useState("");
  const [galat, setGalat] = useState("");
  const [proses, setProses] = useState(false);
  const kunciIdempotensi = useRef(crypto.randomUUID?.() ?? `${Date.now()}-${Math.random()}`);

  useEffect(() => { if (keranjang.length === 0) nav("/scan", { replace: true }); }, [keranjang.length, nav]);

  const uangAngka = parseInt(uang.replace(/\D/g, ""), 10) || 0;
  const kembalian = uangAngka - total;
  const bisa = keranjang.length > 0 && !proses && (metode === "qris_simulasi" || uangAngka >= total);

  async function konfirmasi() {
    setGalat(""); setProses(true);
    try {
      const t = await api.post("/api/transaksi", {
        item: keranjang.map((i) => ({ produk_id: i.produk_id, jumlah: i.jumlah, sumber: i.sumber })),
        metode_bayar: metode,
        uang_diterima: metode === "tunai" ? uangAngka : null,
        riwayat_deteksi_id: deteksi?.riwayat_id ?? null,
        sesi,
      }, kunciIdempotensi.current);
      setTransaksi(t);
      nav("/selesai", { replace: true });
    } catch (e) {
      setGalat(e.message);
    } finally { setProses(false); }
  }

  return (
    <main className="layar halaman">
      <h1 className="judul-halaman">Periksa Pesanan Anda</h1>
      <div className="grid-bayar">
        <section className="kartu daftar-pesanan">
          <ul>
            {keranjang.map((i) => (
              <li key={i.produk_id}>
                <div className="thumb" aria-hidden="true">{i.nama.slice(0, 1)}</div>
                <div className="info-pesanan">
                  <b>{i.nama}</b>
                  <small>{rupiah(i.harga)} x {i.jumlah}</small>
                  {i.jumlah > i.stok && <small className="peringatan">Stok tersisa {i.stok}</small>}
                </div>
                <div className="kanan-pesanan">
                  <b>{rupiah(i.harga * i.jumlah)}</b>
                  <div className="stepper">
                    <button onClick={() => ubahJumlah(i.produk_id, -1)} aria-label={`Kurangi ${i.nama}`}>−</button>
                    <span>{i.jumlah}</span>
                    <button className="plus" onClick={() => ubahJumlah(i.produk_id, 1)} aria-label={`Tambah ${i.nama}`}>+</button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
          <div className="baris-total"><span>Total</span><b>{rupiah(total)}</b></div>
        </section>

        <section className="kartu metode">
          <h3>Metode Pembayaran</h3>
          <select className="isian" value={metode} onChange={(e) => setMetode(e.target.value)}>
            <option value="qris_simulasi">QRIS</option>
            <option value="tunai">Tunai</option>
          </select>
          {metode === "qris_simulasi" ? (
            <div className="kotak-qris">
              <KodeQR benih={total + keranjang.length} />
              <strong>Kode QRIS</strong>
              <small>Pindai kode ini dengan aplikasi pembayaran Anda, lalu tekan Konfirmasi Pembayaran.</small>
              <em>Mode simulasi: kode ini bukan pembayaran sungguhan.</em>
            </div>
          ) : (
            <div className="kotak-tunai">
              <label>Uang diterima
                <input className="isian" inputMode="numeric" placeholder="Rp0" value={uang}
                  onChange={(e) => setUang(e.target.value.replace(/\D/g, ""))} />
              </label>
              <div className="cepat">
                {[total, 20000, 50000, 100000].filter((v, i, a) => a.indexOf(v) === i && v >= total).map((v) => (
                  <button key={v} onClick={() => setUang(String(v))}>{v === total ? "Uang pas" : rupiah(v)}</button>
                ))}
              </div>
              <div className="baris-kembalian"><span>Kembalian</span><b>{uangAngka >= total ? rupiah(kembalian) : "-"}</b></div>
            </div>
          )}
          <Galat pesan={galat} />
        </section>
      </div>
      <footer className="bawah-bayar">
        <button className="tautan" onClick={() => nav("/scan")}>Kembali</button>
        <button className="tombol" disabled={!bisa} onClick={konfirmasi}>{proses ? "Memproses…" : "Konfirmasi Pembayaran"}</button>
      </footer>
    </main>
  );
}
