import { Component } from "react";

/** Keeps one broken page from blanking the whole app. */
export default class ErrorBoundary extends Component {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(error) { console.error(error); }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="card empty" role="alert">
        <h2>That page hit a snag</h2>
        <p className="muted">Reloading usually fixes it.</p>
        <button className="btn" onClick={() => window.location.reload()}>Reload</button>
      </div>
    );
  }
}
