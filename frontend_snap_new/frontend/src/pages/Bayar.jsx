import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, rupiah } from "../api";
import KodeQR from "../components/KodeQR";
import { Galat } from "../components/Umum";
import SesiTidakAktif from "../components/SesiTidakAktif";
import { useToast } from "../components/Toast";
import { useKiosk } from "../kiosk";

export default function Bayar() {
  const nav = useNavigate();
  const { keranjang, setKeranjang, total, ubahJumlah, deteksi, setTransaksi, sesi } = useKiosk();
  const toast = useToast();
  const MASA_QRIS = window.__KV_MASA_QRIS ?? 300; // detik (dapat diganti saat uji)
  const [sisaQris, setSisaQris] = useState(MASA_QRIS);
  const [kodeKe, setKodeKe] = useState(1);
  const [metode, setMetode] = useState("qris_simulasi");
  const [uang, setUang] = useState("");
  const [galat, setGalat] = useState("");
  const [proses, setProses] = useState(false);
  const kunciIdempotensi = useRef(crypto.randomUUID?.() ?? `${Date.now()}-${Math.random()}`);

  useEffect(() => { if (keranjang.length === 0) nav("/scan", { replace: true }); }, [keranjang.length, nav]);

  useEffect(() => {
    if (metode !== "qris_simulasi") return undefined;
    setSisaQris(MASA_QRIS);
    const id = setInterval(() => setSisaQris((x) => Math.max(0, x - 1)), 1000);
    return () => clearInterval(id);
  }, [metode, kodeKe]);
  const kedaluwarsa = metode === "qris_simulasi" && sisaQris <= 0;
  const mmss = `${String(Math.floor(sisaQris / 60)).padStart(2, "0")}:${String(sisaQris % 60).padStart(2, "0")}`;

  // Mengurangi item terakhir berarti menghapusnya: beri kesempatan mengurungkan, bukan dialog konfirmasi.
  const dipulihkan = useRef(null);
  function ubah(i, delta) {
    if (delta < 0 && i.jumlah === 1) {
      dipulihkan.current = i;
      ubahJumlah(i.produk_id, delta);
      toast(`${i.nama} dihapus dari pesanan.`, { aksi: { label: "Urungkan", fn: () => setKeranjang((k) => (k.some((x) => x.produk_id === i.produk_id) ? k : [...k, dipulihkan.current])) } });
    } else ubahJumlah(i.produk_id, delta);
  }

  const uangAngka = parseInt(uang.replace(/\D/g, ""), 10) || 0;
  const kembalian = uangAngka - total;
  const bisa = keranjang.length > 0 && !proses && !kedaluwarsa && (metode !== "tunai" || uangAngka >= total);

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
      if (metode === "midtrans_snap") {
        // Jangan tampilkan "berhasil" dari sini: status hanya dipercaya setelah backend memverifikasi ke Midtrans.
        if (!t.redirect_url) throw new Error("Halaman pembayaran belum tersedia. Coba lagi sebentar.");
        try { sessionStorage.setItem("kv_bayar", JSON.stringify({ id: t.id, url: t.redirect_url })); } catch { /* abaikan */ }
        window.location.assign(t.redirect_url);
        return;
      }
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
                    <button onClick={() => ubah(i, -1)} aria-label={`Kurangi ${i.nama}`}>−</button>
                    <span>{i.jumlah}</span>
                    <button className="plus" onClick={() => ubah(i, 1)} aria-label={`Tambah ${i.nama}`}>+</button>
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
            <option value="midtrans_snap">Pembayaran online (Midtrans)</option>
            <option value="tunai">Tunai</option>
          </select>
          {metode === "qris_simulasi" ? (
            <>
              <div className={`kotak-qris ${kedaluwarsa ? "kedaluwarsa" : ""}`}>
                <KodeQR benih={total + keranjang.length + kodeKe} />
                <strong>{kedaluwarsa ? "Kode QRIS kedaluwarsa" : "Kode QRIS"}</strong>
                {kedaluwarsa
                  ? <small>Waktu pembayaran 05:00 sudah habis.</small>
                  : <small>Pindai dengan aplikasi pembayaran, lalu tekan Konfirmasi Pembayaran. Berlaku <span className="waktu">{mmss}</span>.</small>}
                {!kedaluwarsa && <em>Mode simulasi: kode ini bukan pembayaran sungguhan.</em>}
              </div>
              {kedaluwarsa && <div className="kotak-status err"><b>Waktu pembayaran habis</b>Buat kode baru untuk melanjutkan.</div>}
            </>
          ) : metode === "midtrans_snap" ? (
            <div className="kotak-tunai">
              <div className="kotak-qris">
                <strong>Bayar di halaman Midtrans</strong>
                <small>Anda akan diarahkan untuk memilih QRIS, e-wallet, atau transfer. Pesanan ditahan selama pembayaran berlangsung.</small>
              </div>
              <div className="kotak-status warn"><b>Mode uji (Sandbox)</b>Tidak ada uang sungguhan yang berpindah.</div>
            </div>
          ) : (
            <div className="kotak-tunai">
              <label>Uang diterima
                <input className="isian" inputMode="numeric" placeholder="Rp0" value={uang ? rupiah(uangAngka) : ""}
                  onChange={(e) => setUang(e.target.value.replace(/\D/g, ""))} />
              </label>
              <div className="cepat">
                {[total, 20000, 50000, 100000].filter((v, i, ar) => ar.indexOf(v) === i && v >= total).map((v) => (
                  <button key={v} className={uangAngka === v ? "pilih" : ""} onClick={() => setUang(String(v))}>{v === total ? "Uang Pas" : rupiah(v)}</button>
                ))}
              </div>
              {uangAngka > 0 && (uangAngka >= total
                ? <div className="kotak-kembalian"><span>Kembalian</span><b>{rupiah(kembalian)}</b></div>
                : <div className="kotak-kembalian kurang"><span>Uang kurang</span><b>{rupiah(total - uangAngka)}</b></div>)}
            </div>
          )}
          <Galat pesan={galat} />
        </section>
      </div>
      <footer className="bawah-bayar">
        <button className="tombol tipis" onClick={() => nav("/scan")}>Kembali</button>
        {kedaluwarsa
          ? <button className="tombol" onClick={() => setKodeKe((x) => x + 1)}>Buat Kode Baru</button>
          : <button className="tombol" disabled={!bisa} onClick={konfirmasi}>{proses ? "Memproses…" : metode === "midtrans_snap" ? "Bayar Sekarang" : "Konfirmasi Pembayaran"}</button>}
      </footer>
      <SesiTidakAktif />
    </main>
  );
}
