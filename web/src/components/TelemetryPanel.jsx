import React from 'react';

export default function TelemetryPanel({ telemetry, yoloDetections, isEmergency, hasYoloEmergency }) {
  const formatNum = (num, decimals = 2) => {
    if (num === undefined || num === null) return '0.00';
    return Number(num).toFixed(decimals);
  };

  const getYawDegrees = (rad) => {
    if (rad === undefined || rad === null) return '0';
    let deg = rad * (180 / Math.PI);
    // Normalize to 0-360
    if (deg < 0) deg += 360;
    return deg.toFixed(1);
  };

  const isDangerClass = (cls) => {
    const dangerClasses = ['cat', 'dog', 'shoes', 'cable', 'shoe', 'socks', 'wire'];
    return dangerClasses.includes(String(cls).toLowerCase());
  };

  return (
    <div className="bento-card col-4">
      <div className="card-header">
        <div className="card-title">
          <span>📊</span> Thông số Telemetry
        </div>
        <div className="card-subtitle">STATUS PANEL</div>
      </div>
      
      <div className="telemetry-grid">
        <div className="telemetry-item">
          <span className="telemetry-label">Vị trí X</span>
          <span className="telemetry-value">
            {formatNum(telemetry.robot_pose?.x)}
            <span className="telemetry-unit">m</span>
          </span>
        </div>
        <div className="telemetry-item">
          <span className="telemetry-label">Vị trí Y</span>
          <span className="telemetry-value">
            {formatNum(telemetry.robot_pose?.y)}
            <span className="telemetry-unit">m</span>
          </span>
        </div>
        <div className="telemetry-item">
          <span className="telemetry-label">Góc quay (Yaw)</span>
          <span className="telemetry-value">
            {getYawDegrees(telemetry.robot_pose?.theta)}
            <span className="telemetry-unit">°</span>
          </span>
        </div>
        <div className="telemetry-item">
          <span className="telemetry-label">Tốc độ tuyến tính</span>
          <span className="telemetry-value">
            {formatNum(telemetry.velocity?.linear)}
            <span className="telemetry-unit">m/s</span>
          </span>
        </div>
        <div className="telemetry-item">
          <span className="telemetry-label">Tốc độ góc</span>
          <span className="telemetry-value">
            {formatNum(telemetry.velocity?.angular)}
            <span className="telemetry-unit">rad/s</span>
          </span>
        </div>
        <div className="telemetry-item" style={{ gridColumn: 'span 2' }}>
          <span className="telemetry-label">Trạng thái an toàn</span>
          <div style={{ display: 'flex', gap: '10px', marginTop: '4px' }}>
            <span 
              className={`detection-badge ${isEmergency ? 'detection-danger' : ''}`}
              style={{ flex: 1, justifyContent: 'center', borderColor: isEmergency ? '#ef4444' : '#10b981', color: isEmergency ? '#ef4444' : '#10b981' }}
            >
              LiDAR: {isEmergency ? 'DỪNG KHẨN' : 'AN TOÀN'}
            </span>
            <span 
              className={`detection-badge ${hasYoloEmergency ? 'detection-danger' : ''}`}
              style={{ flex: 1, justifyContent: 'center', borderColor: hasYoloEmergency ? '#ef4444' : '#10b981', color: hasYoloEmergency ? '#ef4444' : '#10b981' }}
            >
              YOLO: {hasYoloEmergency ? 'PHÁT HIỆN VẬT CẢN' : 'AN TOÀN'}
            </span>
          </div>
        </div>
      </div>

      <div style={{ marginTop: '8px' }}>
        <span className="telemetry-label" style={{ display: 'block', marginBottom: '8px' }}>
          Vật cản phát hiện (YOLOv11)
        </span>
        
        <div className="detection-list">
          {yoloDetections && yoloDetections.length > 0 ? (
            yoloDetections.map((det, idx) => {
              const isDanger = isDangerClass(det.class);
              return (
                <div key={idx} className={`detection-badge ${isDanger ? 'detection-danger' : ''}`}>
                  <span className="detection-name">
                    {isDanger ? '🚨 ' : '📦 '} {det.class}
                  </span>
                  <span className="detection-conf">
                    {(det.confidence * 100).toFixed(0)}%
                  </span>
                </div>
              );
            })
          ) : (
            <div style={{ color: 'var(--color-text-secondary)', fontSize: '13px', fontStyle: 'italic', padding: '12px 0' }}>
              Không phát hiện vật cản nguy hiểm nào.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
