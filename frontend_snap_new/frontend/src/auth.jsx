import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, sesi } from "./api";

const Ctx = createContext(null);
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }) {
  const [pengguna, setPengguna] = useState(null);
  const [memuat, setMemuat] = useState(!!sesi.ambil());

  useEffect(() => {
    if (!sesi.ambil()) return;
    api.get("/api/auth/saya").then(setPengguna).catch(() => sesi.hapus()).finally(() => setMemuat(false));
  }, []);

  useEffect(() => {
    const f = () => setPengguna(null);
    window.addEventListener("kv-keluar", f);
    return () => window.removeEventListener("kv-keluar", f);
  }, []);

  const masuk = useCallback(async (nama_pengguna, kata_sandi, ingat = true) => {
    const r = await api.post("/api/auth/login", { nama_pengguna, kata_sandi });
    sesi.simpan(r.token, ingat);
    setPengguna(r.pengguna);
    return r.pengguna;
  }, []);

  const keluar = useCallback(() => { sesi.hapus(); setPengguna(null); }, []);

  return <Ctx.Provider value={{ pengguna, memuat, masuk, keluar }}>{children}</Ctx.Provider>;
}
