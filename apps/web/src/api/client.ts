const TOKEN_KEY = 'auth_token'

let unauthorizedHandler: (() => void) | null = null

export interface User {
  id: number
  email: string
  username: string
  name: string
  created_at: string
}

export interface Item {
  id: number
  owner_id: number
  title: string
  description: string | null
  is_completed: boolean
  created_at: string
  updated_at: string
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken()
  const headers = new Headers(options.headers)
  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json')
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const res = await fetch(path, { ...options, headers })
  if (res.status === 401 && token) {
    setToken(null)
    unauthorizedHandler?.()
  }
  if (res.status === 204) {
    return undefined as T
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(typeof body.detail === 'string' ? body.detail : 'Request failed')
  }
  return res.json() as Promise<T>
}

export const api = {
  register: (data: { email: string; username: string; name: string; password: string }) =>
    request<{ access_token: string }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  login: (data: { email: string; password: string }) =>
    request<{ access_token: string }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  me: () => request<User>('/api/auth/me'),
  logout: () => request<void>('/api/auth/logout', { method: 'POST' }),
  listItems: () => request<Item[]>('/api/items/'),
  createItem: (data: { title: string; description?: string }) =>
    request<Item>('/api/items/', { method: 'POST', body: JSON.stringify(data) }),
  updateItem: (id: number, data: Partial<Pick<Item, 'title' | 'description' | 'is_completed'>>) =>
    request<Item>(`/api/items/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  deleteItem: (id: number) => request<void>(`/api/items/${id}`, { method: 'DELETE' }),
}
