import { useId } from "react";

// Logo KasirVision: mata dengan kurung bidik (viewfinder) pada pupil.
// terang = versi untuk latar gelap (sidebar).
export function Mata({ ukuran = 56, terang = false }) {
  const id = useId().replace(/:/g, "");
  const dalam = terang ? "#FFF1EC" : "#FBE7E2";
  const gelap = terang ? "#FFF1EC" : "#4A2A28";
  return (
    <svg width={ukuran} height={ukuran * 0.6} viewBox="0 0 120 72" aria-hidden="true">
      <defs>
        <linearGradient id={`g${id}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#DDA1A6" />
          <stop offset="1" stopColor="#9A5459" />
        </linearGradient>
      </defs>
      <path d="M3 38C32 2 90 -2 117 31C88 68 30 74 3 38Z" fill={`url(#g${id})`} transform="rotate(-9 60 36)" />
      <path d="M22 40C42 14 82 14 99 33C78 60 40 62 22 40Z" fill={dalam} transform="rotate(7 60 36)" />
      <circle cx="60" cy="36" r="10.5" fill={gelap} />
      <circle cx="56.5" cy="32.5" r="2.4" fill={dalam} opacity=".9" />
      <g fill="none" stroke={gelap} strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
        <path d="M42 28v-6h6M78 28v-6h-6M42 44v6h6M78 44v6h-6" />
      </g>
    </svg>
  );
}

// Ikon aplikasi (kotak bergradasi) untuk favicon atau tombol.
export function IkonAplikasi({ ukuran = 48 }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg width={ukuran} height={ukuran} viewBox="0 0 64 64" aria-hidden="true">
      <defs>
        <linearGradient id={`a${id}`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#D58F96" /><stop offset="1" stopColor="#8A4A4E" /></linearGradient>
      </defs>
      <rect width="64" height="64" rx="15" fill={`url(#a${id})`} />
      <g transform="translate(7 17) scale(.4)"><path d="M3 38C32 2 90 -2 117 31C88 68 30 74 3 38Z" fill="#FBE7E2" opacity=".35" transform="rotate(-9 60 36)" />
        <path d="M22 40C42 14 82 14 99 33C78 60 40 62 22 40Z" fill="#FBE7E2" transform="rotate(7 60 36)" />
        <circle cx="60" cy="36" r="10.5" fill="#4A2A28" /></g>
    </svg>
  );
}

// varian: "horizontal" (ikon di kiri teks) atau "vertikal" (ikon di atas teks)
export default function Logo({ besar = false, tagline = false, tengah = false, terang = false, varian }) {
  const v = varian || (besar || tengah ? "vertikal" : "horizontal");
  const warnaKasir = terang ? "#FFF1EC" : "#4A2F2C";
  const warnaVision = terang ? "#E7B3B7" : "#B0646C";
  const ikon = v === "vertikal" ? (besar ? 150 : 84) : 46;
  return (
    <div className={`logo logo-${v} ${besar ? "logo-besar" : ""}`}>
      <Mata ukuran={ikon} terang={terang} />
      <div className="logo-teks">
        <span className="logo-nama"><b style={{ color: warnaKasir }}>Kasir</b><span style={{ color: warnaVision }}>Vision</span></span>
        {tagline && <span className="logo-tag" style={{ color: warnaKasir }}>SMART SELF CHECKOUT</span>}
      </div>
    </div>
  );
}
