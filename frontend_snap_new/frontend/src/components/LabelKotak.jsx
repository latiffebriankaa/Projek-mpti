import { useRef, useState } from "react";

const BATAS = 0.02;
const batasi = (nilai) => Math.min(1, Math.max(0, nilai));

export default function LabelKotak({ src, alt, kotak, onChange }) {
  const [drag, setDrag] = useState(null);
  const areaRef = useRef(null);

  function titik(e) {
    const area = areaRef.current.getBoundingClientRect();
    return {
      x: batasi((e.clientX - area.left) / area.width),
      y: batasi((e.clientY - area.top) / area.height),
    };
  }

  function mulai(e) {
    if (e.button !== 0 && e.pointerType !== "touch") return;
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    const sudut = e.target.dataset.sudut;
    if (sudut !== undefined && kotak) {
      setDrag({ jenis: "sudut", sudut: Number(sudut) });
      return;
    }
    const awal = titik(e);
    setDrag({ jenis: "gambar", awal });
    onChange([awal.x, awal.y, awal.x, awal.y]);
  }

  function gerak(e) {
    if (!drag) return;
    const { x, y } = titik(e);
    if (drag.jenis === "gambar") {
      onChange([
        Math.min(drag.awal.x, x),
        Math.min(drag.awal.y, y),
        Math.max(drag.awal.x, x),
        Math.max(drag.awal.y, y),
      ]);
      return;
    }

    const [x1, y1, x2, y2] = kotak;
    const batasSudut = [
      [Math.min(x, x2 - BATAS), Math.min(y, y2 - BATAS)],
      [Math.max(x, x1 + BATAS), Math.min(y, y2 - BATAS)],
      [Math.max(x, x1 + BATAS), Math.max(y, y1 + BATAS)],
      [Math.min(x, x2 - BATAS), Math.max(y, y1 + BATAS)],
    ][drag.sudut];
    if (drag.sudut === 0) onChange([batasSudut[0], batasSudut[1], x2, y2]);
    if (drag.sudut === 1) onChange([x1, batasSudut[1], batasSudut[0], y2]);
    if (drag.sudut === 2) onChange([x1, y1, batasSudut[0], batasSudut[1]]);
    if (drag.sudut === 3) onChange([batasSudut[0], y1, x2, batasSudut[1]]);
  }

  function ubahKoordinat(index, nilai) {
    const next = [...kotak];
    const min = index < 2 ? 0 : next[index - 2] + BATAS;
    const max = index < 2 ? next[index + 2] - BATAS : 1;
    next[index] = Math.min(max, Math.max(min, Number(nilai)));
    onChange(next);
  }

  const valid = kotak && kotak[2] - kotak[0] >= BATAS && kotak[3] - kotak[1] >= BATAS;
  const sudut = kotak ? [[kotak[0], kotak[1]], [kotak[2], kotak[1]], [kotak[2], kotak[3]], [kotak[0], kotak[3]]] : [];

  return (
    <div>
      <p className="redup label-petunjuk">Tarik pada foto untuk menggambar kotak. Geser titik sudut atau ubah koordinat untuk menyesuaikannya.</p>
      <div className="label-area">
        <img src={src} alt={alt} />
        <svg
          ref={areaRef}
          viewBox="0 0 1 1"
          preserveAspectRatio="none"
          aria-label="Area anotasi foto"
          onPointerDown={mulai}
          onPointerMove={gerak}
          onPointerUp={() => setDrag(null)}
          onPointerCancel={() => setDrag(null)}
        >
          {kotak && (
            <>
              <rect
                x={kotak[0]}
                y={kotak[1]}
                width={kotak[2] - kotak[0]}
                height={kotak[3] - kotak[1]}
                className="label-kotak"
              />
              {sudut.map(([x, y], i) => (
                <circle key={i} cx={x} cy={y} r=".018" data-sudut={i} className="label-sudut" />
              ))}
            </>
          )}
        </svg>
      </div>
      {kotak && (
        <div className="label-koordinat">
          {["X kiri", "Y atas", "X kanan", "Y bawah"].map((nama, index) => (
            <label key={nama}>{nama}
              <input
                className="isian"
                type="number"
                min="0"
                max="1"
                step="0.01"
                value={kotak[index].toFixed(3)}
                onChange={(e) => ubahKoordinat(index, e.target.value)}
                aria-label={nama}
              />
            </label>
          ))}
          {!valid && <small className="negatif">Kotak harus memiliki lebar dan tinggi yang cukup.</small>}
        </div>
      )}
    </div>
  );
}
