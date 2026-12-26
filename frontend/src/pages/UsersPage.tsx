import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { request } from "../api/client";
import type { Page, Role, User } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { ErrorNote, Loading } from "../components/Feedback";
import { formatMoment } from "../lib/format";

const PAGE_SIZE = 50;

export function UsersPage() {
  const { user: me } = useAuth();
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const { data, error, refetch } = useQuery({
    queryKey: ["private", "users", page],
    queryFn: ({ signal }) =>
      request<Page<User>>(`/admin/users?page=${page}&page_size=${PAGE_SIZE}`, { signal }),
  });
  const update = useMutation({
    mutationFn: ({ id, ...change }: { id: string; role?: Role; is_active?: boolean }) =>
      request(`/admin/users/${id}`, { method: "PATCH", body: change }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["private", "users"] }),
  });

  if (error) return <ErrorNote error={error} retry={() => void refetch()} />;
  if (!data) return <Loading what="users" />;
  return (
    <>
      <title>Users | ClinicalTrials Intelligence</title>
      <div className="page-head">
        <h1>Users</h1>
        <p>Viewers search and save trials. Researchers can also import. Admins can also manage users.</p>
        {update.error && <p className="form-error" role="alert">{update.error.message}</p>}
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Email</th>
              <th>Joined</th>
              <th>Role</th>
              <th>Active</th>
            </tr>
          </thead>
          <tbody>
            {data.items.map((u) => (
              <tr key={u.id}>
                <td>{u.full_name}</td>
                <td>{u.email}</td>
                <td>{formatMoment(u.created_at)}</td>
                <td>
                  <select
                    aria-label={`Role of ${u.email}`}
                    value={u.role}
                    disabled={u.id === me?.id || update.isPending}
                    onChange={(e) => update.mutate({ id: u.id, role: e.target.value as Role })}
                  >
                    <option value="viewer">Viewer</option>
                    <option value="researcher">Researcher</option>
                    <option value="admin">Admin</option>
                  </select>
                </td>
                <td>
                  <input
                    type="checkbox"
                    aria-label={`${u.email} is active`}
                    checked={u.is_active}
                    disabled={u.id === me?.id || update.isPending}
                    onChange={(e) => update.mutate({ id: u.id, is_active: e.target.checked })}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {data.total > PAGE_SIZE && (
        <nav className="pager" aria-label="User pages">
          <button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </button>
          <span>Page {page}</span>
          <button type="button" disabled={page * PAGE_SIZE >= data.total} onClick={() => setPage(page + 1)}>
            Next
          </button>
        </nav>
      )}
    </>
  );
}
