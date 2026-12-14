import { useEffect, useMemo, useState } from "react";
import { api, isoHari, rupiah } from "../api";
import { Galat } from "../components/Umum";

// Kurva halus melalui titik-titik (Catmull-Rom diubah ke Bezier)
function kurva(p) {
  if (p.length < 2) return "";
  let d = `M${p[0].x},${p[0].y}`;
  for (let i = 0; i < p.length - 1; i++) {
    const p0 = p[i - 1] || p[i], p1 = p[i], p2 = p[i + 1], p3 = p[i + 2] || p2;
    const c1x = p1.x + (p2.x - p0.x) / 6, c1y = p1.y + (p2.y - p0.y) / 6;
    const c2x = p2.x - (p3.x - p1.x) / 6, c2y = p2.y - (p3.y - p1.y) / 6;
    d += ` C${c1x},${c1y} ${c2x},${c2y} ${p2.x},${p2.y}`;
  }
  return d;
}

const singkat = (n) => (n >= 1_000_000 ? `${+(n / 1_000_000).toFixed(1)}Jt` : n >= 1000 ? `${+(n / 1000).toFixed(0)}K` : String(n));

function langkahBagus(maks) {
  const kasar = Math.max(maks, 1) / 4;
  const p = Math.pow(10, Math.floor(Math.log10(kasar)));
  const f = kasar / p;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p;
}

function GrafikArea({ data }) {
  const [hover, setHover] = useState(null);
  const L = 640, T = 200, kiri = 48, kanan = 14, atas = 26, bawah = 28;
  const langkah = langkahBagus(Math.max(...data.map((d) => d.nilai), 0));
  const maks = langkah * 4;
  const x = (i) => kiri + (data.length > 1 ? (i / (data.length - 1)) * (L - kiri - kanan) : 0);
  const y = (v) => atas + (1 - v / maks) * (T - atas - bawah);
  const titik = data.map((d, i) => ({ x: x(i), y: y(d.nilai) }));
  const jalur = kurva(titik);
  const idxMaks = data.reduce((m, d, i) => (d.nilai > data[m].nilai ? i : m), 0);
  const aktif = hover ?? (data[idxMaks]?.nilai > 0 ? idxMaks : null);
  const langkahLabel = Math.ceil(data.length / 8);

  function gerak(e) {
    const r = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * L;
    let terdekat = 0;
    titik.forEach((t, i) => { if (Math.abs(t.x - px) < Math.abs(titik[terdekat].x - px)) terdekat = i; });
    setHover(terdekat);
  }

  return (
    <svg viewBox={`0 0 ${L} ${T}`} className="grafik-area" onMouseMove={gerak} onMouseLeave={() => setHover(null)} role="img" aria-label="Grafik penjualan">
      <defs><linearGradient id="isi-area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#AE5361" stopOpacity=".28" /><stop offset="1" stopColor="#AE5361" stopOpacity="0" /></linearGradient></defs>
      {[0, 1, 2, 3, 4].map((k) => (
        <g key={k}>
          <line x1={kiri} x2={L - kanan} y1={y(k * langkah)} y2={y(k * langkah)} stroke="#E8D9D3" strokeWidth="1" />
          <text x={kiri - 8} y={y(k * langkah) + 3.5} textAnchor="end" fontSize="10" fill="#807378">{singkat(k * langkah)}</text>
        </g>
      ))}
      {data.map((d, i) => i % langkahLabel === 0 && <text key={i} x={x(i)} y={T - 8} textAnchor="middle" fontSize="10" fill="#807378">{d.label}</text>)}
      {titik.length > 1 && <path d={`${jalur} L${titik[titik.length - 1].x},${y(0)} L${titik[0].x},${y(0)} Z`} fill="url(#isi-area)" />}
      <path d={jalur} fill="none" stroke="#AE5361" strokeWidth="2.2" strokeLinecap="round" />
      {titik.map((t, i) => <circle key={i} cx={t.x} cy={t.y} r={aktif === i ? 5 : 3} fill={aktif === i ? "#fff" : "#AE5361"} stroke="#AE5361" strokeWidth="2" />)}
      {aktif !== null && (
        <g>
          <rect x={Math.min(Math.max(titik[aktif].x - 38, 2), L - 78)} y={titik[aktif].y - 30} width="76" height="20" rx="6" fill="#AE5361" />
          <text x={Math.min(Math.max(titik[aktif].x, 40), L - 40)} y={titik[aktif].y - 16.5} textAnchor="middle" fontSize="10.5" fill="#fff" fontWeight="600">{data[aktif].label}, {singkat(data[aktif].nilai)}</text>
        </g>
      )}
    </svg>
  );
}

