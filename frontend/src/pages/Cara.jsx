import { useNavigate } from "react-router-dom";
import Logo from "../components/Logo";
import { IkonKotak, IkonKeranjang, IkonPindai } from "../components/Ikon";
import { PetugasLink } from "../components/Umum";

const langkah = [
  { no: "01", ikon: <IkonKotak />, judul: "Letakkan Produk", teks: "Taruh semua barang di atas nampan dengan jarak antarbarang agar tidak saling menutupi." },
  { no: "02", ikon: <IkonPindai />, judul: "Pindai Produk", teks: "Arahkan nampan ke kamera lalu ketuk Pindai. Sistem mengenali produknya secara otomatis." },
  { no: "03", ikon: <IkonKeranjang />, judul: "Periksa Pesanan", teks: "Cek daftar belanja, ubah jumlah bila perlu, lalu lakukan pembayaran." },
];

export default function Cara() {
  const nav = useNavigate();
  return (
    <main className="layar">
      <div className="logo-atas"><Logo varian="vertikal" /></div>
      <div className="cara">
        <h2 className="judul-sedang">Bagaimana Cara Menggunakannya?</h2>
        <p className="redup">Ikuti tiga langkah mudah berikut</p>
        <div className="kartu-langkah">
          {langkah.map((l) => (
            <div className="langkah" key={l.no}>
              <div className="langkah-ikon">{l.ikon}</div>
              <span className="langkah-no">{l.no}</span>
              <h3>{l.judul}</h3>
              <p>{l.teks}</p>
            </div>
          ))}
        </div>
        <button className="tombol" onClick={() => nav("/scan")}>Mulai Pemindaian</button>
      </div>
      <PetugasLink />
    </main>
  );
}
