import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { api } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { PARSE_LABEL, ROLE_LABEL, STATUS_LABEL } from "@/lib/labels"

function Chart({ title, data, labels }: { title: string; data?: Record<string, number>; labels?: Record<string, string> }) {
  const rows = Object.entries(data ?? {}).map(([k, v]) => ({ name: labels?.[k] ?? k, value: v }))
  return (
    <Card>
      <CardHeader><CardTitle className="text-base">{title}</CardTitle></CardHeader>
      <CardContent className="h-56">
        {rows.length === 0 ? <p className="text-sm text-muted-foreground">Chưa có dữ liệu</p> : (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={rows}>
              <CartesianGrid vertical={false} strokeOpacity={0.3} />
              <XAxis dataKey="name" fontSize={12} />
              <YAxis allowDecimals={false} fontSize={12} />
              <Tooltip />
              <Bar dataKey="value" name="Số lượng" fill="var(--color-primary)" radius={4} />
            </BarChart>
          </ResponsiveContainer>
        )}
      </CardContent>
    </Card>
  )
}

export function AdminDashboard() {
  const s = useQuery({ queryKey: ["stats"], queryFn: api.stats })
  const d = s.data as Record<string, Record<string, number>> | undefined
  return (
    <div className="grid gap-4">
      <div className="flex items-baseline gap-3">
        <h1 className="text-xl font-semibold">Thống kê hệ thống</h1>
        <span className="text-sm text-muted-foreground">Tin đang mở: {String(s.data?.jobs_open ?? 0)}</span>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <Chart title="Người dùng theo vai trò" data={d?.users_by_role} labels={ROLE_LABEL} />
        <Chart title="Hồ sơ ứng tuyển theo trạng thái" data={d?.applications_by_status} labels={STATUS_LABEL} />
        <Chart title="CV theo trạng thái phân tích" data={d?.cvs_by_status} labels={PARSE_LABEL} />
      </div>
    </div>
  )
}

export function AdminUsers() {
  const qc = useQueryClient()
  const { user: me } = useAuth()
  const users = useQuery({ queryKey: ["users"], queryFn: api.users })
  const toggle = useMutation({
    mutationFn: ({ id, active }: { id: number; active: boolean }) => api.setUserActive(id, active),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["users"] }),
  })
  return (
    <Card>
      <CardHeader><CardTitle>Người dùng</CardTitle></CardHeader>
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow><TableHead>Họ tên</TableHead><TableHead>Email</TableHead><TableHead>Vai trò</TableHead><TableHead>Trạng thái</TableHead><TableHead /></TableRow>
          </TableHeader>
          <TableBody>
            {users.data?.map((u) => (
              <TableRow key={u.id}>
                <TableCell>{u.full_name}</TableCell>
                <TableCell>{u.email}</TableCell>
                <TableCell>{ROLE_LABEL[u.role]}</TableCell>
                <TableCell><Badge variant={u.is_active ? "default" : "destructive"}>{u.is_active ? "Hoạt động" : "Đã khóa"}</Badge></TableCell>
                <TableCell className="text-right">
                  {u.id !== me?.id && (
                    <Button size="sm" variant="outline" onClick={() => toggle.mutate({ id: u.id, active: !u.is_active })}>
                      {u.is_active ? "Khóa" : "Mở khóa"}
                    </Button>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}
