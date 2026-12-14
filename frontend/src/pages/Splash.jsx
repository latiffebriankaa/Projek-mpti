import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import Logo from "../components/Logo";
import { Titik } from "../components/Umum";

export default function Splash() {
  const nav = useNavigate();
  useEffect(() => {
    const t = setTimeout(() => nav("/selamat-datang", { replace: true }), 2200);
    return () => clearTimeout(t);
  }, [nav]);
  return (
    <main className="layar tengah" onClick={() => nav("/selamat-datang", { replace: true })}>
      <div className="isi-tengah"><Logo besar tagline tengah /></div>
      <Titik />
    </main>
  );
}
