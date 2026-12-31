import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LogOut, Plus, Trash2 } from 'lucide-react'
import { api } from '../api/client'
import { useAuth } from '../contexts/AuthContext'

export function DashboardPage() {
  const { user, logout } = useAuth()
  const queryClient = useQueryClient()
  const [title, setTitle] = useState('')

  const itemsQueryKey = ['items', user?.id] as const

  const { data: items = [], isLoading } = useQuery({
    queryKey: itemsQueryKey,
    queryFn: api.listItems,
    enabled: Boolean(user),
  })

  const createMutation = useMutation({
    mutationFn: (newTitle: string) => api.createItem({ title: newTitle }),
    onSuccess: () => {
      setTitle('')
      void queryClient.invalidateQueries({ queryKey: itemsQueryKey })
    },
  })

  const toggleMutation = useMutation({
    mutationFn: ({ id, is_completed }: { id: number; is_completed: boolean }) =>
      api.updateItem(id, { is_completed }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: itemsQueryKey }),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.deleteItem(id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: itemsQueryKey }),
  })

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault()
    if (!title.trim()) return
    createMutation.mutate(title.trim())
  }

  return (
    <div className="mx-auto max-w-2xl px-4 py-10">
      <header className="mb-8 flex items-center justify-between border-b border-slate-800 pb-4">
        <div>
          <h1 className="text-xl font-semibold text-white">Dashboard</h1>
          <p className="text-sm text-slate-400">Signed in as {user?.email}</p>
        </div>
        <button
          type="button"
          onClick={() => void logout()}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-300 hover:bg-slate-800"
        >
          <LogOut className="h-4 w-4" />
          Sign out
        </button>
      </header>

      <form onSubmit={handleCreate} className="mb-6 flex gap-2">
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Add an item..."
          className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
        />
        <button
          type="submit"
          disabled={createMutation.isPending}
          className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
        >
          <Plus className="h-4 w-4" />
          Add
        </button>
      </form>

      {isLoading ? (
        <p className="text-sm text-slate-400">Loading items...</p>
      ) : items.length === 0 ? (
        <p className="rounded-lg border border-dashed border-slate-800 p-6 text-center text-sm text-slate-500">
          No items yet. Add one above to test the fullstack API flow.
        </p>
      ) : (
        <ul className="space-y-2">
          {items.map((item) => (
            <li
              key={item.id}
              className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-900 px-4 py-3"
            >
              <label className="flex items-center gap-3 text-sm">
                <input
                  type="checkbox"
                  checked={item.is_completed}
                  onChange={() =>
                    toggleMutation.mutate({ id: item.id, is_completed: !item.is_completed })
                  }
                />
                <span className={item.is_completed ? 'text-slate-500 line-through' : 'text-slate-100'}>
                  {item.title}
                </span>
              </label>
              <button
                type="button"
                aria-label={`Delete ${item.title}`}
                onClick={() => deleteMutation.mutate(item.id)}
                className="text-slate-500 hover:text-red-400"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
