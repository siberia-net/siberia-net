import { Component, type ErrorInfo, type ReactNode } from "react";

type Props = {
  children: ReactNode;
  fallbackTitle?: string;
};

type State = {
  error: Error | null;
};

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("KARDON UI error", error, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <main className="workspace error-screen" id="workspace-main">
        <div className="shell">
          <p className="mono">KARDON · ошибка интерфейса</p>
          <h1>{this.props.fallbackTitle || "Раздел не открылся"}</h1>
          <p>
            Данные не потеряны. Скопируйте сообщение ниже и откройте Health Center, чтобы проверить
            базу, модели и журнал.
          </p>
          <pre>{this.state.error.message}</pre>
          <div className="workspace-actions">
            <button className="btn" type="button" onClick={() => this.setState({ error: null })}>
              Попробовать снова
            </button>
            <button className="btn ghost" type="button" onClick={() => window.location.reload()}>
              Перезагрузить
            </button>
          </div>
        </div>
      </main>
    );
  }
}
