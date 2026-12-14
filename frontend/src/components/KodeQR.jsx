// Pola mirip kode QR untuk pembayaran SIMULASI. Bukan kode pembayaran sungguhan dan tidak dapat dipindai.
function acak(seed) {
  let s = seed >>> 0;
  return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
}

export default function KodeQR({ benih = 1, ukuran = 150 }) {
  const n = 25;
  const r = acak(benih * 7919 + 13);
  const sel = [];
  const pencari = (x, y) => (x < 7 && y < 7) || (x >= n - 7 && y < 7) || (x < 7 && y >= n - 7);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    if (pencari(x, y)) continue;
    if (r() > 0.52) sel.push(<rect key={`${x}-${y}`} x={x} y={y} width="1" height="1" />);
  }
  const mata = (ox, oy) => (
    <g key={`${ox}${oy}`} transform={`translate(${ox} ${oy})`}>
      <rect width="7" height="7" /><rect x="1" y="1" width="5" height="5" fill="#fff" /><rect x="2" y="2" width="3" height="3" />
    </g>
  );
  return (
    <svg width={ukuran} height={ukuran} viewBox={`-1 -1 ${n + 2} ${n + 2}`} shapeRendering="crispEdges" role="img" aria-label="Kode QRIS simulasi">
      <rect x="-1" y="-1" width={n + 2} height={n + 2} fill="#fff" />
      <g fill="#3D2B2E">{sel}{mata(0, 0)}{mata(n - 7, 0)}{mata(0, n - 7)}</g>
    </svg>
  );
}
