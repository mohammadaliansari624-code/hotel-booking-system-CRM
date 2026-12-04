import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import api from '../lib/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [hotel, setHotel] = useState(null)
  const [loading, setLoading] = useState(true)

  async function loadSession() {
    const token = localStorage.getItem('bf_access_token')
    if (!token) { setLoading(false); return }
    try {
      const [me, currentHotel] = await Promise.all([api.get('/auth/me'), api.get('/hotels/current')])
      setUser(me.data)
      setHotel(currentHotel.data)
    } catch {
      localStorage.removeItem('bf_access_token')
      setUser(null)
      setHotel(null)
    } finally { setLoading(false) }
  }

  useEffect(() => { loadSession() }, [])

  async function login(email, password) {
    const response = await api.post('/auth/login', { email, password })
    localStorage.setItem('bf_access_token', response.data.access_token)
    try {
      const [me, currentHotel] = await Promise.all([api.get('/auth/me'), api.get('/hotels/current')])
      setUser(me.data)
      setHotel(currentHotel.data)
      return [currentHotel.data]
    } catch (error) {
      localStorage.removeItem('bf_access_token')
      throw error
    }
  }

  async function register(payload) {
    const response = await api.post('/auth/register', payload)
    localStorage.setItem('bf_access_token', response.data.access_token)
    setUser(response.data.user)
    setHotel(response.data.hotel)
  }

  function logout() {
    localStorage.removeItem('bf_access_token')
    setUser(null)
    setHotel(null)
  }

  const value = useMemo(() => ({
    user, hotel, hotels: hotel ? [hotel] : [], loading, login, register, logout,
  }), [user, hotel, loading])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside AuthProvider')
  return value
}
