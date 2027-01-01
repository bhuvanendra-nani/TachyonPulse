
import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 10000,
})
export const getSessionById = async (sessionId) => {
  const response = await api.get(`/sessions/${sessionId}`)
  return response.data
}

export const getSessionResults = async (sessionId) => {
  const response = await api.get(`/sessions/${sessionId}/results`)
  return response.data
}
export const getHealth = async () => {
  const response = await api.get('/health')
  return response.data
}

export const getSessions = async () => {
  const response = await api.get('/sessions')
  return response.data
}

export const createSession = async (sessionData) => {
  const response = await api.post('/sessions', sessionData)
  return response.data
}
export const startSession = async (sessionId, config = {}) => {
  const response = await api.post(`/sessions/${sessionId}/start`, {
    config
  })
  return response.data
}

export const stopSession = async (sessionId) => {
  const response = await api.post(`/sessions/${sessionId}/stop`)
  return response.data
}
export const getResults = async () => {
  const response = await api.get('/results')
  return response.data
}

export const uploadPythonScript = async (file) => {
  const formData = new FormData()
  formData.append('file', file)

  const response = await api.post('/scripts/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  })

  return response.data
}

export default api
