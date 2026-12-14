import { createContext, useCallback, useContext, useRef, useState } from "react";

const Ctx = createContext(() => {});
export const useToast = () => useContext(Ctx);

// Pemberitahuan singkat. Bila ada `aksi` (mis. Urungkan) toast bertahan lebih lama.
export function ToastProvider({ children }) {
  const [daftar, setDaftar] = useState([]);
  const no = useRef(0);
  const tutup = useCallback((id) => setDaftar((d) => d.filter((t) => t.id !== id)), []);
  const toast = useCallback((pesan, { aksi, err = false, lama } = {}) => {
    const id = ++no.current;
    setDaftar((d) => [...d.slice(-2), { id, pesan, aksi, err }]);
    setTimeout(() => tutup(id), lama ?? (aksi ? 8000 : 4000));
  }, [tutup]);
  return (
    <Ctx.Provider value={toast}>
      {children}
      <div className="toast-tumpuk" role="status" aria-live="polite">
        {daftar.map((t) => (
          <div key={t.id} className={`toast ${t.err ? "err" : ""}`}>
            <span>{t.pesan}</span>
            {t.aksi && <button onClick={() => { t.aksi.fn(); tutup(t.id); }}>{t.aksi.label}</button>}
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}
