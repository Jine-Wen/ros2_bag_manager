import { useState, useEffect, useCallback } from 'react'
import { bagApi } from '../api'

export function useBagList() {
  const [bags, setBags] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const fetchBags = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const response = await bagApi.listBags()
      setBags(response.data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchBags()
    const interval = setInterval(fetchBags, 3000)
    return () => clearInterval(interval)
  }, [fetchBags])

  return { bags, loading, error, refetch: fetchBags }
}

export function useStatus() {
  const [status, setStatus] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    const fetchStatus = async () => {
      try {
        const response = await bagApi.getStatus()
        setStatus(response.data)
      } catch (err) {
        setError(err.message)
      }
    }

    fetchStatus()
    const interval = setInterval(fetchStatus, 1000)
    return () => clearInterval(interval)
  }, [])

  return { status, error }
}
