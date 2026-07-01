import { useEffect, useMemo, useRef, useState } from 'react'
import './App.css'

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ??
  import.meta.env.VITE_API_URL ??
  '/api'

const starterQuestions = [
  'Show me a revenue summary',
  'Compare revenue by quarter',
  'Who are the top customers?',
]

const INTERNAL_ROW_KEYS = new Set(['view', 'metric', 'section'])

const RESULT_GROUP_LABELS = {
  revenue_summary: 'Revenue Summary',
  revenue_by_quarter: 'Revenue by Quarter',
  revenue_by_month: 'Revenue by Month',
  growth_summary: 'Quarter over Quarter Growth',
  product_growth: 'Product Growth',
  customer_growth: 'Customer Growth',
  region_growth: 'Region Growth',
  customer_trend_by_quarter: 'Customer Trend by Quarter',
  customers_for_fastest_growing_products: 'Customers Behind Fastest-Growing Products',
  contribution_by_customer: 'Customer Contribution',
  contribution_by_product: 'Product Contribution',
  contribution_by_region: 'Region Contribution',
  revenue_concentration: 'Revenue Concentration',
  pricing_summary: 'Pricing Summary',
  customer_discount_profile: 'Customer Discount Profile',
  revenue_by_region: 'Revenue by Region',
  revenue_by_state: 'Revenue by State',
  revenue_by_city: 'Revenue by City',
  invoice_summary: 'Invoice Summary',
  largest_invoice: 'Largest Invoices',
  delivery_summary: 'Delivery Summary',
  slowest_delivery: 'Slowest Deliveries',
  fastest_delivery: 'Fastest Deliveries',
  revenue_by_product: 'Revenue by Product',
  units_by_product: 'Units by Product',
  revenue_by_product_category: 'Revenue by Product Category',
  revenue_by_sales_rep: 'Revenue by Sales Rep',
  revenue_by_sales_manager: 'Revenue by Sales Manager',
  sales_manager_by_region: 'Managers by Region',
  sales_rep_by_region: 'Reps by Region',
  manager_org_summary: 'Managers in Scope',
  rep_org_detail: 'Reps by Manager',
  revenue: 'Revenue Highlights',
  trend: 'Trend Highlights',
  customer: 'Customer Highlights',
  team: 'Team Highlights',
  region: 'Regional Highlights',
  invoice: 'Invoice Highlights',
  delivery: 'Delivery Highlights',
}

