import { useRef, useEffect, useState, useCallback } from 'react';
import { Map as MapIcon, Plus, Minus, Crosshair, Target, X } from 'lucide-react';

export default function MapView({ robotPose, mapData, mapInfo, lidarScan, navPath, navGoal, navStatus, onSetGoal, onCancelGoal }) {
  const canvasRef = useRef(null);
  const [zoom, setZoom] = useState(60.0);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isDrag, setIsDrag] = useState(false);
  const dragStartRef = useRef({ x: 0, y: 0, panX: 0, panY: 0 });

  // Goal-setting mode: click the map to place a goal, drag to aim heading.
  const [goalMode, setGoalMode] = useState(false);
  const [draftGoal, setDraftGoal] = useState(null); // {x, y, theta} while dragging
  const goalStartRef = useRef(null); // world {x, y} where the press began

  // Convert a screen (CSS px) point to ROS world coordinates, inverting the
  // canvas transform used when drawing (translate + scale(zoom, -zoom)).
  const screenToWorld = useCallback((cssX, cssY) => {
    const canvas = canvasRef.current;
    const rect = canvas.getBoundingClientRect();
    const width = rect.width;
    const height = rect.height;
    return {
      x: (cssX - (width / 2 + pan.x)) / zoom,
      y: -(cssY - (height / 2 + pan.y)) / zoom,
    };
  }, [pan, zoom]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    canvas.width = rect.width * dpr;
    canvas.height = rect.height * dpr;
    ctx.scale(dpr, dpr);

    const width = rect.width;
    const height = rect.height;

    ctx.fillStyle = '#080a0e';
    ctx.fillRect(0, 0, width, height);

    // Vẽ nền lưới ma trận động (Cyberpunk Grid)
    ctx.save();
    ctx.strokeStyle = 'rgba(0, 240, 255, 0.025)'; // Màu xanh cyan cực mờ
    ctx.lineWidth = 1;
    const gridSize = 40; // Khoảng cách lưới cơ bản (px)
    
    // Tính toán offset dịch chuyển lưới dựa trên pan
    const startX = (pan.x % gridSize) - gridSize;
    const startY = (pan.y % gridSize) - gridSize;
    
    for (let x = startX; x < width; x += gridSize) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, height);
      ctx.stroke();
    }
    for (let y = startY; y < height; y += gridSize) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(width, y);
      ctx.stroke();
    }
    ctx.restore();

    ctx.save();
    // Center + pan + zoom. Negative Y scale flips axis so ROS world coords (Y-up) work naturally.
    ctx.translate(width / 2 + pan.x, height / 2 + pan.y);
    ctx.scale(zoom, -zoom);

    if (mapData && mapInfo && mapData.length > 0) {
      const { resolution, width: mWidth, height: mHeight, origin_x, origin_y } = mapInfo;

      for (let y = 0; y < mHeight; y++) {
        for (let x = 0; x < mWidth; x++) {
          const val = mapData[x + y * mWidth];

          let fillStyle;
          if (val === -1) {
            fillStyle = 'rgba(12, 15, 22, 0.98)';
          } else if (val === 0) {
            fillStyle = 'rgba(100, 150, 190, 0.50)';
          } else if (val > 65) {
            fillStyle = '#dde6f0';
          } else {
            const a = 0.3 + (val / 65) * 0.55;
            fillStyle = `rgba(190, 210, 225, ${a})`;
          }

          ctx.fillStyle = fillStyle;
          ctx.fillRect(
            origin_x + x * resolution,
            origin_y + y * resolution,
            resolution * 1.02,
            resolution * 1.02
          );
        }
      }
    } else {
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.04)';
      ctx.lineWidth = 0.02;
      for (let i = -10; i <= 10; i++) {
        ctx.beginPath(); ctx.moveTo(i, -10); ctx.lineTo(i, 10); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(-10, i); ctx.lineTo(10, i); ctx.stroke();
      }
      ctx.strokeStyle = 'rgba(16, 185, 129, 0.3)';
      ctx.lineWidth = 0.04;
      ctx.beginPath(); ctx.moveTo(-0.3, 0); ctx.lineTo(0.3, 0); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, -0.3); ctx.lineTo(0, 0.3); ctx.stroke();
    }

    // --- Nav2 planned path ---
    if (navPath && navPath.length > 1) {
      ctx.beginPath();
      ctx.moveTo(navPath[0].x, navPath[0].y);
      for (let i = 1; i < navPath.length; i++) {
        ctx.lineTo(navPath[i].x, navPath[i].y);
      }
      ctx.strokeStyle = 'rgba(251, 191, 36, 0.85)'; // amber
      ctx.lineWidth = 0.025;
      ctx.lineJoin = 'round';
      ctx.stroke();
    }

    // --- Navigation goal marker (committed or draft preview) ---
    const goal = draftGoal || navGoal;
    if (goal) {
      const drafting = !!draftGoal;
      // succeeded = emerald, failed = coral, otherwise amber.
      let gc = '245, 158, 11';
      if (!drafting && navStatus === 'succeeded') gc = '16, 185, 129';
      else if (!drafting && navStatus === 'failed') gc = '239, 68, 68';

      ctx.save();
      ctx.translate(goal.x, goal.y);
      // Outer ring
      ctx.beginPath();
      ctx.arc(0, 0, 0.14, 0, 2 * Math.PI);
      ctx.fillStyle = `rgba(${gc}, 0.18)`;
      ctx.fill();
      ctx.strokeStyle = `rgb(${gc})`;
      ctx.lineWidth = 0.022;
      ctx.stroke();
      // Center dot
      ctx.beginPath();
      ctx.arc(0, 0, 0.04, 0, 2 * Math.PI);
      ctx.fillStyle = `rgb(${gc})`;
      ctx.fill();
      // Heading arrow (theta, negated because Y flipped)
      ctx.rotate(-goal.theta);
      ctx.strokeStyle = `rgb(${gc})`;
      ctx.lineWidth = 0.03;
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(0.30, 0);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0.30, 0);
      ctx.lineTo(0.22, 0.06);
      ctx.lineTo(0.22, -0.06);
      ctx.closePath();
      ctx.fillStyle = `rgb(${gc})`;
      ctx.fill();
      ctx.restore();
    }

    // --- LiDAR scan (drawn in robot-relative space) ---
    const rx = robotPose?.x ?? 0;
    const ry = robotPose?.y ?? 0;
    const rtheta = robotPose?.theta ?? 0;

    if (lidarScan && lidarScan.length > 0) {
      ctx.save();
      ctx.translate(rx, ry);
      ctx.rotate(-rtheta);

      ctx.strokeStyle = 'rgba(239, 68, 68, 0.12)';
      ctx.lineWidth = 0.012;
      lidarScan.forEach((pt) => {
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(pt.x, pt.y);
        ctx.stroke();
      });

      ctx.fillStyle = 'rgba(239, 68, 68, 0.85)';
      lidarScan.forEach((pt) => {
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, 0.028, 0, 2 * Math.PI);
        ctx.fill();
      });
      ctx.restore();
    }

    // --- Robot body ---
    ctx.save();
    ctx.translate(rx, ry);
    ctx.rotate(-rtheta);

    ctx.beginPath();
    ctx.arc(0, 0, 0.20, 0, 2 * Math.PI);
    ctx.fillStyle = 'rgba(16, 185, 129, 0.10)';
    ctx.fill();

    ctx.beginPath();
    ctx.arc(0, 0, 0.15, 0, 2 * Math.PI);
    ctx.fillStyle = 'rgba(16, 185, 129, 0.28)';
    ctx.fill();
    ctx.strokeStyle = '#10b981';
    ctx.lineWidth = 0.022;
    ctx.stroke();

    ctx.fillStyle = '#10b981';
    ctx.beginPath();
    ctx.moveTo(0.14, 0);
    ctx.lineTo(-0.07, 0.065);
    ctx.lineTo(-0.035, 0);
    ctx.lineTo(-0.07, -0.065);
    ctx.closePath();
    ctx.fill();

    ctx.restore();
    ctx.restore(); // pop main transform

    // Screen-space overlays
    if (!mapData || mapData.length === 0) {
      ctx.fillStyle = 'rgba(161, 161, 170, 0.55)';
      ctx.font = `${Math.min(14, width * 0.03)}px monospace`;
      ctx.textAlign = 'center';
      ctx.fillText('Đang chờ dữ liệu SLAM...', width / 2, height / 2 + 36);
      ctx.font = `${Math.min(11, width * 0.022)}px monospace`;
      ctx.fillText('ros2 launch livar_bot slam.launch.py', width / 2, height / 2 + 56);
    }

    if (mapInfo) {
      ctx.fillStyle = 'rgba(100, 120, 140, 0.7)';
      ctx.font = '11px monospace';
      ctx.textAlign = 'left';
      ctx.fillText(
        `${mapInfo.width}×${mapInfo.height}  res=${mapInfo.resolution}m  zoom=${zoom.toFixed(0)}px/m`,
        12,
        height - 10
      );
    }
  }, [robotPose, mapData, mapInfo, lidarScan, navPath, navGoal, navStatus, draftGoal, zoom, pan]);

  // --- Pointer handling: pan in normal mode, place goal in goal mode ---
  const handleMouseDown = (e) => {
    if (goalMode) {
      const rect = canvasRef.current.getBoundingClientRect();
      goalStartRef.current = screenToWorld(e.clientX - rect.left, e.clientY - rect.top);
      setDraftGoal({ ...goalStartRef.current, theta: 0 });
      return;
    }
    setIsDrag(true);
    dragStartRef.current = { x: e.clientX, y: e.clientY, panX: pan.x, panY: pan.y };
  };

  const handleMouseMove = (e) => {
    if (goalMode && goalStartRef.current) {
      const rect = canvasRef.current.getBoundingClientRect();
      const cur = screenToWorld(e.clientX - rect.left, e.clientY - rect.top);
      const theta = Math.atan2(cur.y - goalStartRef.current.y, cur.x - goalStartRef.current.x);
      setDraftGoal({ x: goalStartRef.current.x, y: goalStartRef.current.y, theta });
      return;
    }
    if (!isDrag) return;
    const { x, y, panX, panY } = dragStartRef.current;
    setPan({ x: panX + (e.clientX - x), y: panY + (e.clientY - y) });
  };

  const handleMouseUp = () => {
    if (goalMode && goalStartRef.current) {
      const g = draftGoal || { ...goalStartRef.current, theta: 0 };
      onSetGoal?.(g.x, g.y, g.theta);
      goalStartRef.current = null;
      setDraftGoal(null);
      setGoalMode(false); // one-shot
      return;
    }
    setIsDrag(false);
  };

  const handleWheel = useCallback((e) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.15 : 0.87;
    setZoom((prev) => Math.max(5, Math.min(300, prev * factor)));
  }, []);

  const handleReset = () => {
    setZoom(60.0);
    setPan({ x: 0, y: 0 });
  };

  const statusMeta = {
    idle: null,
    active: { label: 'ĐANG ĐIỀU HƯỚNG', color: 'var(--color-amber)' },
    succeeded: { label: 'ĐÃ ĐẾN ĐÍCH', color: 'var(--color-emerald)' },
    failed: { label: 'THẤT BẠI', color: 'var(--color-coral)' },
    canceled: { label: 'ĐÃ HỦY', color: 'var(--color-text-secondary)' },
  }[navStatus] || null;

  return (
    <div className="bento-card col-8">
      <div className="card-header">
        <div className="card-title">
          <MapIcon size={18} strokeWidth={2} aria-hidden="true" /> Bản đồ SLAM &amp; Điều hướng
        </div>
        <div className="card-subtitle">
          {mapInfo ? `${mapInfo.width}×${mapInfo.height} · ${mapInfo.resolution}m/cell` : 'REAL-TIME MAP'}
        </div>
      </div>

      <div className="map-canvas-container">
        <canvas
          ref={canvasRef}
          className="map-canvas"
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onMouseLeave={handleMouseUp}
          onWheel={handleWheel}
          style={{ touchAction: 'none', cursor: goalMode ? 'crosshair' : undefined }}
        />

        {/* Goal mode hint */}
        {goalMode && (
          <div className="map-hint">
            <Crosshair size={13} strokeWidth={2} aria-hidden="true" />
            Nhấp để đặt đích · kéo để chọn hướng
          </div>
        )}

        {/* Navigation status pill */}
        {statusMeta && (
          <div className="map-status" style={{ '--status-color': statusMeta.color }}>
            <span className="map-status-dot" />
            {statusMeta.label}
            {(navStatus === 'active') && (
              <button className="map-status-cancel" onClick={onCancelGoal} title="Hủy điều hướng" aria-label="Hủy điều hướng">
                <X size={13} strokeWidth={2.5} />
              </button>
            )}
          </div>
        )}

        <div className="map-controls">
          <button
            className={`map-btn ${goalMode ? 'active' : ''}`}
            title="Đặt đích đến (click bản đồ)"
            aria-pressed={goalMode}
            onClick={() => setGoalMode((v) => !v)}
          >
            <Target size={16} strokeWidth={2} />
          </button>
          <span className="map-controls-divider" />
          <button className="map-btn" title="Phóng to" onClick={() => setZoom((z) => Math.min(300, z * 1.2))}>
            <Plus size={16} strokeWidth={2} />
          </button>
          <button className="map-btn" title="Thu nhỏ" onClick={() => setZoom((z) => Math.max(5, z * 0.8))}>
            <Minus size={16} strokeWidth={2} />
          </button>
          <button className="map-btn" title="Đặt lại khung nhìn" onClick={handleReset}>
            <Crosshair size={16} strokeWidth={2} />
          </button>
        </div>
      </div>
    </div>
  );
}
