import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, getToken, setToken, setUnauthorizedHandler } from './api.js'

const Ctx = createContext(null)
export const useAuth = () => useContext(Ctx)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(false)

  const refresh = useCallback(async () => {
    if (!getToken()) { setUser(null); setReady(true); return null }
    try { const u = await api('/auth/me'); setUser(u); setReady(true); return u }
    catch { setToken(null); setUser(null); setReady(true); return null }
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(() => { setToken(null); setUser(null) })
    refresh()
  }, [refresh])

  const signIn = (token, u) => { setToken(token); setUser(u) }
  const signOut = async () => {
    try { await api('/auth/logout', { method: 'POST' }) } catch {}
    setToken(null); setUser(null)
  }
  return <Ctx.Provider value={{ user, ready, signIn, signOut, refresh }}>{children}</Ctx.Provider>
}
