import { useState, useEffect, useRef, useCallback } from 'react';
import { Bot, Play, Square } from 'lucide-react';
import MapView from './components/MapView';
import CameraView from './components/CameraView';
import VirtualJoystick from './components/VirtualJoystick';
import TelemetryPanel from './components/TelemetryPanel';
import WifiConfigPanel from './components/WifiConfigPanel';

export default function App() {
  const [connected, setConnected] = useState(false);

  // Telemetry states
  const [robotPose, setRobotPose] = useState({ x: 0.0, y: 0.0, theta: 0.0 });
  const [velocity, setVelocity] = useState({ linear: 0.0, angular: 0.0 });
  const [lidarEmergency, setLidarEmergency] = useState(false);
  const [yoloEmergency, setYoloEmergency] = useState(false);
  const [yoloDetections, setYoloDetections] = useState([]);
  const [lidarScan, setLidarScan] = useState([]);
  const [tfTree, setTfTree] = useState({});

  // Map states
  const [mapData, setMapData] = useState([]);
  const [mapInfo, setMapInfo] = useState(null);
  const [navPath, setNavPath] = useState([]);
  const [navGoal, setNavGoal] = useState(null);
  const [navStatus, setNavStatus] = useState('idle');

  // Clean state
  const [isCleaning, setIsCleaning] = useState(false);

  // Localization status (từ relocalization_node qua /localization_status)
  const [localization, setLocalization] = useState({ state: 'unknown', score: 0 });

  // Nav2 action server (navigate_to_pose) sẵn sàng chưa — false ở Mức 1 (chỉ SLAM)
  const [nav2Ready, setNav2Ready] = useState(false);

  // Mock Pi telemetry
  const [cpuTemp, setCpuTemp] = useState(41);
  const [batteryLevel, setBatteryLevel] = useState(98);

  const wsRef = useRef(null);
  const apiBaseRef = useRef(''); // http base tương ứng host WebSocket, để tải file map
  const [apiBase, setApiBase] = useState('');

  // Establish WebSocket connection
  useEffect(() => {
    // Priority: VITE_PI_HOST env var → same-host (production) → localhost:8000 (mock dev)
    const params = new URLSearchParams(window.location.search);
    const hostParam = params.get('host');
    
    let socketUrl;
    const piHost = import.meta.env.VITE_PI_HOST;
    if (hostParam) {
      socketUrl = `ws://${hostParam}/api/ws`;
    } else if (piHost) {
      socketUrl = `ws://${piHost}/api/ws`;
    } else if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
      socketUrl = 'ws://localhost:8000/api/ws';
    } else {
      socketUrl = `ws://${window.location.host}/api/ws`;
    }

    // HTTP base cùng host với WebSocket (để tải file map qua trình duyệt)
    const httpBase = socketUrl.replace(/^ws/, 'http').replace('/api/ws', '');
    apiBaseRef.current = httpBase;
    setApiBase(httpBase);

    const connectWs = () => {
      console.log('Connecting to WebSocket:', socketUrl);
      const ws = new WebSocket(socketUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        console.log('WebSocket connected');
        setConnected(true);
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);

          if (msg.type === 'telemetry') {
            if (msg.robot_pose) setRobotPose(msg.robot_pose);
            if (msg.velocity) setVelocity(msg.velocity);
            if (msg.lidar_emergency !== undefined) setLidarEmergency(msg.lidar_emergency);
            if (msg.yolo_emergency !== undefined) setYoloEmergency(msg.yolo_emergency);
            if (msg.yolo_detections) setYoloDetections(msg.yolo_detections);
            if (msg.lidar_scan) setLidarScan(msg.lidar_scan);
            if (msg.cpu_temp) setCpuTemp(msg.cpu_temp);
            if (msg.battery_level) setBatteryLevel(msg.battery_level);
            if (msg.is_cleaning !== undefined) setIsCleaning(msg.is_cleaning);
            if (msg.tf_tree) setTfTree(msg.tf_tree);
            if (msg.localization) setLocalization(msg.localization);
            if (msg.nav2_ready !== undefined) setNav2Ready(msg.nav2_ready);
          } else if (msg.type === 'map') {
            if (msg.map_data) setMapData(msg.map_data);
            if (msg.map_info) setMapInfo(msg.map_info);
          } else if (msg.type === 'nav_path') {
            if (msg.path) setNavPath(msg.path);
          } else if (msg.type === 'nav_status') {
            if (msg.status) setNavStatus(msg.status);
            setNavGoal(msg.goal ?? null);
          } else if (msg.type === 'save_map_result') {
            if (msg.ok) {
              // detail = đường dẫn đầy đủ trên Pi → lấy tên map để mời tải về máy
              const base = String(msg.detail).split(/[\\/]/).pop();
              if (window.confirm(`Đã lưu map trên Pi:\n${msg.detail}\n\nTải bản sao (.zip) về máy tính?`)) {
                downloadMap(base);
              }
            } else {
              alert(`Lưu map thất bại: ${msg.detail}`);
            }
          }
        } catch (e) {
          console.error('Error parsing WS message:', e);
        }
      };

      ws.onclose = () => {
        console.log('WebSocket disconnected, reconnecting in 2s...');
        setConnected(false);
        setTimeout(connectWs, 2000);
      };

      ws.onerror = (err) => {
        console.error('WebSocket error:', err);
      };
    };

    connectWs();

    // Slow simulation of Pi specs updating
    const interval = setInterval(() => {
      setCpuTemp(prev => Math.max(38, Math.min(65, prev + (Math.random() - 0.5) * 2)));
      setBatteryLevel(prev => Math.max(10, prev - (Math.random() > 0.8 ? 1 : 0)));
    }, 5000);

    return () => {
      if (wsRef.current) wsRef.current.close();
      clearInterval(interval);
    };
  }, []);

  // Send teleop command to WebSocket
  const sendTeleop = useCallback((linear, angular) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'teleop',
        linear: parseFloat(linear),
        angular: parseFloat(angular)
      }));
    }
  }, []);

  // Send a navigation goal (map click) to Nav2 via the backend action client
  const sendNavGoal = useCallback((x, y, theta) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'nav_goal', x, y, theta }));
    }
  }, []);

  const cancelNavGoal = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'nav_cancel' }));
    }
  }, []);

  // Lưu map hiện tại (slam_toolbox) → ~/maps/<name>
  const sendSaveMap = useCallback((name) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'save_map', name }));
    }
  }, []);

  // Đặt vị trí ban đầu của robot cho AMCL (2D Pose Estimate)
  const sendInitPose = useCallback((x, y, theta) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'init_pose', x, y, theta }));
    }
  }, []);

  // Tải map đã lưu về máy tính (zip .yaml/.pgm/.posegraph...) qua trình duyệt
  const downloadMap = useCallback((name) => {
    const safe = String(name).replace(/[^a-zA-Z0-9_-]/g, '');
    if (!safe) return;
    const url = `${apiBaseRef.current}/api/map/download?name=${encodeURIComponent(safe)}`;
    const a = document.createElement('a');
    a.href = url;
    a.download = `${safe}.zip`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }, []);

  // Send autonomous clean command
  const toggleClean = () => {
    const nextCleaning = !isCleaning;
    setIsCleaning(nextCleaning);
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'clean',
        action: nextCleaning ? 'start' : 'stop'
      }));
    }
  };

  return (
    <div className="dashboard-container">
      {/* Top Header Row */}
      <header className="header">
        <div className="brand">
          <span className="brand-logo"><Bot size={26} strokeWidth={2} aria-hidden="true" /></span>
          <div>
            <h1>LIVAR-Bot</h1>
            <span style={{ fontSize: '11px', color: 'var(--color-text-secondary)' }}>CONTROL BOARD</span>
          </div>
        </div>

        <div className="status-bar" style={{ display: 'flex', alignItems: 'center', gap: '24px' }}>
          <div className="status-item">
            <span>CPU:</span>
            <span style={{ color: cpuTemp > 60 ? 'var(--color-coral)' : 'white' }}>
              {cpuTemp.toFixed(0)}°C
            </span>
          </div>
          <div className="status-item">
            <span>PIN:</span>
            <span style={{ color: batteryLevel < 20 ? 'var(--color-coral)' : 'white' }}>
              {batteryLevel}%
            </span>
          </div>
          <div className="status-item">
            <span className={`status-indicator ${connected ? 'connected' : 'disconnected'}`}></span>
            <span>{connected ? 'CONNECTED' : 'DISCONNECTED'}</span>
          </div>

          {/* Quick Action Mode Toggle button */}
          <button
            className={`action-button-header ${isCleaning ? 'active-cleaning' : 'idle-cleaning'}`}
            onClick={toggleClean}
            style={{
              padding: '8px 16px',
              borderRadius: '8px',
              fontSize: '12px',
              fontWeight: '600',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              cursor: 'pointer',
              border: '1px solid',
              transition: 'var(--transition-smooth)',
              fontFamily: 'var(--font-sans)'
            }}
          >
            {isCleaning
              ? (
                <>
                  <span className="pulse-dot-red"></span>
                  <Square size={13} strokeWidth={2.5} fill="white" aria-hidden="true" />
                  <span>DỪNG KHẨN CẤP</span>
                </>
              )
              : (
                <>
                  <Play size={13} strokeWidth={2.5} fill="currentColor" aria-hidden="true" />
                  <span>TỰ ĐỘNG CHẠY</span>
                </>
              )}
          </button>
        </div>
      </header>

      {/* Bento Grid Content */}
      <div className="bento-grid">
        {/* Row 1: Map (col-8) + Telemetry (col-4) */}
        <MapView
          robotPose={robotPose}
          mapData={mapData}
          mapInfo={mapInfo}
          lidarScan={lidarScan}
          navPath={navPath}
          navGoal={navGoal}
          navStatus={navStatus}
          onSetGoal={sendNavGoal}
          onCancelGoal={cancelNavGoal}
          onSaveMap={sendSaveMap}
          onSetInitPose={sendInitPose}
          onDownloadMap={downloadMap}
          apiBase={apiBase}
          nav2Ready={nav2Ready}
        />

        <TelemetryPanel
          telemetry={{ robot_pose: robotPose, velocity: velocity, tf_tree: tfTree }}
          yoloDetections={yoloDetections}
          isEmergency={lidarEmergency}
          hasYoloEmergency={yoloEmergency}
          cpuTemp={cpuTemp}
          batteryLevel={batteryLevel}
          localization={localization}
        />

        {/* Row 2: Camera (col-6) + Joystick (col-3) + Wifi Config (col-3) */}
        <CameraView
          isEmergency={lidarEmergency}
          hasYoloEmergency={yoloEmergency}
        />

        <VirtualJoystick onMove={sendTeleop} />
        
        <WifiConfigPanel />
      </div>
    </div>
  );
}
