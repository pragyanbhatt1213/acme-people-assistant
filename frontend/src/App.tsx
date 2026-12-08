import { useSession } from './hooks/useSession';
import { useTheme } from './hooks/useTheme';
import { ChatPage } from './pages/ChatPage';
import { LoginPage } from './pages/LoginPage';

export default function App() {
  const { theme, toggleTheme } = useTheme();
  const { status, employee, sessionMessage, signIn, signOut, expireSession } =
    useSession();

  if (status === 'checking') {
    return (
      <main className="min-h-screen bg-canvas text-ink flex items-center justify-center px-4">
        <div
          aria-label="Restoring session"
          className="w-full max-w-[440px] h-64 rounded-2xl bg-surface border border-border animate-pulse"
        />
      </main>
    );
  }

  if (status === 'authenticated' && employee) {
    return (
      <ChatPage
        employee={employee}
        theme={theme}
        onToggleTheme={toggleTheme}
        onSignOut={signOut}
        onUnauthorized={expireSession}
      />
    );
  }

  return <LoginPage onSignIn={signIn} sessionMessage={sessionMessage} />;
}
