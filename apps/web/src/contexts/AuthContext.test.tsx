import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, getToken, setToken } from '../api/client'
import { AuthProvider, useAuth } from './AuthContext'

function createWrapper(queryClient: QueryClient) {
  return function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>
        <AuthProvider>{children}</AuthProvider>
      </QueryClientProvider>
    )
  }
}

describe('AuthContext', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    localStorage.clear()
  })

  it('clears token, user, and query cache when an authenticated request returns 401', async () => {
    setToken('expired-token')
    const queryClient = new QueryClient()
    queryClient.setQueryData(['items', 1], [{ id: 1, title: 'Secret' }])

    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      if (input === '/api/auth/me') {
        return new Response(
          JSON.stringify({
            id: 1,
            email: 'user@example.com',
            username: 'user1',
            name: 'User One',
            created_at: '2026-01-01T00:00:00Z',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      return new Response(JSON.stringify({ detail: 'Unauthorized' }), {
        status: 401,
        headers: { 'Content-Type': 'application/json' },
      })
    })

    const { result } = renderHook(() => useAuth(), { wrapper: createWrapper(queryClient) })
    await waitFor(() => expect(result.current.user?.id).toBe(1))

    await act(async () => {
      await expect(api.listItems()).rejects.toThrow('Unauthorized')
    })

    expect(fetchMock).toHaveBeenCalledWith('/api/items/', expect.any(Object))
    expect(getToken()).toBeNull()
    expect(result.current.user).toBeNull()
    expect(queryClient.getQueryData(['items', 1])).toBeUndefined()
  })

  it('clears stored token if api.me fails after login returns an access token', async () => {
    const queryClient = new QueryClient()
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      if (input === '/api/auth/login') {
        return new Response(JSON.stringify({ access_token: 'fresh-token' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      return new Response(JSON.stringify({ detail: 'Profile lookup failed' }), {
        status: 500,
        headers: { 'Content-Type': 'application/json' },
      })
    })

    const { result } = renderHook(() => useAuth(), { wrapper: createWrapper(queryClient) })

    await act(async () => {
      await expect(result.current.login('user@example.com', 'password123')).rejects.toThrow(
        'Profile lookup failed',
      )
    })

    expect(getToken()).toBeNull()
    expect(result.current.user).toBeNull()
  })
})
