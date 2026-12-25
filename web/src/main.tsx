import '@fontsource-variable/figtree'
import { Component, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App'
import './styles.css'

/** One broken part must not leave an empty window. */
class Safe extends Component<{ children: ReactNode }, { why: string }> {
  state = { why: '' }
  static getDerivedStateFromError = (e: Error) => ({ why: e?.message || 'unknown' })
  render = () => (this.state.why ? <div className="splash" role="alert"><img src="/favicon.svg" alt="" /><h1>This screen stopped working</h1><p>Your chats are safe. Load the page again to go on.</p>
    <button className="btn main" onClick={() => { sessionStorage.removeItem('chat'); location.replace('/') }}>Load again</button><small>Details: {this.state.why}</small></div> : this.props.children)
}

createRoot(document.getElementById('root')!).render(<Safe><App /></Safe>)
