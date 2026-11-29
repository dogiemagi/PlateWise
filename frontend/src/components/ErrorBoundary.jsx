import React from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { reportError } from "../api.js";

// Last line of defence: a rendering bug shows a friendly screen (and is reported) instead of a blank page.
export default class ErrorBoundary extends React.Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error, info) {
    reportError(error?.message || "render error", (error?.stack || "") + "\n" + (info?.componentStack || ""));
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="empty" role="alert" style={{ marginTop: "15vh" }}>
        <AlertTriangle size={40} color="var(--warn)" aria-hidden="true" />
        <h2 style={{ marginTop: 12 }}>Something went wrong</h2>
        <p>We've been notified. Your data is safe. Reloading usually fixes it.</p>
        <button className="btn pri" onClick={() => location.reload()}><RefreshCw size={15} aria-hidden="true" /> Reload</button>
      </div>
    );
  }
}