function App() {
  const [users, setUsers] = useState([])
  const [selectedEmail, setSelectedEmail] = useState('')
  const [message, setMessage] = useState('')
  const [history, setHistory] = useState([])
  const [isLoadingUsers, setIsLoadingUsers] = useState(true)
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState('')
  const chatMessagesRef = useRef(null)

  useEffect(() => {
    let isActive = true
    loadUsers(isActive)

    return () => {
      isActive = false
    }
  }, [])

  useEffect(() => {
    const node = chatMessagesRef.current
    if (!node) {
      return
    }

    node.scrollTo({
      top: node.scrollHeight,
      behavior: history.length > 1 ? 'smooth' : 'auto',
    })
  }, [history, isSending])

  const selectedUser = useMemo(
    () => users.find((user) => user.email === selectedEmail) ?? null,
    [selectedEmail, users],
  )

  async function loadUsers(isActive = true) {
    setIsLoadingUsers(true)
    setError('')

    try {
      const response = await fetch(`${API_BASE_URL}/users`)
      if (!response.ok) {
        throw new Error(`Unable to load users (${response.status})`)
      }

      const payload = await response.json()
      if (!isActive) {
        return
      }

      setUsers(payload)
      if (payload.length > 0) {
        setSelectedEmail((current) => current || payload[0].email)
      } else {
        setSelectedEmail('')
        setError('No employees were returned by the backend. Run the Excel loader and restart the API.')
      }
    } catch (loadError) {
      if (!isActive) {
        return
      }
      setUsers([])
      setSelectedEmail('')
      setError(loadError instanceof Error ? loadError.message : 'Unable to load users')
    } finally {
      if (isActive) {
        setIsLoadingUsers(false)
      }
    }
  }

  async function sendMessage(nextMessage) {
    const trimmedMessage = nextMessage.trim()
    if (!trimmedMessage || !selectedUser || isSending) {
      return
    }

    const userEntry = {
      id: crypto.randomUUID(),
      role: 'user',
      text: trimmedMessage,
    }

    setHistory((current) => [...current, userEntry])
    setMessage('')
    setError('')
    setIsSending(true)

    try {
      const response = await fetch(`${API_BASE_URL}/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          user_email: selectedUser.email,
          message: trimmedMessage,
        }),
      })

      const payload = await response.json()
      if (!response.ok) {
        throw new Error(extractErrorMessage(payload))
      }

      const assistantEntry = {
        id: crypto.randomUUID(),
        role: 'assistant',
        text: payload.answer,
        rows: payload.rows ?? [],
        suggestedQuestions: payload.suggested_questions ?? [],
      }

      setHistory((current) => [...current, assistantEntry])
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to send message')
    } finally {
      setIsSending(false)
    }
  }

  function handleSubmit(event) {
    event.preventDefault()
    sendMessage(message)
  }

  return (
    <main className="chatbot-shell">
      <aside className="chatbot-sidebar">
        <section className="sidebar-card">
          <div className="sidebar-product">
            <p className="sidebar-eyebrow">Apex Dynamics</p>
            <h1>Sales Copilot</h1>
            <p className="sidebar-caption">Ask scoped questions about revenue, customers, products, invoices, teams, and delivery.</p>
          </div>

          <div className="sidebar-card-header">
            <label className="field-label" htmlFor="user-selector">
              Acting as
            </label>
            <button type="button" className="refresh-button" onClick={() => loadUsers()} disabled={isLoadingUsers}>
              {isLoadingUsers ? 'Loading...' : 'Reload'}
            </button>
          </div>

          <select
            id="user-selector"
            className="user-select"
            value={selectedEmail}
            onChange={(event) => setSelectedEmail(event.target.value)}
            disabled={isLoadingUsers || users.length === 0}
          >
            {users.map((user) => (
              <option key={user.email} value={user.email}>
                {user.name}
              </option>
            ))}
          </select>

          {error && users.length === 0 ? <div className="inline-error">{error}</div> : null}

          {selectedUser ? (
            <div className="profile-stack">
              <div className="profile-pill profile-pill--name">
                <span className="meta-label">Name</span>
                <strong>{selectedUser.name}</strong>
              </div>
              <div className="profile-pill">
                <span className="meta-label">Role</span>
                <strong>{selectedUser.role}</strong>
              </div>
              <div className="profile-pill">
                <span className="meta-label">Region</span>
                <strong>{selectedUser.region || 'Unassigned'}</strong>
              </div>
            </div>
          ) : (
            <p className="status-copy">{isLoadingUsers ? 'Loading employees...' : 'No employees available yet.'}</p>
          )}
        </section>
      </aside>

      <section className="chatbot-main">
        <div className="chat-thread">
          <div ref={chatMessagesRef} className="chat-messages">
            {history.length === 0 ? (
              <section className="welcome-card">
                <div className="assistant-avatar">SC</div>
                <div className="welcome-copy">
                  <h3>Start the conversation</h3>
                  <p className="welcome-text">
                    Ask for a summary, trend, customer breakdown, product view, invoice detail, or team performance.
                  </p>
                  <div className="chip-row">
                    {starterQuestions.map((question) => (
                      <button
                        key={question}
                        type="button"
                        className="chip"
                        onClick={() => sendMessage(question)}
                        disabled={!selectedUser || isSending}
                      >
                        {question}
                      </button>
                    ))}
                  </div>
                </div>
              </section>
            ) : (
              history.map((entry) => (
                <article key={entry.id} className={`chat-message chat-message--${entry.role}`}>
                  <div className="message-avatar">{entry.role === 'assistant' ? 'SC' : getInitials(selectedUser?.name || 'User')}</div>
                  <div className="message-body">
                    <div className="message-meta">
                      <span>{entry.role === 'assistant' ? 'Sales Copilot' : selectedUser?.name || 'User'}</span>
                    </div>
                    <div className={`message-bubble message-bubble--${entry.role}`}>
                      <p className="message-text">{entry.text}</p>
                      {entry.rows?.length ? <ResultsTable rows={entry.rows} /> : null}
                      {entry.role === 'assistant' && entry.suggestedQuestions?.length ? (
                        <div className="message-suggestions">
                          <p className="message-suggestions-label">Suggested follow-ups</p>
                          <div className="chip-row">
                            {entry.suggestedQuestions.map((question) => (
                              <button
                                key={`${entry.id}-${question}`}
                                type="button"
                                className="chip chip--message"
                                onClick={() => sendMessage(question)}
                                disabled={!selectedUser || isSending}
                              >
                                {question}
                              </button>
                            ))}
                          </div>
                        </div>
                      ) : null}
                    </div>
                  </div>
                </article>
              ))
            )}
          </div>

          <div className="chat-composer-shell">
            {error && users.length > 0 ? <div className="error-banner">{error}</div> : null}

            <form className="composer composer--inline" onSubmit={handleSubmit}>
              <label className="sr-only" htmlFor="chat-message">
                Ask Sales Copilot a question
              </label>
              <textarea
                id="chat-message"
                className="composer-input"
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                placeholder="Ask about revenue, customers, products, invoices, regions, or delivery..."
                rows={1}
                disabled={!selectedUser || isSending}
              />
              <button className="send-button" type="submit" disabled={!selectedUser || !message.trim() || isSending}>
                {isSending ? 'Sending...' : 'Send'}
              </button>
            </form>
          </div>
        </div>
      </section>
    </main>
  )
}

function ResultsTable({ rows }) {
  const groups = useMemo(() => {
    const grouped = new Map()

    rows.forEach((row) => {
      const groupKey = row.view || row.metric || row.section || 'results'
      const cleanRow = Object.fromEntries(
        Object.entries(row).filter(([key]) => !INTERNAL_ROW_KEYS.has(key)),
      )

      if (!grouped.has(groupKey)) {
        grouped.set(groupKey, [])
      }

      grouped.get(groupKey).push(cleanRow)
    })

    const rawGroups = Array.from(grouped.entries()).map(([key, groupRows]) => ({
      key,
      title: getGroupLabel(key),
      rows: groupRows,
      columns: getColumns(groupRows),
      useSummaryCards: shouldUseSummaryCards(groupRows),
    }))

    return [...rawGroups].sort((left, right) => Number(right.useSummaryCards) - Number(left.useSummaryCards))
  }, [rows])

  return (
    <div className="results-stack">
      {groups.map((group) => (
        <section key={group.key} className="result-group">
          {group.useSummaryCards ? (
            <div className="result-inline-summary">
              <p className="result-group-title">{group.title}</p>
              <div className="result-summary-grid">
                {group.columns.map((column) => (
                  <div key={column} className="result-summary-card">
                    <span className="result-summary-label">{formatColumnLabel(column)}</span>
                    <strong className="result-summary-value">
                      {formatCellValue(group.rows[0][column], column, group.rows[0])}
                    </strong>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="result-table-block">
              <div className="result-table-header">
                <p className="result-group-title">{group.title}</p>
                <span className="result-table-meta">{group.rows.length} rows</span>
              </div>
              <div className="table-shell">
                <table className="results-table">
                  <thead>
                    <tr>
                      {group.columns.map((column) => (
                        <th
                          key={column}
                          className={isNumericColumn(column) ? 'results-table__numeric' : undefined}
                        >
                          {formatColumnLabel(column)}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {group.rows.map((row, index) => (
                      <tr key={`${group.key}-${index}-${Object.values(row).join('-')}`}>
                        {group.columns.map((column) => (
                          <td
                            key={column}
                            className={isNumericColumn(column) ? 'results-table__numeric' : undefined}
                          >
                            <ResultCell value={row[column]} column={column} row={row} />
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </section>
      ))}
    </div>
  )
}

function ResultCell({ value, column, row }) {
  const displayValue = formatCellValue(value, column, row)

  if (value === null || value === undefined || value === '') {
    return <span className="cell-value cell-value--empty">{displayValue}</span>
  }

  if (isTrendColumn(column)) {
    return <span className={getTrendClassName(value)}>{displayValue}</span>
  }

  return <span className="cell-value">{displayValue}</span>
}

function extractErrorMessage(payload) {
  if (typeof payload?.detail === 'string') {
    return payload.detail
  }
  if (payload?.detail?.error) {
    return payload.detail.error
  }
  return 'Unable to send message'
}

function formatColumnLabel(value) {
  const replacements = {
    invoice_number: 'Invoice #',
    sales_rep: 'Sales Rep',
    sales_manager: 'Sales Manager',
    regional_director: 'Regional Director',
    total_revenue: 'Revenue',
    gross_revenue: 'Gross Revenue',
    total_units: 'Units',
    average_invoice_value: 'Average Invoice Value',
    invoice_count: 'Invoices',
    average_delivery_days: 'Average Delivery Time',
    delivery_days: 'Delivery Time',
    product_category: 'Category',
    rep_count: 'Reps',
    current_quarter: 'Current Quarter',
    previous_quarter: 'Previous Quarter',
    current_revenue: 'Current Revenue',
    previous_revenue: 'Previous Revenue',
    revenue_delta: 'Revenue Delta',
    revenue_growth_percent: 'Revenue Growth',
    invoice_growth_percent: 'Invoice Growth',
    units_growth_percent: 'Units Growth',
    average_invoice_value_growth_percent: 'Average Invoice Value Growth',
    current_invoice_count: 'Current Invoices',
    previous_invoice_count: 'Previous Invoices',
    contribution_percent: 'Contribution',
    top_5_customer_share_percent: 'Top 5 Customer Share',
    average_discount_percent: 'Average Discount',
    total_discount_amount: 'Total Discount Amount',
    average_rebate_percent: 'Average Rebate',
    total_rebate_amount: 'Total Rebate Amount',
    net_realization_percent: 'Net Realization',
  }

  if (replacements[value]) {
    return replacements[value]
  }

  return value
    .split('_')
    .map((segment) => segment.charAt(0).toUpperCase() + segment.slice(1))
    .join(' ')
}

function formatCellValue(value, column = '', row = {}) {
  if (value === null || value === undefined || value === '') {
    return '-'
  }

  if (typeof value === 'string') {
    if (/^\d{4}-\d{2}$/.test(value)) {
      const [year, month] = value.split('-').map(Number)
      return new Date(year, month - 1, 1).toLocaleDateString(undefined, {
        month: 'short',
        year: 'numeric',
      })
    }

    if (/^\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}:\d{2})?$/.test(value)) {
      const parsed = new Date(value.replace(' ', 'T'))
      if (!Number.isNaN(parsed.getTime())) {
        return parsed.toLocaleDateString(undefined, {
          month: 'short',
          day: 'numeric',
          year: 'numeric',
        })
      }
    }
  }

  if (typeof value === 'number') {
    if (isDurationColumn(column, row)) {
      return `${value.toLocaleString(undefined, { maximumFractionDigits: 2 })} days`
    }

    if (isCurrencyColumn(column)) {
      return value.toLocaleString(undefined, {
        style: 'currency',
        currency: 'USD',
        maximumFractionDigits: 2,
      })
    }

    if (column.includes('percent')) {
      return `${value.toLocaleString(undefined, { maximumFractionDigits: 2 })}%`
    }

    return Number.isInteger(value)
      ? value.toLocaleString()
      : value.toLocaleString(undefined, { maximumFractionDigits: 2 })
  }
  return String(value)
}

function getColumns(rows) {
  const keys = new Set()
  rows.forEach((row) => {
    Object.keys(row).forEach((key) => keys.add(key))
  })
  return Array.from(keys)
}

function getGroupLabel(groupKey) {
  return RESULT_GROUP_LABELS[groupKey] ?? formatColumnLabel(groupKey)
}

function shouldUseSummaryCards(rows) {
  if (rows.length !== 1) {
    return false
  }

  const columns = getColumns(rows)
  return columns.length > 0 && columns.length <= 6
}

function isCurrencyColumn(column) {
  return (
    column !== 'value' &&
    (
      column.includes('revenue') ||
      column.includes('value') ||
      column.includes('amount')
    )
  )
}

function isDurationColumn(column, row = {}) {
  const metric = String(row.metric ?? '').toLowerCase()
  return column.includes('days') || metric.includes('delivery_days')
}

function isNumericColumn(column) {
  return (
    isCurrencyColumn(column) ||
    column.includes('percent') ||
    column.includes('count') ||
    column.includes('units') ||
    column.includes('days')
  )
}

function isTrendColumn(column) {
  return column.includes('growth_percent') || column === 'revenue_delta' || column === 'net_realization_percent'
}

function getTrendClassName(value) {
  const numericValue = Number(value) || 0
  if (numericValue > 0) {
    return 'trend-badge trend-badge--positive'
  }
  if (numericValue < 0) {
    return 'trend-badge trend-badge--negative'
  }
  return 'trend-badge trend-badge--neutral'
}

function getInitials(name) {
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('')
}

export default App
