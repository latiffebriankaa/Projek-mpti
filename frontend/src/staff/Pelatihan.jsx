import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import LabelKotak from "../components/LabelKotak";
import { Galat } from "../components/Umum";

const MAKS_FOTO = 8 * 1024 * 1024;
const TIPE_FOTO = ["image/jpeg", "image/png", "image/webp"];

function grupBaru() {
  return globalThis.crypto?.randomUUID?.() || `capture-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export default function Pelatihan() {
  const [produk, setProduk] = useState([]);
  const [produkId, setProdukId] = useState("");
  const [group, setGroup] = useState(grupBaru);
  const [frame, setFrame] = useState(null);
  const [kotak, setKotak] = useState(null);
  const [sampelSesi, setSampelSesi] = useState([]);
  const [dataset, setDataset] = useState(null);
  const [galatProduk, setGalatProduk] = useState("");
  const [galatDataset, setGalatDataset] = useState("");
  const [galatFrame, setGalatFrame] = useState("");
  const [galatSimpan, setGalatSimpan] = useState("");
  const [berhasil, setBerhasil] = useState("");
  const [kameraAktif, setKameraAktif] = useState(false);
  const [kameraMemuat, setKameraMemuat] = useState(false);
  const [galatKamera, setGalatKamera] = useState("");
  const [menyimpan, setMenyimpan] = useState(false);
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);

  const muatDataset = useCallback(async () => {
    try {
      setDataset(await api.get("/api/model/dataset"));
      setGalatDataset("");
    } catch (e) {
      setGalatDataset(e.message);
    }
  }, []);

  useEffect(() => {
    let aktif = true;
    api.get("/api/produk?semua=true")
      .then((daftar) => { if (aktif) setProduk(daftar.filter((p) => p.aktif)); })
      .catch((e) => { if (aktif) setGalatProduk(e.message); });
    muatDataset();
    return () => {
      aktif = false;
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    };
  }, [muatDataset]);

  useEffect(() => {
    if (!frame?.url) return undefined;
    return () => URL.revokeObjectURL(frame.url);
  }, [frame]);

  async function aktifkanKamera() {
    setGalatKamera("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setGalatKamera("Kamera tidak tersedia di peramban ini. Unggah foto sebagai gantinya.");
      return;
    }
    setKameraMemuat(true);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
      streamRef.current = stream;
      videoRef.current.srcObject = stream;
      await videoRef.current.play();
      setKameraAktif(true);
    } catch (e) {
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      setGalatKamera(
        e.name === "NotAllowedError" || e.name === "PermissionDeniedError"
          ? "Izin kamera ditolak. Izinkan kamera di pengaturan peramban atau unggah foto secara manual."
          : "Kamera tidak dapat dibuka. Periksa izin dan sambungan kamera, atau unggah foto secara manual."
      );
    } finally {
      setKameraMemuat(false);
    }
  }

  function hentikanKamera() {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setKameraAktif(false);
  }

  function pilihProduk(e) {
    const id = e.target.value;
    if (id === produkId) return;
    setProdukId(id);
    setGroup(grupBaru());
    setSampelSesi([]);
    setBerhasil("");
  }

  function pilihFrame(blob, nama) {
    setFrame({ blob, nama, url: URL.createObjectURL(blob) });
    setKotak(null);
    setGalatFrame("");
    setGalatSimpan("");
    setBerhasil("");
  }

  function ambilFrame() {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video?.videoWidth || !canvas) {
      setGalatFrame("Kamera belum menampilkan gambar. Tunggu sebentar lalu coba lagi.");
      return;
    }
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => {
      if (!blob) {
        setGalatFrame("Foto kamera gagal dibuat. Coba ambil ulang atau unggah foto.");
        return;
      }
      if (blob.size > MAKS_FOTO) {
        setGalatFrame("Foto melebihi batas 8 MB API. Gunakan foto yang lebih kecil.");
        return;
      }
      pilihFrame(blob, `kamera-${Date.now()}.jpg`);
    }, "image/jpeg", 0.9);
  }

  function unggahFrame(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (!TIPE_FOTO.includes(file.type)) {
      setGalatFrame("Gunakan foto JPEG, PNG, atau WebP.");
      return;
    }
    if (file.size > MAKS_FOTO) {
      setGalatFrame("Foto melebihi batas 8 MB API. Pilih foto yang lebih kecil.");
      return;
    }
    pilihFrame(file, file.name);
  }

  function buangFrame() {
    setFrame(null);
    setKotak(null);
    setGalatFrame("");
    setGalatSimpan("");
    setBerhasil("");
  }

  function sesiBaru() {
    setGroup(grupBaru());
    setSampelSesi([]);
    setBerhasil("");
  }

  async function simpanSampel() {
    if (!produkId || !frame || !kotak || kotak[2] - kotak[0] < 0.02 || kotak[3] - kotak[1] < 0.02) {
      setGalatSimpan("Pilih produk, foto, dan gambar kotak valid sebelum menyimpan.");
      return;
    }
    setMenyimpan(true);
    setGalatSimpan("");
    setBerhasil("");
    const form = new FormData();
    form.append("foto", frame.blob, frame.nama);
    form.append("produk_id", produkId);
    form.append("kotak", JSON.stringify(kotak));
    form.append("capture_group", group);
    try {
      const hasil = await api.unggah("/api/model/sampel", form);
      setSampelSesi((daftar) => [hasil, ...daftar]);
      setBerhasil(`Sampel #${hasil.id} tersimpan pada split ${hasil.split}.`);
      setFrame(null);
      setKotak(null);
      await muatDataset();
    } catch (e) {
      setGalatSimpan(`Sampel gagal disimpan: ${e.message}`);
    } finally {
      setMenyimpan(false);
    }
  }

  const kelasAktif = dataset?.kelas?.find((item) => item.produk_id === Number(produkId));
  const kotakValid = kotak && kotak[2] - kotak[0] >= 0.02 && kotak[3] - kotak[1] >= 0.02;

  return (
    <>
      <div className="judul-baris"><h2>Pelatihan Kamera</h2></div>
      <p className="redup">Pilih satu produk, ambil atau unggah foto, lalu tandai kotak produk sebelum menyimpan sebagai sampel.</p>
      <Galat pesan={galatProduk} />

      <section className="kartu pelatihan-pilihan" aria-label="Sesi pengambilan sampel">
        <label>Produk
          <select className="isian" value={produkId} onChange={pilihProduk} disabled={Boolean(frame) || menyimpan} aria-label="Pilih produk untuk sampel">
            <option value="">Pilih produk aktif</option>
            {produk.map((p) => <option key={p.id} value={p.id}>{p.nama} ({p.nama_kelas})</option>)}
          </select>
        </label>
        <div className="pelatihan-sesi">
          <span>Grup pengambilan: <code>{group}</code></span>
          <button type="button" className="tombol tipis kecil" onClick={sesiBaru} disabled={!produkId || Boolean(frame) || menyimpan}>
            Mulai sesi baru
          </button>
        </div>
        {produk.length === 0 && !galatProduk && <p className="redup">Belum ada produk aktif untuk didaftarkan.</p>}
        {frame && <small className="redup">Simpan atau buang foto terpilih sebelum mengganti produk atau sesi.</small>}
      </section>

      <div className="pelatihan-grid">
        <section className="kartu" aria-label="Kamera dan foto">
          <h3>Kamera</h3>
          {galatKamera && <Galat pesan={galatKamera} />}
          <div className="pelatihan-kamera">
            <video ref={videoRef} autoPlay muted playsInline aria-label="Pratinjau kamera langsung" />
            {!kameraAktif && <span>{galatKamera ? "Kamera tidak aktif" : "Kamera belum diaktifkan"}</span>}
          </div>
          <div className="pelatihan-aksi">
            {!kameraAktif
              ? <button type="button" className="tombol kecil" onClick={aktifkanKamera} disabled={!produkId || kameraMemuat || menyimpan}>
                {kameraMemuat ? "Meminta izin…" : "Aktifkan kamera"}
              </button>
              : <>
                <button type="button" className="tombol kecil" onClick={ambilFrame} disabled={!produkId || Boolean(frame) || menyimpan}>Ambil foto terpilih</button>
                <button type="button" className="tombol tipis kecil" onClick={hentikanKamera}>Matikan kamera</button>
              </>}
          </div>
          <div className="pelatihan-upload">
            <label htmlFor="foto-sampel">Atau unggah foto (JPEG, PNG, WebP; maks. 8 MB)</label>
            <input id="foto-sampel" className="isian" type="file" accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
              onChange={unggahFrame} disabled={!produkId || Boolean(frame) || menyimpan} />
          </div>
          <canvas ref={canvasRef} hidden />
          <Galat pesan={galatFrame} />
        </section>

        <section className="kartu pelatihan-dataset" aria-label="Kesiapan dataset">
          <div className="judul-baris">
            <h3>Kesiapan dataset</h3>
            {dataset && <span className={`lencana ${dataset.siap ? "dataset-siap" : ""}`}>{dataset.siap ? "Siap" : "Belum siap"}</span>}
          </div>
          <Galat pesan={galatDataset} />
          {!dataset && !galatDataset && <p className="redup">Memuat status dataset…</p>}
          {dataset && <>
            <p className="redup">{kelasAktif ? `Kelas ${kelasAktif.nama_kelas}` : "Ringkasan seluruh kelas aktif."}</p>
            {(kelasAktif ? [kelasAktif] : dataset.kelas).map((item) => (
              <div className="dataset-kelas" key={item.produk_id}>
                <b>{item.nama_kelas}</b>
                <span>{item.jumlah_sampel} foto · {item.jumlah_berlabel} berlabel</span>
                <small>Train {item.split.train} · Val {item.split.val} · Test {item.split.test}</small>
              </div>
            ))}
            {dataset.kelas.length === 0 && <p className="redup">Belum ada sampel tersimpan.</p>}
            {(kelasAktif ? kelasAktif.peringatan.map((pesan) => ({ pesan })) : dataset.peringatan).map((warning, index) => (
              <small className="negatif" key={`${warning.produk_id || "dataset"}-${index}`}>{warning.pesan}</small>
            ))}
          </>}
        </section>
      </div>

      <section className="kartu pelatihan-frame" aria-label="Foto terpilih dan anotasi">
        <h3>Foto terpilih dan anotasi</h3>
        {!frame
          ? <p className="redup">Belum ada foto terpilih. Foto langsung hanya menjadi sampel setelah kotak dikonfirmasi dan disimpan.</p>
          : <>
            <LabelKotak key={frame.url} src={frame.url} alt="Pratinjau foto terpilih untuk anotasi" kotak={kotak} onChange={setKotak} />
            <div className="pelatihan-aksi">
              <button type="button" className="tombol kecil" onClick={simpanSampel} disabled={!kotakValid || menyimpan}>
                {menyimpan ? "Menyimpan…" : "Konfirmasi kotak dan simpan"}
              </button>
              <button type="button" className="tombol tipis kecil" onClick={buangFrame} disabled={menyimpan}>Buang foto</button>
            </div>
          </>}
        <Galat pesan={galatSimpan} />
        {berhasil && <p className="pelatihan-berhasil" role="status">{berhasil}</p>}
      </section>

      <section className="kartu" aria-label="Sampel sesi saat ini">
        <h3>Sampel tersimpan pada sesi ini ({sampelSesi.length})</h3>
        {sampelSesi.length === 0
          ? <p className="redup">Belum ada sampel tersimpan pada grup ini.</p>
          : <ul className="pelatihan-daftar">{sampelSesi.map((item) => (
            <li key={item.id}>Sampel #{item.id} · split <b>{item.split}</b> · label {item.label_status}</li>
          ))}</ul>}
      </section>
    </>
  );
}
