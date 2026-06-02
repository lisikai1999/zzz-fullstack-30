import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

export default {
  // Entities
  getEntities(params = {}) {
    return api.get('/entities', { params })
  },
  getEntity(id) {
    return api.get(`/entities/${id}`)
  },
  createEntity(data) {
    return api.post('/entities', data)
  },
  deleteEntity(id) {
    return api.delete(`/entities/${id}`)
  },
  getNeighbors(id, depth = 1) {
    return api.get(`/entities/${id}/neighbors`, { params: { depth } })
  },

  // Relations
  getRelations(params = {}) {
    return api.get('/relations', { params })
  },
  createRelation(data) {
    return api.post('/relations', data)
  },
  deleteRelation(id) {
    return api.delete(`/relations/${id}`)
  },

  // Ingestion
  ingestText(text) {
    return api.post('/ingest/text', { text })
  },
  ingestTriples(triples) {
    return api.post('/ingest/triples', { triples })
  },

  // Query
  askQuestion(question) {
    return api.post('/query', { question })
  },
  getQueryHistory(limit = 20) {
    return api.get('/query/history', { params: { limit } })
  },

  // Analysis
  getShortestPath(fromId, toId, weighted = false) {
    return api.get('/analysis/shortest-path', { params: { from: fromId, to: toId, weighted } })
  },
  getCentrality(metric = 'degree') {
    return api.get('/analysis/centrality', { params: { metric } })
  },
  getCommunities() {
    return api.get('/analysis/communities')
  },
  getCycles() {
    return api.get('/analysis/cycles')
  },
  getStats() {
    return api.get('/analysis/stats')
  },

  // Graph
  getSubgraph(center, depth = 2) {
    return api.get('/graph/subgraph', { params: { center, depth } })
  },
  getFullGraph(limit = 200) {
    return api.get('/graph/full', { params: { limit } })
  },
}