export default function Dashboard() {
  const [rentang, setRentang] = useState(7);
  const [hariIni, setHariIni] = useState(null);
  const [seri, setSeri] = useState(null);
  const [totalProduk, setTotalProduk] = useState(null);
  const [galat, setGalat] = useState("");

  useEffect(() => {
    const h = isoHari(new Date());
    Promise.all([api.get(`/api/laporan/ringkasan?dari=${h}&sampai=${h}`), api.get("/api/produk")])
      .then(([r, p]) => { setHariIni(r); setTotalProduk(p.length); })
      .catch((e) => setGalat(e.message));
  }, []);

  useEffect(() => {
    const a = new Date(); a.setDate(a.getDate() - (rentang - 1));
    api.get(`/api/laporan/ringkasan?dari=${isoHari(a)}&sampai=${isoHari(new Date())}`)
      .then((r) => setSeri(r.harian)).catch((e) => setGalat(e.message));
  }, [rentang]);

  const data = useMemo(() => (seri || []).map((d) => {
    const t = new Date(d.tanggal + "T00:00:00");
    return { nilai: d.omzet, label: rentang <= 7 ? t.toLocaleDateString("id-ID", { weekday: "short" }) : `${t.getDate()}/${t.getMonth() + 1}` };
  }), [seri, rentang]);

  return (
    <>
      <div className="judul-baris"><h2>Dashboard Admin</h2></div>
      <Galat pesan={galat} />
      <div className="kpi">
        <div className="kartu kpi-pusat"><span>Total Produk</span><b>{totalProduk ?? "…"}</b></div>
        <div className="kartu kpi-pusat"><span>Stok Menipis</span><b>{hariIni ? hariIni.stok_menipis.length : "…"}</b></div>
        <div className="kartu kpi-pusat"><span>Transaksi Hari ini</span><b>{hariIni ? hariIni.jumlah_transaksi : "…"}</b></div>
        <div className="kartu kpi-pusat"><span>Total Penjualan</span><b>{hariIni ? rupiah(hariIni.omzet) : "…"}</b></div>
      </div>
      <section className="kartu grafik-kartu">
        <div className="grafik-kepala">
          <h3><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#AE5361" strokeWidth="2.4" strokeLinecap="round"><path d="M5 20v-6M12 20V6M19 20v-10" /></svg> Grafik Penjualan</h3>
          <select className="pilih-rentang" value={rentang} onChange={(e) => setRentang(Number(e.target.value))} aria-label="Rentang waktu">
            <option value={7}>7 Hari Terakhir</option><option value={14}>14 Hari Terakhir</option><option value={30}>30 Hari Terakhir</option>
          </select>
        </div>
        {seri ? <GrafikArea data={data} /> : <p className="redup">Memuat…</p>}
      </section>
      {hariIni && hariIni.stok_menipis.length > 0 && (
        <section className="kartu tabel-bungkus"><h3>Perlu ditambah stoknya</h3>
          <table className="tabel"><thead><tr><th>Produk</th><th className="kn">Stok</th><th className="kn">Minimum</th></tr></thead>
            <tbody>{hariIni.stok_menipis.map((p) => <tr key={p.id}><td>{p.nama}</td><td className="kn negatif">{p.stok}</td><td className="kn">{p.stok_minimum}</td></tr>)}</tbody></table>
        </section>
      )}
    </>
  );
}
