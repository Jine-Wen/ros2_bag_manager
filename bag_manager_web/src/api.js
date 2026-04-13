import axios from 'axios'

const API_BASE_URL = '/api'

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
})

export const bagApi = {
  // List all bags
  listBags: () => api.get('/bags'),

  // Get current status
  getStatus: () => api.get('/status'),

  // Recording
  startRecording: (bagName = null, topics = null) =>
    api.post('/record/start', { bag_name: bagName, topics }),

  stopRecording: () => api.post('/record/stop'),

  // Playback
  startPlayback: (bagName) => api.post('/playback/start', { bag_name: bagName }),

  stopPlayback: () => api.post('/playback/stop'),

  // Trim
  trimBag: (bagName, startTime, endTime, outputName = null) =>
    api.post('/trim', {
      bag_name: bagName,
      start_time: startTime,
      end_time: endTime,
      output_name: outputName,
    }),

  // Delete
  deleteBag: (bagName) => api.delete(`/bags/${bagName}`),

  // Health check
  healthCheck: () => api.get('/health'),

  // List available ROS2 topics
  listTopics: () => api.get('/topics'),
}

export default api
