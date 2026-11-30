import { useState, type FormEvent } from 'react'
import './App.css'

interface SearchResult {
  content: string
  page: number | null
  source: string | null
  distance: number
}

interface SearchResponse {
  query: string
  results: SearchResult[]
}

const API_URL = 'http://localhost:8000'

function App() {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<SearchResult[]>([])
  const [searchedQuery, setSearchedQuery] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const trimmed = query.trim()
    if (!trimmed) {
      setError('Please enter a question to search the PDF.')
      return
    }

    setLoading(true)
    setError(null)

    try {
      const response = await fetch(`${API_URL}/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: trimmed }),
      })

      if (!response.ok) {
        const body = await response.json().catch(() => null)
        throw new Error(body?.detail || `Request failed with status ${response.status}`)
      }

      const data: SearchResponse = await response.json()
      setResults(data.results)
      setSearchedQuery(data.query)
    } catch (err) {
      setResults([])
      setError(
        err instanceof Error
          ? `${err.message}. Make sure the FastAPI backend is running on ${API_URL}.`
          : 'Failed to search the PDF.'
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="app">
      <header className="header">
        <h1>PDF Semantic Search</h1>
        <p className="subtitle">
          Ask natural-language questions against your indexed PDF passages.
        </p>
      </header>

      <form className="search-form" onSubmit={handleSearch}>
        <input
          type="text"
          className="search-input"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g. What is KNN?"
          aria-label="Search query"
        />
        <button type="submit" className="search-button" disabled={loading}>
          {loading ? 'Searching...' : 'Search'}
        </button>
      </form>

      {error && (
        <div className="status error" role="alert">
          {error}
        </div>
      )}

      {searchedQuery && !loading && !error && results.length === 0 && (
        <div className="status">No matching passages found for "{searchedQuery}".</div>
      )}

      {results.length > 0 && (
        <section className="results" aria-label="Search results">
          {results.map((item, index) => (
            <article key={`${item.page ?? 'na'}-${index}`} className="result-card">
              <div className="result-meta">
                <span className="badge">Result {index + 1}</span>
                {item.page !== null && <span className="badge">Page {item.page}</span>}
                <span className="distance">Distance: {item.distance.toFixed(4)}</span>
              </div>
              <pre className="result-content">{item.content}</pre>
            </article>
          ))}
        </section>
      )}
    </main>
  )
}

export default App
