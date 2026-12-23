import { useEffect, useRef, useState } from 'react';
import { Plane } from 'lucide-react';
import { api } from '../api/client';
import type { UserInfo } from '../types';

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (config: {
            client_id: string;
            callback: (response: { credential: string }) => void;
          }) => void;
          renderButton: (
            element: HTMLElement,
            options: Record<string, string | number>
          ) => void;
        };
      };
    };
  }
}

interface LoginPageProps {
  onSignedIn: (user: UserInfo) => void;
}

export function LoginPage({ onSignedIn }: LoginPageProps) {
  const buttonRef = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [clientIdMissing, setClientIdMissing] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let pollTimer: number | undefined;

    async function init() {
      try {
        const { google_client_id } = await api.getAuthConfig();
        if (cancelled) return;
        if (!google_client_id) {
          setClientIdMissing(true);
          setLoading(false);
          return;
        }

        const renderGsi = () => {
          if (!window.google?.accounts?.id || !buttonRef.current) return false;
          window.google.accounts.id.initialize({
            client_id: google_client_id,
            callback: async ({ credential }) => {
              setError(null);
              try {
                const user = await api.signInWithGoogle(credential);
                onSignedIn(user);
              } catch (err) {
                setError(err instanceof Error ? err.message : 'Sign-in failed');
              }
            },
          });
          buttonRef.current.innerHTML = '';
          window.google.accounts.id.renderButton(buttonRef.current, {
            theme: 'outline',
            size: 'large',
            shape: 'rectangular',
            text: 'signin_with',
            width: 280,
          });
          setLoading(false);
          return true;
        };

        if (!renderGsi()) {
          pollTimer = window.setInterval(() => {
            if (renderGsi() && pollTimer) {
              window.clearInterval(pollTimer);
            }
          }, 150);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load auth configuration');
          setLoading(false);
        }
      }
    }

    init();
    return () => {
      cancelled = true;
      if (pollTimer) window.clearInterval(pollTimer);
    };
  }, [onSignedIn]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 px-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-lg p-8 text-center space-y-6">
        <div className="flex flex-col items-center gap-3">
          <span className="p-3 rounded-xl bg-blue-600 text-white shadow-sm">
            <Plane className="w-6 h-6" />
          </span>
          <h1 className="text-2xl font-bold tracking-tight">Flight Price Tracker</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Sign in with an allowlisted Google account to view your tracked destinations and price history.
          </p>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300 text-left">
            {error}
          </div>
        )}

        {clientIdMissing ? (
          <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800 text-xs text-amber-800 dark:text-amber-200 text-left">
            <code>GOOGLE_OAUTH_CLIENT_ID</code> is not configured yet on the server. Set{' '}
            <code>google_oauth_client_id</code> in <code>terraform/terraform.tfvars</code> and apply.
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center min-h-[48px]">
            {loading && (
              <p className="text-xs text-slate-400 mb-2">Loading Google Sign-In...</p>
            )}
            <div ref={buttonRef} />
          </div>
        )}
      </div>
    </div>
  );
}
