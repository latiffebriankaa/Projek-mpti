import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import Logo from "../components/Logo";
import Ilustrasi from "../components/Ilustrasi";
import { PetugasLink, Titik } from "../components/Umum";
import { useKiosk } from "../kiosk";

export default function Selamat() {
  const nav = useNavigate();
  const { reset } = useKiosk();
  // Reset once per visit; reset changes identity when it rotates the session ID.
  useEffect(() => { reset(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const t = setTimeout(() => nav("/mulai", { replace: true }), 2600);
    return () => clearTimeout(t);
  }, [nav]);
  return (
    <main className="layar" onClick={() => nav("/mulai", { replace: true })}>
      <div className="logo-atas"><Logo varian="vertikal" /></div>
      <div className="sambutan">
        <Ilustrasi />
        <h1 className="judul-besar">Selamat Datang<br />di KasirVision!</h1>
      </div>
      <Titik aktif={1} />
      <PetugasLink />
    </main>
  );
}
