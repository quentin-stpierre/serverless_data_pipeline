import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api/client';

export interface ActiveRunState {
  executionId: string;
  state: string;
  error?: string | null;
}

export function useExecutionPoller(onSucceeded?: (searchName: string) => void) {
  const [runs, setRuns] = useState<Record<string, ActiveRunState>>({});
  const timersRef = useRef<Record<string, number>>({});
  const onSucceededRef = useRef(onSucceeded);
  onSucceededRef.current = onSucceeded;

  const stopPolling = useCallback((searchName: string) => {
    const timer = timersRef.current[searchName];
    if (timer) {
      window.clearInterval(timer);
      delete timersRef.current[searchName];
    }
  }, []);

  const startRun = useCallback(
    async (searchName: string) => {
      stopPolling(searchName);
      setRuns((prev) => ({
        ...prev,
        [searchName]: { executionId: '', state: 'STARTING', error: null },
      }));

      try {
        const res = await api.runTrackingNow(searchName);
        setRuns((prev) => ({
          ...prev,
          [searchName]: { executionId: res.execution_id, state: res.state, error: null },
        }));

        const timerId = window.setInterval(async () => {
          try {
            const statusRes = await api.getExecutionStatus(res.execution_id, searchName);
            setRuns((prev) => ({
              ...prev,
              [searchName]: {
                executionId: res.execution_id,
                state: statusRes.state,
                error: statusRes.error,
              },
            }));

            if (statusRes.state !== 'ACTIVE') {
              stopPolling(searchName);
              if (statusRes.state === 'SUCCEEDED') {
                onSucceededRef.current?.(searchName);
              }
            }
          } catch (err) {
            stopPolling(searchName);
            setRuns((prev) => ({
              ...prev,
              [searchName]: {
                executionId: res.execution_id,
                state: 'FAILED',
                error: err instanceof Error ? err.message : 'Polling failed',
              },
            }));
          }
        }, 4000);

        timersRef.current[searchName] = timerId;
      } catch (err) {
        setRuns((prev) => ({
          ...prev,
          [searchName]: {
            executionId: '',
            state: 'FAILED',
            error: err instanceof Error ? err.message : 'Failed to start scrape',
          },
        }));
      }
    },
    [stopPolling]
  );

  useEffect(() => {
    return () => {
      Object.values(timersRef.current).forEach((id) => window.clearInterval(id));
    };
  }, []);

  return { runs, startRun };
}
