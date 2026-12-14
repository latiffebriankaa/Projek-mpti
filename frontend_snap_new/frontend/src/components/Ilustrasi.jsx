// Ilustrasi sederhana: mesin kasir kamera dengan nampan berisi kue dan bingkai pemindaian.
export default function Ilustrasi() {
  return (
    <svg viewBox="0 0 360 300" className="ilustrasi" role="img" aria-label="Ilustrasi mesin kasir pemindai produk">
      <defs>
        <linearGradient id="alas" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#F4D7D5" /><stop offset="1" stopColor="#E3A9AE" />
        </linearGradient>
      </defs>
      <ellipse cx="180" cy="268" rx="150" ry="18" fill="#EBC9C9" opacity=".6" />
      <rect x="90" y="30" width="180" height="26" rx="10" fill="#B9636F" />
      <rect x="150" y="56" width="60" height="34" fill="#D9A0A6" />
      <path d="M70 250 L110 110 H250 L290 250 Z" fill="url(#alas)" />
      <rect x="60" y="244" width="240" height="22" rx="11" fill="#C9757F" />
      <g fill="none" stroke="#B9636F" strokeWidth="5" strokeLinecap="round">
        <path d="M118 128v-16h16M242 128v-16h-16M118 214v16h16M242 214v16h-16" />
      </g>
      <rect x="128" y="150" width="46" height="46" rx="10" fill="#fff" />
      <rect x="136" y="140" width="30" height="14" rx="5" fill="#E7C3C6" />
      <circle cx="205" cy="186" r="24" fill="#F6D7A8" stroke="#D9A86A" strokeWidth="4" />
      <circle cx="205" cy="186" r="9" fill="#FFF6EF" />
      <rect x="222" y="158" width="36" height="34" rx="8" fill="#D9A0A6" />
      <path d="M195 108v-12M180 108V90M165 108v-12" stroke="#B9636F" strokeWidth="4" strokeLinecap="round" />
      <rect x="145" y="252" width="70" height="8" rx="4" fill="#fff" opacity=".85" />
      <g fill="#B9636F"><circle cx="296" cy="70" r="4" /><circle cx="64" cy="96" r="3" /><circle cx="310" cy="120" r="3" /></g>
    </svg>
  );
}
