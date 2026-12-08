import { Component, type ErrorInfo, type ReactNode } from 'react';
import { WidgetFallback } from './WidgetFallback';

interface WidgetBoundaryProps {
  children: ReactNode;
}

interface WidgetBoundaryState {
  hasError: boolean;
}

export class WidgetBoundary extends Component<
  WidgetBoundaryProps,
  WidgetBoundaryState
> {
  public state: WidgetBoundaryState = { hasError: false };

  public static getDerivedStateFromError(): WidgetBoundaryState {
    return { hasError: true };
  }

  public componentDidCatch(_error: Error, _info: ErrorInfo): void {
    // Boundary isolates widget rendering errors without crashing the chat.
  }

  public render() {
    if (this.state.hasError) {
      return <WidgetFallback />;
    }
    return this.props.children;
  }
}
