import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";

const Ctx = createContext(null);
const buatSesi = () => "s" + (crypto.randomUUID?.() ?? Math.random().toString(36).slice(2) + Date.now().toString(36)).replace(/[^A-Za-z0-9]/g, "");
export const useKiosk = () => useContext(Ctx);

// Menyimpan keadaan satu sesi belanja: keranjang, hasil deteksi terakhir, dan transaksi yang selesai.
export function KioskProvider({ children }) {
  const [keranjang, setKeranjang] = useState([]); // {produk_id, nama, harga, stok, jumlah, sumber, ragu}
  const [deteksi, setDeteksi] = useState(null);   // {riwayat_id, foto (data url), lebar, tinggi, kotak}
  const [transaksi, setTransaksi] = useState(null);

  const [sesi, setSesi] = useState(buatSesi);       // id sesi untuk stok tertahan
  const [sisa, setSisa] = useState({});              // produk_id -> stok yang masih tersedia setelah ditahan
  const [catatan, setCatatan] = useState("");        // pesan bila jumlah dipotong karena stok tidak cukup
  const pernahSinkron = useRef(false);

  const total = useMemo(() => keranjang.reduce((s, i) => s + i.harga * i.jumlah, 0), [keranjang]);

  const ubahJumlah = useCallback((id, delta) => {
    setKeranjang((k) => k.flatMap((i) => {
      if (i.produk_id !== id) return [i];
      const j = Math.min(i.jumlah + delta, 99);
      return j < 1 ? [] : [{ ...i, jumlah: j, ragu: false }];
    }));
  }, []);

  const tambahManual = useCallback((p) => {
    setKeranjang((k) => {
      const ada = k.find((i) => i.produk_id === p.id);
      if (ada) return k.map((i) => (i.produk_id === p.id ? { ...i, jumlah: Math.min(i.jumlah + 1, 99) } : i));
      return [...k, { produk_id: p.id, nama: p.nama, harga: p.harga, stok: p.stok, jumlah: 1, sumber: "manual", ragu: false }];
    });
  }, []);

  const terapkanDeteksi = useCallback((hasil, foto) => {
    setDeteksi({ riwayat_id: hasil.riwayat_id, foto, lebar: hasil.lebar, tinggi: hasil.tinggi,
      kotak: hasil.kotak, perlu_tinjau: hasil.perlu_tinjau || [], mode: hasil.mode });
    // Ganti item hasil deteksi sebelumnya, pertahankan item manual.
    setKeranjang((k) => [
      ...k.filter((i) => i.sumber === "manual"),
      ...hasil.item.map((i) => ({ produk_id: i.produk_id, nama: i.nama, harga: i.harga, stok: i.stok,
        jumlah: i.jumlah, sumber: "deteksi", ragu: i.ragu })),
    ]);
  }, []);

  const setRiwayat = useCallback((id) => setDeteksi((d) => (d ? { ...d, riwayat_id: id } : d)), []);

  // Setiap keranjang berubah: tahan stok di server, lalu pangkas jumlah yang melebihi stok tersedia.
  useEffect(() => {
    if (keranjang.length === 0 && !pernahSinkron.current) return;
    const t = setTimeout(async () => {
      try {
        const r = await api.post("/api/keranjang/sinkron", {
          sesi, item: keranjang.map((i) => ({ produk_id: i.produk_id, jumlah: i.jumlah })),
        });
        pernahSinkron.current = keranjang.length > 0;
        const peta = Object.fromEntries(r.item.map((x) => [x.produk_id, x]));
        setSisa(Object.fromEntries(r.item.map((x) => [x.produk_id, x.sisa])));
        const kurang = r.item.filter((x) => x.ditahan < x.diminta);
        if (kurang.length) {
          setKeranjang((k) => k.flatMap((i) => {
            const x = peta[i.produk_id];
            if (!x || x.ditahan >= i.jumlah) return [i];
            return x.ditahan < 1 ? [] : [{ ...i, jumlah: x.ditahan }];
          }));
          setCatatan(`Stok ${kurang.map((x) => keranjang.find((i) => i.produk_id === x.produk_id)?.nama).filter(Boolean).join(", ")} tidak mencukupi, jumlah disesuaikan.`);
        } else setCatatan("");
      } catch { /* jaringan putus: transaksi tetap divalidasi server saat bayar */ }
    }, 350);
    return () => clearTimeout(t);
  }, [keranjang, sesi]);

  const reset = useCallback(() => {
    if (pernahSinkron.current) api.hapus(`/api/keranjang/${sesi}`).catch(() => {});
    pernahSinkron.current = false;
    setKeranjang([]); setDeteksi(null); setTransaksi(null); setSisa({}); setCatatan(""); setSesi(buatSesi());
  }, [sesi]);

  return (
    <Ctx.Provider value={{ sesi, sisa, catatan, setRiwayat, keranjang, setKeranjang, total, ubahJumlah, tambahManual, deteksi, terapkanDeteksi,
      transaksi, setTransaksi, reset }}>
      {children}
    </Ctx.Provider>
  );
}
