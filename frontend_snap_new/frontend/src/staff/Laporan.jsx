import { useCallback, useEffect, useState } from "react";
import { api, isoHari, rupiah } from "../api";
import { Galat } from "../components/Umum";

function Batang({ data, nilai, label, format, tinggi = 190 }) {
  const maks = Math.max(1, ...data.map(nilai));
  const lebar = 100 / Math.max(data.length, 1);
  const langkah = Math.ceil(data.length / 10);
  return (
    <svg viewBox={`0 0 100 ${tinggi / 4 + 14}`} className="grafik" preserveAspectRatio="none" role="img">
      {data.map((d, i) => {
        const h = (nilai(d) / maks) * (tinggi / 4);
        return (
          <g key={i}>
            <rect x={i * lebar + lebar * 0.15} y={tinggi / 4 - h} width={lebar * 0.7} height={Math.max(h, nilai(d) ? 0.6 : 0)} rx="0.6" fill="#AE5361">
              <title>{`${label(d)}: ${format(nilai(d))}`}</title>
            </rect>
            {i % langkah === 0 && <text x={i * lebar + lebar / 2} y={tinggi / 4 + 8} fontSize="3.2" textAnchor="middle" fill="#8A7578">{label(d)}</text>}
          </g>
        );
      })}
      <line x1="0" x2="100" y1={tinggi / 4} y2={tinggi / 4} stroke="#E8D9D3" strokeWidth="0.3" />
    </svg>
  );
}

export default function Laporan() {
  const hari = new Date();
  const awal = new Date(hari); awal.setDate(awal.getDate() - 6);
  const [dari, setDari] = useState(isoHari(awal));
  const [sampai, setSampai] = useState(isoHari(hari));
  const [r, setR] = useState(null);
  const [galat, setGalat] = useState("");

  const muat = useCallback(() => {
    api.get(`/api/laporan/ringkasan?dari=${dari}&sampai=${sampai}`).then((d) => { setR(d); setGalat(""); }).catch((e) => setGalat(e.message));
  }, [dari, sampai]);
  useEffect(() => { muat(); }, [muat]);

  async function unduh() {
    try {
      const b = await api.unduh(`/api/laporan/ekspor.csv?dari=${dari}&sampai=${sampai}`);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(b); a.download = `penjualan_${dari}_${sampai}.csv`; a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) { setGalat(e.message); }
  }

  return (
    <>
      <div className="judul-baris"><h2>Laporan Penjualan</h2></div>
      <div className="kartu filter">
        <label>Dari<input className="isian" type="date" value={dari} onChange={(e) => setDari(e.target.value)} /></label>
        <label>Sampai<input className="isian" type="date" value={sampai} onChange={(e) => setSampai(e.target.value)} /></label>
        <button className="tombol tipis kecil" onClick={unduh}>Unduh CSV</button>
      </div>
      <Galat pesan={galat} />
      {r && (
        <>
          <div className="kpi">
            <div className="kartu"><b>{rupiah(r.omzet)}</b><span>Omzet</span></div>
            <div className="kartu"><b>{r.jumlah_transaksi}</b><span>Transaksi</span></div>
            <div className="kartu"><b>{rupiah(r.rata_rata)}</b><span>Rata-rata per transaksi</span></div>
            <div className="kartu"><b>{r.transaksi_batal}</b><span>Dibatalkan</span></div>
          </div>
          <div className="dua-kolom">
            <div className="kartu"><h3>Omzet harian</h3>
              <Batang data={r.harian} nilai={(d) => d.omzet} label={(d) => d.tanggal.slice(5)} format={rupiah} /></div>
            <div className="kartu"><h3>Jam ramai (jumlah transaksi)</h3>
              <Batang data={r.per_jam.map((n, j) => ({ n, j }))} nilai={(d) => d.n} label={(d) => String(d.j)} format={(v) => `${v} transaksi`} /></div>
          </div>
          <div className="dua-kolom">
            <div className="kartu tabel-bungkus"><h3>Produk terlaris</h3>
              <table className="tabel"><thead><tr><th>Produk</th><th className="kn">Terjual</th><th className="kn">Pendapatan</th></tr></thead>
                <tbody>{r.terlaris.map((p) => <tr key={p.nama}><td>{p.nama}</td><td className="kn">{p.terjual}</td><td className="kn">{rupiah(p.pendapatan)}</td></tr>)}
                  {r.terlaris.length === 0 && <tr><td colSpan="3" className="redup">Belum ada penjualan.</td></tr>}</tbody></table></div>
            <div className="kartu tabel-bungkus"><h3>Stok menipis</h3>
              <table className="tabel"><thead><tr><th>Produk</th><th className="kn">Stok</th><th className="kn">Minimum</th></tr></thead>
                <tbody>{r.stok_menipis.map((p) => <tr key={p.id}><td>{p.nama}</td><td className="kn negatif">{p.stok}</td><td className="kn">{p.stok_minimum}</td></tr>)}
                  {r.stok_menipis.length === 0 && <tr><td colSpan="3" className="redup">Semua stok aman.</td></tr>}</tbody></table></div>
          </div>
        </>
      )}
    </>
  );
}
