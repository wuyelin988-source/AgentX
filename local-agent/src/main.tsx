import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import './index.css'

// Global error capture for debugging
window.addEventListener('error', (event) => {
  console.error('[GLOBAL]', event.message, event.filename, event.lineno, event.colno, event.error)
})
window.addEventListener('unhandledrejection', (event) => {
  console.error('[GLOBAL REJECTION]', event.reason)
})

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
)
