import { useEffect } from "react";
import { Link } from "react-router-dom";
import Logo from "./Logo";

export function Titik({ aktif = 0, jumlah = 3 }) {
  return (
    <div className="titik" aria-hidden="true">
      {Array.from({ length: jumlah }).map((_, i) => <span key={i} className={i === aktif ? "on" : ""} />)}
    </div>
  );
}

export function PetugasLink() {
  return <Link to="/petugas" className="petugas-link">Menu petugas</Link>;
}

export function Modal({ judul, tutup, children, lebar = 460 }) {
  useEffect(() => {
    const f = (e) => e.key === "Escape" && tutup();
    window.addEventListener("keydown", f);
    return () => window.removeEventListener("keydown", f);
  }, [tutup]);
  return (
    <div className="modal-latar" onMouseDown={(e) => e.target === e.currentTarget && tutup()}>
      <div className="modal" style={{ maxWidth: lebar }} role="dialog" aria-modal="true" aria-label={judul}>
        <div className="modal-kepala"><h3>{judul}</h3><button className="ikon-tutup" onClick={tutup} aria-label="Tutup">×</button></div>
        {children}
      </div>
    </div>
  );
}

export function Galat({ pesan }) {
  return pesan ? <div className="galat" role="alert">{pesan}</div> : null;
}

export function Kepala({ judul }) {
  return (
    <header className="kepala">
      <Logo />
      <h1>{judul}</h1>
    </header>
  );
}
