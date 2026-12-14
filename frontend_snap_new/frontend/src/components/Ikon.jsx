const dasar = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round" };

export const IkonKamera = ({ ukuran = 40 }) => (
  <svg width={ukuran} height={ukuran} viewBox="0 0 24 24" {...dasar}>
    <path d="M3 8a2 2 0 0 1 2-2h2l1.5-2h7L17 6h2a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
    <circle cx="12" cy="13" r="3.6" />
  </svg>
);
export const IkonKotak = ({ ukuran = 40 }) => (
  <svg width={ukuran} height={ukuran} viewBox="0 0 24 24" {...dasar}>
    <path d="M21 8 12 3 3 8v8l9 5 9-5z" /><path d="m3 8 9 5 9-5M12 13v8" />
  </svg>
);
export const IkonPindai = ({ ukuran = 40 }) => (
  <svg width={ukuran} height={ukuran} viewBox="0 0 24 24" {...dasar}>
    <path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3M4 12h16" />
  </svg>
);
export const IkonKeranjang = ({ ukuran = 40 }) => (
  <svg width={ukuran} height={ukuran} viewBox="0 0 24 24" {...dasar}>
    <path d="M3 4h2l2.4 11.2a1 1 0 0 0 1 .8h8.8a1 1 0 0 0 1-.8L20 8H6.2" /><circle cx="9.5" cy="20" r="1.3" /><circle cx="17" cy="20" r="1.3" />
  </svg>
);
export const IkonCentang = ({ ukuran = 40 }) => (
  <svg width={ukuran} height={ukuran} viewBox="0 0 24 24" {...dasar} strokeWidth="2.6"><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>
);

export const IkonDashboard = ({ ukuran = 18 }) => (
  <svg width={ukuran} height={ukuran} viewBox="0 0 24 24" {...dasar}><rect x="3" y="3" width="7.5" height="9" rx="1.5" /><rect x="13.5" y="3" width="7.5" height="5.5" rx="1.5" /><rect x="13.5" y="12" width="7.5" height="9" rx="1.5" /><rect x="3" y="15.5" width="7.5" height="5.5" rx="1.5" /></svg>
);
export const IkonStok = ({ ukuran = 18 }) => (
  <svg width={ukuran} height={ukuran} viewBox="0 0 24 24" {...dasar}><path d="m12 3 9 4.5-9 4.5-9-4.5z" /><path d="m3 12 9 4.5 9-4.5M3 16.5 12 21l9-4.5" /></svg>
);
export const IkonStruk = ({ ukuran = 18 }) => (
  <svg width={ukuran} height={ukuran} viewBox="0 0 24 24" {...dasar}><path d="M6 3h12v18l-3-2-3 2-3-2-3 2z" /><path d="M9 8h6M9 12h6" /></svg>
);
export const IkonGrafik = ({ ukuran = 18 }) => (
  <svg width={ukuran} height={ukuran} viewBox="0 0 24 24" {...dasar}><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /></svg>
);
export const IkonPengguna = ({ ukuran = 18 }) => (
  <svg width={ukuran} height={ukuran} viewBox="0 0 24 24" {...dasar}><circle cx="9" cy="8" r="3.5" /><path d="M2.5 20c.6-3.5 3.2-5.5 6.5-5.5s5.9 2 6.5 5.5M16 4.8a3.5 3.5 0 0 1 0 6.4M18 14.8c2 .7 3.2 2.4 3.5 5.2" /></svg>
);
export const IkonKiosk = ({ ukuran = 18 }) => (
  <svg width={ukuran} height={ukuran} viewBox="0 0 24 24" {...dasar}><rect x="3" y="4" width="18" height="12" rx="2" /><path d="M8 20h8M12 16v4" /></svg>
);
export const IkonKeluar = ({ ukuran = 18 }) => (
  <svg width={ukuran} height={ukuran} viewBox="0 0 24 24" {...dasar}><path d="M10 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h5M15 8l4 4-4 4M19 12H9" /></svg>
);
