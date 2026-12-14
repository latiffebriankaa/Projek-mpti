import { useNavigate } from "react-router-dom";
import Logo from "../components/Logo";
import Ilustrasi from "../components/Ilustrasi";
import { PetugasLink, Titik } from "../components/Umum";

export default function Mulai() {
  const nav = useNavigate();
  return (
    <main className="layar">
      <div className="logo-atas"><Logo varian="vertikal" /></div>
      <div className="sambutan">
        <Ilustrasi />
        <div className="teks-sambutan">
          <h2 className="subjudul-rose">Belanja Jadi Lebih Mudah</h2>
          <p>Cukup letakkan barang di atas nampan, biarkan kamera mengenali produknya, lalu bayar dalam hitungan detik tanpa antre lama.</p>
          <button className="tombol" onClick={() => nav("/cara")}>Mulai Sekarang</button>
        </div>
      </div>
      <Titik aktif={2} />
      <PetugasLink />
    </main>
  );
}
