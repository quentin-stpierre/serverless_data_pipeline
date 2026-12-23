import { useCallback, useEffect, useState } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { api, ApiError } from './api/client';
import { Layout } from './components/Layout';
import { LoginPage } from './components/LoginPage';
import { TrackingFormModal } from './components/TrackingFormModal';
import { ThemeProvider } from './context/ThemeContext';
import { useExecutionPoller } from './hooks/useExecutionPoller';
import { DashboardPage } from './pages/DashboardPage';
import { TrackingDetailPage } from './pages/TrackingDetailPage';
import type {
  TrackingCard,
  TrackingCreateInput,
  TrackingDocument,
  TrackingUpdateInput,
  UserInfo,
} from './types';

function AppShell() {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [unauthenticated, setUnauthenticated] = useState(false);
  const [trackings, setTrackings] = useState<TrackingCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingTracking, setEditingTracking] = useState<TrackingDocument | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const me = await api.getMe();
      setUser(me);
      setUnauthenticated(false);
      const list = await api.listTrackings('all');
      setTrackings(list);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setUser(null);
        setUnauthenticated(true);
      } else {
        setError(err instanceof Error ? err.message : 'Failed to load dashboard');
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const { runs, startRun } = useExecutionPoller(() => {
    loadAll();
    setRefreshToken((n) => n + 1);
  });

  const handleCreate = async (payload: TrackingCreateInput) => {
    await api.createTracking(payload);
    await loadAll();
  };

  const handleUpdate = async (searchName: string, payload: TrackingUpdateInput) => {
    await api.updateTracking(searchName, payload);
    await loadAll();
    setRefreshToken((n) => n + 1);
  };

  const handleTogglePause = async (tracking: TrackingDocument) => {
    const nextStatus = tracking.status === 'active' ? 'paused' : 'active';
    await api.updateTracking(tracking.search_name, { status: nextStatus });
    await loadAll();
    setRefreshToken((n) => n + 1);
  };

  const handleDelete = async (searchName: string) => {
    if (!window.confirm(`Archive tracking "${searchName}"? Historical BigQuery data is preserved.`)) {
      return;
    }
    await api.deleteTracking(searchName);
    await loadAll();
  };

  const handleLogout = async () => {
    await api.logout();
    setUser(null);
    setTrackings([]);
    setUnauthenticated(true);
  };

  if (unauthenticated) {
    return (
      <LoginPage
        onSignedIn={(signedInUser) => {
          setUser(signedInUser);
          setUnauthenticated(false);
          loadAll();
        }}
      />
    );
  }

  return (
    <Layout
      user={user}
      onLogout={handleLogout}
      onNewTracking={() => {
        setEditingTracking(null);
        setModalOpen(true);
      }}
    >
      <Routes>
        <Route
          path="/"
          element={
            <DashboardPage
              user={user}
              trackings={trackings}
              loading={loading}
              error={error}
              runs={runs}
              onNewTracking={() => {
                setEditingTracking(null);
                setModalOpen(true);
              }}
              onRunNow={startRun}
              onTogglePause={handleTogglePause}
              onEdit={(t) => {
                setEditingTracking(t);
                setModalOpen(true);
              }}
              onDelete={handleDelete}
            />
          }
        />
        <Route
          path="/trackings/:searchName"
          element={
            <TrackingDetailPage
              runs={runs}
              onRunNow={startRun}
              onEdit={(t) => {
                setEditingTracking(t);
                setModalOpen(true);
              }}
              onTogglePause={handleTogglePause}
              onDelete={handleDelete}
              refreshToken={refreshToken}
            />
          }
        />
      </Routes>

      <TrackingFormModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        defaultEmail={user?.email ?? ''}
        initialTracking={editingTracking}
        onCreate={handleCreate}
        onUpdate={handleUpdate}
      />
    </Layout>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <BrowserRouter>
        <AppShell />
      </BrowserRouter>
    </ThemeProvider>
  );
}
