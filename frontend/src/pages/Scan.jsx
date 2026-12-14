import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, rupiah } from "../api";
import { Galat, Kepala, Modal } from "../components/Umum";
import { IkonKamera, IkonKotak } from "../components/Ikon";
import SesiTidakAktif from "../components/SesiTidakAktif";
import { useKiosk } from "../kiosk";

export default function Scan() {
  const nav = useNavigate();
  const { keranjang, total, terapkanDeteksi, deteksi, tambahManual, sisa, catatan, setRiwayat } = useKiosk();
  const video = useRef(null);
  const aliran = useRef(null);
  const berkas = useRef(null);
  const [mode, setMode] = useState(deteksi ? "foto" : "mati"); // mati | hidup | foto
  const [rasio, setRasio] = useState(deteksi ? deteksi.lebar / deteksi.tinggi : 4 / 3);
  const [sibuk, setSibuk] = useState(false);
  const [galat, setGalat] = useState("");
  const [ditolak, setDitolak] = useState(false); // izin kamera ditolak
  const [info, setInfo] = useState("");
  const [manual, setManual] = useState(false);
  const [otomatis, setOtomatis] = useState(true);
  const [status, setStatus] = useState("menunggu"); // menunggu | bergerak | membaca | terbaca
  const blobAkhir = useRef(null);
  const sibukRef = useRef(false);
  const otoRef = useRef(true);
  useEffect(() => { otoRef.current = otomatis; }, [otomatis]);

  const matikanKamera = useCallback(() => {
    aliran.current?.getTracks().forEach((t) => t.stop());
    aliran.current = null;
  }, []);
  useEffect(() => matikanKamera, [matikanKamera]);
  useEffect(() => { if (!deteksi) nyalakan(); /* eslint-disable-next-line */ }, []);

  async function nyalakan() {
    setGalat(""); setDitolak(false);
    if (!navigator.mediaDevices?.getUserMedia) {
      setGalat("Kamera tidak tersedia. Pastikan situs dibuka lewat HTTPS, atau gunakan tombol Unggah foto.");
      return;
    }
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 1280 } }, audio: false });
      aliran.current = s;
      setMode("hidup");
      requestAnimationFrame(() => {
        if (video.current) {
          video.current.srcObject = s;
          video.current.onloadedmetadata = () => setRasio(video.current.videoWidth / video.current.videoHeight);
          video.current.play().catch(() => {});
        }
      });
    } catch {
      setDitolak(true);
    }
  }

  async function kirim(blob, urlTampil, langsung = false) {
    setSibuk(true); sibukRef.current = true; setGalat(""); setInfo("");
    try {
      const f = new FormData();
      f.append("foto", blob, "nampan.jpg");
      const hasil = await api.unggah("/api/deteksi?simpan=false", f);
      blobAkhir.current = blob;
      setRasio(hasil.lebar / hasil.tinggi);
      terapkanDeteksi(hasil, urlTampil);
      if (!langsung) { setMode("foto"); matikanKamera(); }
      setStatus("terbaca");
      setInfo(hasil.item.length
        ? `${hasil.item.length} jenis produk terdeteksi dalam ${hasil.waktu_proses_ms} ms${hasil.mode === "simulasi" ? " (mode simulasi)" : ""}.`
        : hasil.perlu_tinjau?.length
          ? "Ada kandidat yang perlu ditinjau; kandidat ini tidak ditambahkan otomatis."
          : "Belum ada produk yang dikenali. Atur posisi barang lalu pindai ulang.");
    } catch (e) {
      setGalat(e.message);
    } finally { setSibuk(false); sibukRef.current = false; }
  }

  // Deteksi langsung: pantau perubahan gambar; saat nampan berubah lalu diam sejenak, kirim satu bingkai.
  useEffect(() => {
    if (mode !== "hidup") return undefined;
    const kecil = document.createElement("canvas");
    kecil.width = 32; kecil.height = 24;
    const g = kecil.getContext("2d", { willReadFrequently: true });
    const ambil = () => {
      const v = video.current;
      if (!v || !v.videoWidth) return null;
      g.drawImage(v, 0, 0, 32, 24);
      const d = g.getImageData(0, 0, 32, 24).data;
      const out = new Uint8Array(768);
      for (let i = 0; i < 768; i++) out[i] = (d[i * 4] * 0.3 + d[i * 4 + 1] * 0.59 + d[i * 4 + 2] * 0.11) | 0;
      return out;
    };
    const selisih = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += Math.abs(a[i] - b[i]); return s / a.length; };
    let sebelum = null, dasar = null, gerakTerakhir = Date.now();
    const id = setInterval(() => {
      if (!otoRef.current || sibukRef.current) return;
      const kini = ambil();
      if (!kini) return;
      if (!sebelum) { sebelum = kini; dasar = kini; return; }
      const gerak = selisih(kini, sebelum) > 6;
      sebelum = kini;
      if (gerak) { gerakTerakhir = Date.now(); setStatus("bergerak"); return; }
      if (Date.now() - gerakTerakhir < 1300) return;
      if (selisih(kini, dasar) > 8) {
        dasar = kini;
        setStatus("membaca");
        const v = video.current;
        const c = document.createElement("canvas");
        c.width = v.videoWidth; c.height = v.videoHeight;
        c.getContext("2d").drawImage(v, 0, 0);
        c.toBlob((b) => b && kirim(b, null, true), "image/jpeg", 0.85);
      } else setStatus((s) => (s === "bergerak" ? "menunggu" : s));
    }, 700);
    return () => clearInterval(id);
    // eslint-disable-next-line
  }, [mode]);

  async function lanjutBayar() {
    // Simpan satu bingkai terakhir sebagai bukti/riwayat deteksi untuk transaksi ini.
    if (blobAkhir.current && deteksi && !deteksi.riwayat_id) {
      try {
        const f = new FormData();
        f.append("foto", blobAkhir.current, "nampan.jpg");
        const h = await api.unggah("/api/deteksi?simpan=true", f);
        setRiwayat(h.riwayat_id);
      } catch { /* riwayat bersifat pelengkap */ }
    }
    nav("/bayar");
  }

  function pindai() {
    const v = video.current;
    if (!v || !v.videoWidth) return;
    const c = document.createElement("canvas");
    c.width = v.videoWidth; c.height = v.videoHeight;
    c.getContext("2d").drawImage(v, 0, 0);
    c.toBlob((b) => b && kirim(b, c.toDataURL("image/jpeg", 0.85), mode === "hidup"), "image/jpeg", 0.9);
  }

  function unggah(e) {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    const r = new FileReader();
    r.onload = () => kirim(f, r.result);
    r.readAsDataURL(f);
  }

  const yakin = (nama) => {
    const k = (deteksi?.kotak || []).filter((x) => x.nama === nama);
    return k.length ? Math.round(Math.max(...k.map((x) => x.keyakinan)) * 100) : null;
  };
  const ragu = keranjang.filter((i) => i.ragu);

  const ulang = () => { setMode("mati"); setInfo(""); nyalakan(); };

  return (
    <main className="layar halaman">
      <Kepala judul="Pemindaian Produk" />
      <div className="grid-scan">
        <section className="panel-kamera">
          <div className="bingkai" style={{ aspectRatio: rasio }}>
            {mode === "mati" && ditolak && (
              <div className="kamera-ditolak" role="alert">
                <svg width="72" height="72" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M14.5 4h-5L8 6H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h12" /><path d="M21 17V8a2 2 0 0 0-2-2h-3l-1.5-2" /><circle cx="12" cy="12.5" r="3" /><path d="M3 3l18 18" /></svg>
                <h3>Kamera belum diizinkan</h3>
                <p>Izinkan akses kamera di browser lalu coba lagi. Jika kamera tidak tersedia, Anda bisa mengunggah foto produk.</p>
                <div className="aksi-kamera">
                  <button className="tombol" onClick={nyalakan}>Coba Lagi</button>
                  <button className="tombol tipis" onClick={() => berkas.current?.click()}>Unggah Foto</button>
                </div>
              </div>
            )}
            {mode === "mati" && !ditolak && (
              <button className="kamera-kosong" onClick={nyalakan} aria-label="Nyalakan kamera">
                <IkonKamera ukuran={44} />
                <span>Ketuk untuk menyalakan kamera</span>
              </button>
            )}
            {mode === "hidup" && <video ref={video} playsInline muted />}
            {mode === "hidup" && <span className={`status-live ${status}`}>{{ menunggu: "Menunggu barang", bergerak: "Mendeteksi gerakan…", membaca: "Membaca…", terbaca: "Terbaca" }[status]}</span>}
            {(mode === "foto" || (mode === "hidup" && deteksi && status === "terbaca")) && deteksi && (
              <>
                {mode === "foto" && <img src={deteksi.foto} alt="Foto nampan" />}
                {deteksi.kotak.map((k, i) => (
                  <div key={i} className={`kotak-deteksi ${keranjang.find((x) => x.nama === k.nama)?.ragu ? "ragu" : ""}`} style={{
                    left: `${(k.kotak[0] / deteksi.lebar) * 100}%`, top: `${(k.kotak[1] / deteksi.tinggi) * 100}%`,
                    width: `${((k.kotak[2] - k.kotak[0]) / deteksi.lebar) * 100}%`,
                    height: `${((k.kotak[3] - k.kotak[1]) / deteksi.tinggi) * 100}%`,
                  }}>
                    <span>{k.nama} {Math.round(k.keyakinan * 100)}%</span>
                  </div>
                ))}
              </>
            )}
            {sibuk && <div className="memproses"><span className="putar" />Mengenali produk…</div>}
          </div>
          <div className="aksi-kamera" hidden={mode === "mati" && ditolak}>
            {mode === "hidup" && <button className="tombol" onClick={pindai} disabled={sibuk}>Pindai Sekarang</button>}
            {mode === "hidup" && <label className="centang"><input type="checkbox" checked={otomatis} onChange={(e) => setOtomatis(e.target.checked)} /> Pindai otomatis</label>}
            {mode === "foto" && <button className="tombol" onClick={ulang} disabled={sibuk}>Pindai Ulang</button>}
            {mode === "mati" && <button className="tombol" onClick={nyalakan}>Nyalakan Kamera</button>}
            <button className="tombol tipis" onClick={() => berkas.current?.click()} disabled={sibuk}>Unggah foto</button>
            <input ref={berkas} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={unggah} />
          </div>
          <Galat pesan={galat} />
        </section>

        <aside className="panel-hasil">
          {keranjang.length === 0 ? (
            <>
              <h3>Belum Ada Produk</h3>
              <div className="kosong">
                <IkonKotak ukuran={46} />
                <span>Letakkan produk di nampan, sistem membacanya otomatis.</span>
              </div>
              {ditolak
                ? <div className="kotak-status err"><b>Kamera tidak dapat diakses</b>Izinkan kamera di pengaturan browser, atau unggah foto produk.</div>
                : info && <div className="kotak-status err"><b>Produk tidak terdeteksi</b>Arahkan produk ke area kamera, lalu coba pindai kembali.</div>}
            </>
          ) : (
            <>
              <h3>Hasil Deteksi</h3>
              <ul className="daftar-hasil">
                {keranjang.map((i) => (
                  <li key={i.produk_id}>
                    <div>
                      <b>{i.nama}</b>
                      {yakin(i.nama) !== null && <small className={i.ragu ? "ragu-teks" : ""}>Confidence {yakin(i.nama)}%</small>}
                      <small className="jml">Jumlah : {i.jumlah}</small>
                    </div>
                    <span className="qty">
                      {i.ragu && <em className="lencana">Perlu diperiksa</em>}
                      {sisa[i.produk_id] !== undefined && sisa[i.produk_id] <= 2 && <em className="lencana err">Sisa stok {sisa[i.produk_id]}</em>}
                    </span>
                  </li>
                ))}
              </ul>
              {catatan
                ? <div className="kotak-status err"><b>Stok tidak mencukupi</b>{catatan}</div>
                : ragu.length > 0
                  ? <div className="kotak-status warn"><b>Periksa {ragu.length} produk</b>Keyakinan sistem rendah. Pastikan nama dan jumlahnya sudah benar, atau ubah di halaman berikutnya.</div>
                  : info && <div className="kotak-status ok"><b>Produk berhasil dikenali</b>Produk telah ditambahkan ke daftar.</div>}
            </>
          )}
          {deteksi?.perlu_tinjau?.length > 0 && (
            <section className="hasil-tinjauan" aria-live="polite">
              <h3>Perlu ditinjau</h3>
              <p className="redup">Kandidat ini tidak ditambahkan otomatis ke keranjang.</p>
              <ul className="daftar-hasil">
                {deteksi.perlu_tinjau.map((k, i) => (
                  <li key={`${k.kelas}-${i}`}>
                    <div>
                      <b>{k.nama || k.kelas}</b>
                      <small>{k.alasan === "kelas_tidak_dikenal" ? "Kelas belum terdaftar" : "Keyakinan rendah"}</small>
                    </div>
                    <span className="qty">{Math.round(k.keyakinan * 100)}%</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <button className="tautan" onClick={() => setManual(true)}>+ Tambah produk manual</button>
        </aside>
      </div>

      <footer className="bawah-scan">
        <div className="total-scan"><span>Total sementara :</span><b>{rupiah(total)}</b></div>
        <button className="tombol lebar" disabled={keranjang.length === 0 || sibuk} onClick={lanjutBayar}>{keranjang.length === 0 ? "Tambahkan produk untuk melanjutkan" : "Lanjut ke Pembayaran"}</button>
      </footer>

      <SesiTidakAktif />
      {manual && <PilihProduk tutup={() => setManual(false)} pilih={(p) => { tambahManual(p); setManual(false); }} />}
    </main>
  );
}

function PilihProduk({ tutup, pilih }) {
  const [daftar, setDaftar] = useState(null);
  const [cari, setCari] = useState("");
  const [galat, setGalat] = useState("");
  useEffect(() => { api.get("/api/produk").then(setDaftar).catch((e) => setGalat(e.message)); }, []);
  const tampil = (daftar || []).filter((p) => p.nama.toLowerCase().includes(cari.toLowerCase()));
  return (
    <Modal judul="Tambah produk manual" tutup={tutup} lebar={520}>
      <Galat pesan={galat} />
      <input className="isian" placeholder="Cari produk…" value={cari} onChange={(e) => setCari(e.target.value)} autoFocus />
      <div className="grid-pilih">
        {daftar === null && !galat && <p className="redup">Memuat…</p>}
        {tampil.map((p) => (
          <button key={p.id} className="pilih-produk" disabled={p.tersedia < 1} onClick={() => pilih(p)}>
            <b>{p.nama}</b><span>{rupiah(p.harga)}</span><small>{p.tersedia < 1 ? "Stok habis" : `Stok ${p.tersedia}`}</small>
          </button>
        ))}
        {daftar && tampil.length === 0 && <p className="redup">Produk tidak ditemukan.</p>}
      </div>
    </Modal>
  );
}
