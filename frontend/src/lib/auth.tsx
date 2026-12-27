import { useQueryClient } from "@tanstack/react-query"
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react"
import { io, type Socket } from "socket.io-client"
import { toast } from "sonner"

import { api, getToken, setToken, type User } from "./api"
import { notificationText } from "./labels"

interface AuthCtx {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<User>
  logout: () => void
  refresh: () => Promise<void>
  socket: Socket | null
}

const Ctx = createContext<AuthCtx | null>(null)

const EVENTS = ["cv_parsed", "new_application", "application_status", "application_withdrawn",
  "interview_scheduled", "interview_cancelled", "job_match", "offer_response", "interview_reminder", "job_closed",
  "interview_response", "offer_sent", "offer_expired", "interview_no_show", "job_invite"]

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(!!getToken())
  const [socket, setSocket] = useState<Socket | null>(null)
  const qc = useQueryClient()

  useEffect(() => {
    if (!getToken()) return
    api.me().then(setUser).catch(() => setToken(null)).finally(() => setLoading(false))
  }, [])

  // Socket.IO: chỉ kết nối khi đã đăng nhập; backend đưa vào phòng "user:<id>"
  useEffect(() => {
    if (!user) return
    // chỉ dùng WebSocket: long-polling giữ chỗ 1 kết nối HTTP mỗi tab (trình duyệt giới hạn ~6/trang) làm API phải xếp hàng
    const s = io({ auth: (cb) => cb({ token: getToken() }), transports: ["websocket"] })  // lấy token mới nhất mỗi lần (kết nối lại sau đổi mật khẩu)
    // mỗi sự kiện: hiện toast + làm mới chuông thông báo (thông báo đã được backend lưu lại)
    for (const ev of EVENTS) s.on(ev, (d) => {
      toast(notificationText({ type: ev, data: d }))
      qc.invalidateQueries({ queryKey: ["notifications"] })
      if (ev.startsWith("interview") || ev.startsWith("offer") || ev === "application_status") qc.invalidateQueries({ queryKey: ["applications"] })
      if (ev === "offer_response" || ev === "new_application" || ev === "interview_response" || ev === "offer_expired") {
        qc.invalidateQueries({ queryKey: ["applicants"] }); qc.invalidateQueries({ queryKey: ["applicant"] })
        qc.invalidateQueries({ queryKey: ["recruiter-summary"] }); qc.invalidateQueries({ queryKey: ["calendar"] })
      }
      qc.invalidateQueries({ queryKey: ["timeline"] })
      if (ev === "job_closed") qc.invalidateQueries({ queryKey: ["my-jobs"] })
      if (ev === "job_invite") qc.invalidateQueries({ queryKey: ["invitations"] })
      if (ev === "new_application") qc.invalidateQueries({ queryKey: ["talent"] })
    })
    setSocket(s)
    return () => {
      s.disconnect()
      setSocket(null)
    }
  }, [user, qc])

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
    qc.clear()  // không giữ dữ liệu của tài khoản trước khi đổi người dùng
  }, [qc])

  const refresh = useCallback(async () => setUser(await api.me()), [])

  return <Ctx.Provider value={{ user, loading, login, logout, refresh, socket }}>{children}</Ctx.Provider>
}

export function useAuth() {
  const c = useContext(Ctx)
  if (!c) throw new Error("useAuth phải nằm trong AuthProvider")
  return c
}
