import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
}

/** Last-resort boundary so a broken screen offers a clean reload or reset. */
export default class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false };

  static getDerivedStateFromError(): State {
    return { hasError: true };
  }

  componentDidCatch(_error: Error, _info: ErrorInfo) {
    // Keep rendering the recovery screen without leaking stack details.
  }

  render() {
    if (!this.state.hasError) return this.props.children;
    return (
      <div className="app-shell">
        <main className="empty-state" role="alert">
          <h1 className="empty-state-message">Something went wrong showing this page.</h1>
          <div className="empty-state-actions" style={{ display: "flex", gap: "16px", flexWrap: "wrap", alignItems: "center" }}>
            <button
              type="button"
              className="clear-filters-btn"
              onClick={() => window.location.reload()}
            >
              Reload
            </button>
            <button
              type="button"
              className="bookmark-btn"
              style={{ minHeight: "44px" }}
              onClick={() => {
                window.location.assign("./");
              }}
            >
              Reset filters and reload
            </button>
          </div>
        </main>
      </div>
    );
  }
}
