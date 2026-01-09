import { useApp } from '@/context/AppContext';
import './Messages.css';

export function Messages() {
  const { error, warning } = useApp();

  return (
    <>
      {error && <div className="error-message">{error}</div>}
      {warning && <div className="warning-message">{warning}</div>}
    </>
  );
}
