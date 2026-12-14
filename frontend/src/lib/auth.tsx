import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react"
import { io, type Socket } from "socket.io-client"
import { toast } from "sonner"

import { api, getToken, setToken, type User } from "./api"

interface AuthCtx {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<User>
  logout: () => void
  socket: Socket | null
}

const Ctx = createContext<AuthCtx | null>(null)

const EVENT_TEXT: Record<string, (d: Record<string, unknown>) => string> = {
  cv_parsed: (d) => (d.status === "done" ? "CV đã phân tích xong" : `Phân tích CV lỗi: ${d.error ?? ""}`),
  new_application: () => "Có ứng viên mới ứng tuyển",
  application_status: (d) => `Hồ sơ ứng tuyển chuyển sang: ${d.status}`,
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(!!getToken())
  const [socket, setSocket] = useState<Socket | null>(null)

  useEffect(() => {
    if (!getToken()) return
    api.me().then(setUser).catch(() => setToken(null)).finally(() => setLoading(false))
  }, [])

  // Socket.IO: chỉ kết nối khi đã đăng nhập; backend đưa vào phòng "user:<id>"
  useEffect(() => {
    if (!user) return
    const s = io({ auth: { token: getToken() } })
    for (const [ev, text] of Object.entries(EVENT_TEXT)) s.on(ev, (d) => toast(text(d)))
    setSocket(s)
    return () => {
      s.disconnect()
      setSocket(null)
    }
  }, [user])

  const login = useCallback(async (email: string, password: string) => {
    const { access_token } = await api.login(email, password)
    setToken(access_token)
    const me = await api.me()
    setUser(me)
    return me
  }, [])

  const logout = useCallback(() => {
    setToken(null)
    setUser(null)
  }, [])

  return <Ctx.Provider value={{ user, loading, login, logout, socket }}>{children}</Ctx.Provider>
}

export function useAuth() {
  const c = useContext(Ctx)
  if (!c) throw new Error("useAuth phải nằm trong AuthProvider")
  return c
}
