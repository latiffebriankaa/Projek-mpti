// Klien API tipis: menyisipkan token, menerjemahkan galat FastAPI menjadi pesan yang mudah dibaca.
const KUNCI = "kv_token";

// "Ingat saya" aktif: token di localStorage (bertahan setelah peramban ditutup). Nonaktif: sessionStorage.
export const sesi = {
  ambil() {
    try { return localStorage.getItem(KUNCI) || sessionStorage.getItem(KUNCI); } catch { return null; }
  },
  simpan(t, ingat = true) {
    try {
      this.hapus();
      (ingat ? localStorage : sessionStorage).setItem(KUNCI, t);
    } catch { /* abaikan */ }
  },
  hapus() {
    try { localStorage.removeItem(KUNCI); sessionStorage.removeItem(KUNCI); } catch { /* abaikan */ }
  },
};

export class ApiError extends Error {
  constructor(status, pesan) { super(pesan); this.status = status; }
}

function pesanGalat(data, status) {
  if (data && typeof data.detail === "string") return data.detail;
  if (data && Array.isArray(data.detail) && data.detail[0]) {
    const d = data.detail[0];
    return `${(d.loc || []).slice(1).join(".") || "Isian"}: ${d.msg}`;
  }
  if (status === 413) return "Ukuran data terlalu besar";
  if (status >= 500) return "Terjadi gangguan pada server. Coba lagi sebentar lagi.";
  return "Permintaan gagal";
}

async function minta(method, url, { body, form, blob, idempotencyKey } = {}) {
  const h = {};
  const t = sesi.ambil();
  if (t) h.Authorization = `Bearer ${t}`;
  if (idempotencyKey) h["Idempotency-Key"] = idempotencyKey;
  let isi;
  if (form) isi = form;
  else if (body !== undefined) { h["Content-Type"] = "application/json"; isi = JSON.stringify(body); }
  let res;
  try {
    res = await fetch(url, { method, headers: h, body: isi });
  } catch {
    throw new ApiError(0, "Tidak dapat terhubung ke server. Periksa koneksi Anda.");
  }
  if (!res.ok) {
    let data = null;
    try { data = await res.json(); } catch { /* bukan JSON */ }
    if (res.status === 401 && t) { sesi.hapus(); window.dispatchEvent(new Event("kv-keluar")); }
    throw new ApiError(res.status, pesanGalat(data, res.status));
  }
  if (blob) return res.blob();
  return res.status === 204 ? null : res.json();
}

export const api = {
  get: (u) => minta("GET", u),
  post: (u, body, idempotencyKey) => minta("POST", u, { body, idempotencyKey }),
  patch: (u, body) => minta("PATCH", u, { body }),
  hapus: (u) => minta("DELETE", u),
  unggah: (u, form) => minta("POST", u, { form }),
  unduh: (u) => minta("GET", u, { blob: true }),
};

export const rupiah = (n) => "Rp" + Math.round(n || 0).toLocaleString("id-ID");
export const kodeTrx = (id) => "TRX-" + String(id).padStart(3, "0");
export const tgl = (iso) => {
  if (!iso) return "-";
  const d = new Date(iso);
  return d.toLocaleString("id-ID", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
};
export const isoHari = (d) => {
  const z = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`;
};
