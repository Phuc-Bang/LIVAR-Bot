import { useState } from 'react';
import { Camera, AlertTriangle } from 'lucide-react';

export default function CameraView({ isEmergency, hasYoloEmergency }) {
  const [streamError, setStreamError] = useState(false);

  const getStreamUrl = () => {
    const params = new URLSearchParams(window.location.search);
    const hostParam = params.get('host');
    if (hostParam) {
      return `http://${hostParam}/api/stream`;
    }
    if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
      return 'http://localhost:8000/api/stream';
    }
    return '/api/stream';
  };

  return (
    <div className={`bento-card col-6 ${hasYoloEmergency || isEmergency ? 'danger-border-glow' : ''}`}>
      <div className="card-header">
        <div className="card-title">
          <Camera size={18} strokeWidth={2} aria-hidden="true" /> Luồng Camera AI
        </div>
        <div className="card-subtitle">LIVE STREAM</div>
      </div>

      <div className="camera-view-container">
        {!streamError ? (
          <img
            src={getStreamUrl()}
            alt="Camera stream"
            className="camera-stream"
            onError={() => setStreamError(true)}
          />
        ) : (
          <div className="camera-placeholder">
            <AlertTriangle size={44} strokeWidth={1.5} color="var(--color-amber)" aria-hidden="true" />
            <p>Không kết nối được camera stream</p>
            <button
              className="action-button primary"
              style={{ width: 'auto', padding: '8px 16px', fontSize: '13px' }}
              onClick={() => setStreamError(false)}
            >
              Thử lại
            </button>
          </div>
        )}

        <div className="camera-overlay">
          <span className={`status-indicator ${!streamError ? 'connected' : 'disconnected'}`}></span>
          <span>YOLOv11n Active</span>
        </div>
      </div>
    </div>
  );
}
