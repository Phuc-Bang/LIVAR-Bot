import React, { useState } from 'react';

export default function CameraView({ isEmergency, hasYoloEmergency }) {
  const [streamError, setStreamError] = useState(false);

  return (
    <div className={`bento-card col-6 ${hasYoloEmergency || isEmergency ? 'danger-border-glow' : ''}`}>
      <div className="card-header">
        <div className="card-title">
          <span>📷</span> Luồng Camera AI
        </div>
        <div className="card-subtitle">LIVE STREAM</div>
      </div>
      
      <div className="camera-view-container">
        {!streamError ? (
          <img 
            src="/api/stream" 
            alt="Camera stream" 
            className="camera-stream"
            onError={() => setStreamError(true)} 
          />
        ) : (
          <div className="camera-placeholder">
            <span style={{ fontSize: '48px' }}>⚠️</span>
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
