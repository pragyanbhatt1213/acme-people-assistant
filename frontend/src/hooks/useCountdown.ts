import { useCallback, useEffect, useState } from 'react';

export function useCountdown() {
  const [secondsLeft, setSecondsLeft] = useState(0);

  useEffect(() => {
    if (secondsLeft <= 0) {
      return;
    }

    const timer = window.setInterval(() => {
      setSecondsLeft((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);

    return () => {
      window.clearInterval(timer);
    };
  }, [secondsLeft]);

  const startCountdown = useCallback((seconds: number) => {
    const normalized = Math.max(0, Math.ceil(seconds));
    setSecondsLeft(normalized);
  }, []);

  const resetCountdown = useCallback(() => {
    setSecondsLeft(0);
  }, []);

  return {
    secondsLeft,
    isActive: secondsLeft > 0,
    startCountdown,
    resetCountdown,
  };
}
