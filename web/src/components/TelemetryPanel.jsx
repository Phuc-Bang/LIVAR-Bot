import { 
  Gauge, AlertOctagon, Package, Activity, Compass, 
  MapPin, RotateCw, Cpu, Battery, BatteryCharging, AlertTriangle 
} from 'lucide-react';

export default function TelemetryPanel({ telemetry, yoloDetections, isEmergency, hasYoloEmergency, cpuTemp, batteryLevel, localization }) {
  const formatNum = (num, decimals = 2) => {
    if (num === undefined || num === null) return '0.00';
    return Number(num).toFixed(decimals);
  };

  const getYawDegrees = (rad) => {
    if (rad === undefined || rad === null) return 0;
    let deg = rad * (180 / Math.PI);
    if (deg < 0) deg += 360;
    return deg;
  };

  const yawDeg = getYawDegrees(telemetry.robot_pose?.theta);

  // Trạng thái định vị (AMCL / relocalization_node)
  const locState = localization?.state || 'unknown';
  const locMeta = {
    tracking: { label: 'ĐANG BÁM (OK)', color: '#10b981' },
    recovering: { label: 'ĐANG ĐỊNH VỊ LẠI', color: '#f59e0b' },
    lost: { label: 'MẤT ĐỊNH VỊ', color: '#ef4444' },
    failed: { label: 'ĐỊNH VỊ THẤT BẠI', color: '#ef4444' },
    unknown: { label: 'CHƯA CÓ DỮ LIỆU', color: '#71717a' },
  }[locState] || { label: locState, color: '#71717a' };

  const isDangerClass = (cls) => {
    const dangerClasses = ['cat', 'dog', 'shoes', 'cable', 'shoe', 'socks', 'wire'];
    return dangerClasses.includes(String(cls).toLowerCase());
  };

  // Màu sắc động cho nhiệt độ CPU
  const getCpuColor = (temp) => {
    if (temp > 75) return '#ef4444'; // Đỏ nguy hiểm
    if (temp > 60) return '#f59e0b'; // Vàng cảnh báo
    return '#10b981'; // Xanh mát mượt
  };

  // Màu sắc động cho Pin
  const getBatteryColor = (level) => {
    if (level < 20) return '#ef4444'; // Sắp hết pin
    if (level < 50) return '#f59e0b'; // Pin trung bình
    return '#10b981'; // Pin đầy
  };

  return (
    <div className="bento-card col-4" style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      {/* Header */}
      <div className="card-header" style={{ paddingBottom: '0px' }}>
        <div className="card-title">
          <Gauge size={18} strokeWidth={2} aria-hidden="true" /> Thông số Telemetry
        </div>
        <div className="card-subtitle">STATUS PANEL</div>
      </div>
      
      {/* La bàn trực quan hóa góc quay Yaw */}
      <div className="compass-visualizer-container" style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '12px',
        background: 'rgba(255, 255, 255, 0.02)',
        borderRadius: '12px',
        border: '1px solid rgba(255, 255, 255, 0.04)',
        gap: '20px'
      }}>
        {/* La bàn SVG */}
        <div style={{ position: 'relative', width: '80px', height: '80px' }}>
          {/* Vòng ngoài cố định */}
          <svg width="80" height="80" style={{ transform: 'rotate(0deg)' }}>
            <circle cx="40" cy="40" r="38" fill="none" stroke="rgba(255, 255, 255, 0.08)" strokeWidth="1.5" />
            <circle cx="40" cy="40" r="34" fill="none" stroke="rgba(255, 255, 255, 0.03)" strokeWidth="1" strokeDasharray="3, 3" />
            
            {/* Chữ chỉ hướng */}
            <text x="40" y="12" fill="rgba(255, 255, 255, 0.4)" fontSize="9" fontWeight="bold" textAnchor="middle">N</text>
            <text x="68" y="43" fill="rgba(255, 255, 255, 0.4)" fontSize="9" fontWeight="bold" textAnchor="middle">E</text>
            <text x="40" y="74" fill="rgba(255, 255, 255, 0.4)" fontSize="9" fontWeight="bold" textAnchor="middle">S</text>
            <text x="12" y="43" fill="rgba(255, 255, 255, 0.4)" fontSize="9" fontWeight="bold" textAnchor="middle">W</text>
          </svg>

          {/* Kim quay (Xoay theo góc robot thật) */}
          <div style={{
            position: 'absolute',
            top: '0',
            left: '0',
            width: '80px',
            height: '80px',
            transition: 'transform 0.15s ease-out',
            transform: `rotate(${yawDeg}deg)`
          }}>
            <svg width="80" height="80">
              {/* Mũi tên hướng Bắc màu đỏ */}
              <polygon points="40,14 43,40 37,40" fill="#ef4444" />
              {/* Kim hướng Nam màu trắng */}
              <polygon points="40,66 43,40 37,40" fill="rgba(255, 255, 255, 0.6)" />
              {/* Tâm kim */}
              <circle cx="40" cy="40" r="3" fill="#ffffff" />
            </svg>
          </div>
        </div>

        {/* Thông số góc xoay chi tiết */}
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          <span style={{ fontSize: '11px', color: 'var(--color-text-secondary)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Hướng Robot</span>
          <span style={{ fontSize: '26px', fontWeight: 'bold', color: 'white', fontFamily: 'monospace', lineHeight: '1.2' }}>
            {yawDeg.toFixed(1)}°
          </span>
          <span style={{ fontSize: '11px', color: '#10b981', display: 'flex', alignItems: 'center', gap: '4px' }}>
            <Compass size={12} /> Yaw Rad: {formatNum(telemetry.robot_pose?.theta, 3)}
          </span>
        </div>
      </div>

      {/* Grid thông số cơ bản */}
      <div className="telemetry-grid" style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(2, 1fr)',
        gap: '12px'
      }}>
        <div className="telemetry-item" style={{ background: 'rgba(255, 255, 255, 0.015)', padding: '10px', borderRadius: '8px', border: '1px solid rgba(255, 255, 255, 0.03)' }}>
          <span className="telemetry-label" style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '11px', color: 'var(--color-text-secondary)' }}>
            <MapPin size={13} style={{ color: '#10b981' }} /> Tọa độ X
          </span>
          <span className="telemetry-value" style={{ display: 'block', fontSize: '20px', fontWeight: 'bold', fontFamily: 'monospace', marginTop: '4px' }}>
            {formatNum(telemetry.robot_pose?.x)}
            <span className="telemetry-unit" style={{ fontSize: '12px', marginLeft: '3px', fontWeight: 'normal', color: 'rgba(255, 255, 255, 0.4)' }}>m</span>
          </span>
        </div>

        <div className="telemetry-item" style={{ background: 'rgba(255, 255, 255, 0.015)', padding: '10px', borderRadius: '8px', border: '1px solid rgba(255, 255, 255, 0.03)' }}>
          <span className="telemetry-label" style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '11px', color: 'var(--color-text-secondary)' }}>
            <MapPin size={13} style={{ color: '#10b981' }} /> Tọa độ Y
          </span>
          <span className="telemetry-value" style={{ display: 'block', fontSize: '20px', fontWeight: 'bold', fontFamily: 'monospace', marginTop: '4px' }}>
            {formatNum(telemetry.robot_pose?.y)}
            <span className="telemetry-unit" style={{ fontSize: '12px', marginLeft: '3px', fontWeight: 'normal', color: 'rgba(255, 255, 255, 0.4)' }}>m</span>
          </span>
        </div>

        <div className="telemetry-item" style={{ background: 'rgba(255, 255, 255, 0.015)', padding: '10px', borderRadius: '8px', border: '1px solid rgba(255, 255, 255, 0.03)' }}>
          <span className="telemetry-label" style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '11px', color: 'var(--color-text-secondary)' }}>
            <Activity size={13} style={{ color: '#f59e0b' }} /> Tốc độ dài
          </span>
          <span className="telemetry-value" style={{ display: 'block', fontSize: '20px', fontWeight: 'bold', fontFamily: 'monospace', marginTop: '4px' }}>
            {formatNum(telemetry.velocity?.linear)}
            <span className="telemetry-unit" style={{ fontSize: '12px', marginLeft: '3px', fontWeight: 'normal', color: 'rgba(255, 255, 255, 0.4)' }}>m/s</span>
          </span>
        </div>

        <div className="telemetry-item" style={{ background: 'rgba(255, 255, 255, 0.015)', padding: '10px', borderRadius: '8px', border: '1px solid rgba(255, 255, 255, 0.03)' }}>
          <span className="telemetry-label" style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '11px', color: 'var(--color-text-secondary)' }}>
            <RotateCw size={13} style={{ color: '#3b82f6' }} /> Tốc độ xoay
          </span>
          <span className="telemetry-value" style={{ display: 'block', fontSize: '20px', fontWeight: 'bold', fontFamily: 'monospace', marginTop: '4px' }}>
            {formatNum(telemetry.velocity?.angular)}
            <span className="telemetry-unit" style={{ fontSize: '12px', marginLeft: '3px', fontWeight: 'normal', color: 'rgba(255, 255, 255, 0.4)' }}>rad/s</span>
          </span>
        </div>
      </div>

      {/* Thông số phần cứng: CPU & Pin */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', padding: '12px', borderRadius: '10px', background: 'rgba(255, 255, 255, 0.01)', border: '1px solid rgba(255, 255, 255, 0.02)' }}>
        {/* Nhiệt độ CPU */}
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', marginBottom: '4px' }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: '4px', color: 'var(--color-text-secondary)' }}>
              <Cpu size={12} /> Nhiệt độ CPU Pi
            </span>
            <span style={{ fontWeight: 'bold', color: getCpuColor(cpuTemp) }}>{formatNum(cpuTemp, 1)}°C</span>
          </div>
          <div style={{ width: '100%', height: '4px', background: 'rgba(255, 255, 255, 0.05)', borderRadius: '2px', overflow: 'hidden' }}>
            <div style={{ width: `${Math.min(100, (cpuTemp / 90) * 100)}%`, height: '100%', background: getCpuColor(cpuTemp), transition: 'width 0.5s ease-out' }}></div>
          </div>
        </div>

        {/* Mức Pin */}
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', marginBottom: '4px' }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: '4px', color: 'var(--color-text-secondary)' }}>
              <Battery size={12} /> Mức Năng lượng Pin
            </span>
            <span style={{ fontWeight: 'bold', color: getBatteryColor(batteryLevel) }}>{batteryLevel}%</span>
          </div>
          <div style={{ width: '100%', height: '4px', background: 'rgba(255, 255, 255, 0.05)', borderRadius: '2px', overflow: 'hidden' }}>
            <div style={{ width: `${batteryLevel}%`, height: '100%', background: getBatteryColor(batteryLevel), transition: 'width 0.5s ease-out' }}></div>
          </div>
        </div>
      </div>
      
      {/* TF Tree Diagnostics (REP-105) */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
        <span className="telemetry-label" style={{ fontSize: '11px', color: 'var(--color-text-secondary)' }}>Cây Hệ Tọa Độ (REP-105 Compliant)</span>
        <div style={{
          display: 'flex',
          flexDirection: 'column',
          gap: '4px',
          padding: '10px 12px',
          borderRadius: '10px',
          background: 'rgba(255, 255, 255, 0.01)',
          border: '1px solid rgba(255, 255, 255, 0.02)',
          fontFamily: 'monospace',
          fontSize: '11px',
          color: 'rgba(255, 255, 255, 0.8)'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <span style={{ color: '#10b981' }}>●</span>
            <span style={{ fontWeight: 'bold', color: '#3b82f6' }}>map</span>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', paddingLeft: '14px', borderLeft: '1px dashed rgba(255, 255, 255, 0.1)', marginLeft: '4px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', margin: '2px 0' }}>
              <span style={{ color: telemetry.tf_tree?.map_to_odom?.includes('Active') ? '#10b981' : '#ef4444' }}>
                {telemetry.tf_tree?.map_to_odom?.includes('Active') ? '└─●' : '└─○'}
              </span>
              <span style={{ fontWeight: 'bold', color: '#10b981' }}>odom</span>
              <span style={{ fontSize: '10px', color: 'var(--color-text-secondary)' }}>
                {telemetry.tf_tree?.map_to_odom ? telemetry.tf_tree.map_to_odom.replace('Active', '') : 'Offline'}
              </span>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', paddingLeft: '22px', borderLeft: '1px dashed rgba(255, 255, 255, 0.1)', marginLeft: '13px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', margin: '2px 0' }}>
                <span style={{ color: telemetry.tf_tree?.odom_to_base_footprint?.includes('Active') ? '#10b981' : '#ef4444' }}>
                  {telemetry.tf_tree?.odom_to_base_footprint?.includes('Active') ? '└─●' : '└─○'}
                </span>
                <span style={{ fontWeight: 'bold', color: '#f59e0b' }}>base_footprint</span>
                <span style={{ fontSize: '10px', color: 'var(--color-text-secondary)' }}>
                  {telemetry.tf_tree?.odom_to_base_footprint ? telemetry.tf_tree.odom_to_base_footprint.replace('Active', '') : 'Offline'}
                </span>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', paddingLeft: '22px', borderLeft: '1px dashed rgba(255, 255, 255, 0.1)', marginLeft: '13px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px', margin: '2px 0' }}>
                  <span style={{ color: telemetry.tf_tree?.base_footprint_to_base_link?.includes('Active') ? '#10b981' : '#ef4444' }}>
                    {telemetry.tf_tree?.base_footprint_to_base_link?.includes('Active') ? '└─●' : '└─○'}
                  </span>
                  <span style={{ fontWeight: 'bold', color: '#a855f7' }}>base_link</span>
                  <span style={{ fontSize: '10px', color: 'var(--color-text-secondary)' }}>
                    {telemetry.tf_tree?.base_footprint_to_base_link ? telemetry.tf_tree.base_footprint_to_base_link.replace('Active', '') : 'Offline'}
                  </span>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', paddingLeft: '22px', borderLeft: '1px dashed rgba(255, 255, 255, 0.1)', marginLeft: '13px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', margin: '2px 0' }}>
                    <span style={{ color: telemetry.tf_tree?.base_link_to_laser_frame?.includes('Active') ? '#10b981' : '#ef4444' }}>
                      {telemetry.tf_tree?.base_link_to_laser_frame?.includes('Active') ? '├──●' : '├──○'}
                    </span>
                    <span style={{ color: '#ec4899' }}>laser_frame</span>
                    <span style={{ fontSize: '10px', color: 'var(--color-text-secondary)' }}>
                      {telemetry.tf_tree?.base_link_to_laser_frame ? telemetry.tf_tree.base_link_to_laser_frame.replace('Active', '') : 'Offline'}
                    </span>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', margin: '2px 0' }}>
                    <span style={{ color: telemetry.tf_tree?.base_link_to_imu_link?.includes('Active') ? '#10b981' : '#ef4444' }}>
                      {telemetry.tf_tree?.base_link_to_imu_link?.includes('Active') ? '└──●' : '└──○'}
                    </span>
                    <span style={{ color: '#06b6d4' }}>imu_link</span>
                    <span style={{ fontSize: '10px', color: 'var(--color-text-secondary)' }}>
                      {telemetry.tf_tree?.base_link_to_imu_link ? telemetry.tf_tree.base_link_to_imu_link.replace('Active', '') : 'Offline'}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Trạng thái an toàn */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
        <span className="telemetry-label" style={{ fontSize: '11px', color: 'var(--color-text-secondary)' }}>Hệ thống An toàn (Failsafe)</span>
        <div style={{ display: 'flex', gap: '10px' }}>
          <span 
            className={`detection-badge ${isEmergency ? 'detection-danger' : ''}`}
            style={{ 
              flex: 1, 
              justifyContent: 'center', 
              borderColor: isEmergency ? '#ef4444' : '#10b981', 
              color: isEmergency ? '#ef4444' : '#10b981',
              background: isEmergency ? 'rgba(239, 68, 68, 0.08)' : 'rgba(16, 185, 129, 0.04)',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              padding: '8px',
              borderRadius: '8px',
              fontSize: '12px',
              fontWeight: 'bold',
              border: '1px solid'
            }}
          >
            {isEmergency ? <AlertOctagon size={14} /> : <Activity size={14} />}
            LiDAR: {isEmergency ? 'DỪNG KHẨN' : 'AN TOÀN'}
          </span>
          <span 
            className={`detection-badge ${hasYoloEmergency ? 'detection-danger' : ''}`}
            style={{ 
              flex: 1, 
              justifyContent: 'center', 
              borderColor: hasYoloEmergency ? '#ef4444' : '#10b981', 
              color: hasYoloEmergency ? '#ef4444' : '#10b981',
              background: hasYoloEmergency ? 'rgba(239, 68, 68, 0.08)' : 'rgba(16, 185, 129, 0.04)',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              padding: '8px',
              borderRadius: '8px',
              fontSize: '12px',
              fontWeight: 'bold',
              border: '1px solid'
            }}
          >
            {hasYoloEmergency ? <AlertTriangle size={14} /> : <Activity size={14} />}
            YOLO: {hasYoloEmergency ? 'DỪNG NÉ' : 'AN TOÀN'}
          </span>
        </div>
      </div>

      {/* Trạng thái định vị (AMCL / relocalization) */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
        <span className="telemetry-label" style={{ fontSize: '11px', color: 'var(--color-text-secondary)' }}>Định vị (Localization)</span>
        <div style={{
          display: 'flex', alignItems: 'center', gap: '8px',
          padding: '8px 12px', borderRadius: '8px', border: '1px solid',
          borderColor: locMeta.color, color: locMeta.color,
          background: `${locMeta.color}14`, fontSize: '12px', fontWeight: 'bold'
        }}>
          <Compass size={14} /> {locMeta.label}
          <span style={{ marginLeft: 'auto', fontFamily: 'monospace', fontSize: '11px', color: 'var(--color-text-secondary)' }}>
            score {formatNum(localization?.score, 2)}
          </span>
        </div>
      </div>

      {/* Vật cản phát hiện */}
      <div style={{ marginTop: '4px' }}>
        <span className="telemetry-label" style={{ display: 'block', marginBottom: '8px', fontSize: '11px', color: 'var(--color-text-secondary)' }}>
          Vật cản nhận diện (YOLOv11)
        </span>
        
        <div className="detection-list" style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
          {yoloDetections && yoloDetections.length > 0 ? (
            yoloDetections.map((det, idx) => {
              const isDanger = isDangerClass(det.class);
              return (
                <div 
                  key={idx} 
                  className={`detection-badge ${isDanger ? 'detection-danger' : ''}`}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px',
                    padding: '4px 10px',
                    borderRadius: '20px',
                    border: '1px solid',
                    borderColor: isDanger ? '#ef4444' : 'rgba(255,255,255,0.15)',
                    background: isDanger ? 'rgba(239, 68, 68, 0.15)' : 'rgba(255,255,255,0.05)',
                    color: isDanger ? '#ef4444' : 'white',
                    fontSize: '12px'
                  }}
                >
                  <span className="detection-name" style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', textTransform: 'capitalize' }}>
                    {isDanger
                      ? <AlertOctagon size={13} strokeWidth={2} aria-hidden="true" />
                      : <Package size={13} strokeWidth={2} aria-hidden="true" />}
                    {det.class}
                  </span>
                  <span className="detection-conf" style={{ fontSize: '10px', opacity: 0.8, fontWeight: 'bold' }}>
                    {(det.confidence * 100).toFixed(0)}%
                  </span>
                </div>
              );
            })
          ) : (
            <div style={{ 
              color: 'var(--color-text-secondary)', 
              fontSize: '13px', 
              fontStyle: 'italic', 
              padding: '12px', 
              background: 'rgba(255,255,255,0.01)',
              border: '1px dashed rgba(255,255,255,0.05)',
              borderRadius: '8px',
              width: '100%',
              textAlign: 'center'
            }}>
              Không phát hiện vật cản nguy hiểm nào.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
