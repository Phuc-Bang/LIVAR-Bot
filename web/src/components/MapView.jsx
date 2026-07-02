import { useRef, useEffect, useState, useCallback } from 'react';
import { Map as MapIcon, Plus, Minus, Crosshair, Target, X, Save, Navigation, Download, FolderOpen, Trash2 } from 'lucide-react';

export default function MapView({ robotPose, mapData, mapInfo, lidarScan, navPath, navGoal, navStatus, onSetGoal, onCancelGoal, onSaveMap, onSetInitPose, onDownloadMap, apiBase, nav2Ready }) {
  const canvasRef = useRef(null);
  const [zoom, setZoom] = useState(60.0);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [animTime, setAnimTime] = useState(0);
  const mapOffscreenRef = useRef(null);

  useEffect(() => {
    let animId;
    const update = (time) => {
      setAnimTime(time / 1000.0);
      animId = requestAnimationFrame(update);
    };
    animId = requestAnimationFrame(update);
    return () => cancelAnimationFrame(animId);
  }, []);

  // Build cached offscreen canvas when map data changes (1-2Hz from SLAM).
  // This avoids iterating 160k pixels 60 times per second in the render loop.
  useEffect(() => {
    if (!mapData || !mapInfo || mapData.length === 0) {
      mapOffscreenRef.current = null;
      return;
    }
    const { width: mWidth, height: mHeight } = mapInfo;
    const offCanvas = document.createElement('canvas');
    offCanvas.width = mWidth;
    offCanvas.height = mHeight;
    const offCtx = offCanvas.getContext('2d');
    const imgData = offCtx.createImageData(mWidth, mHeight);

    const isWall = (x, y) => {
      if (x < 0 || x >= mWidth || y < 0 || y >= mHeight) return false;
      return mapData[x + y * mWidth] >= 50;
    };

    for (let y = 0; y < mHeight; y++) {
      for (let x = 0; x < mWidth; x++) {
        const mapIdx = x + y * mWidth;
        const val = mapData[mapIdx];
        const offscreenY = mHeight - 1 - y;
        const idx = (x + offscreenY * mWidth) * 4;

        if (val === -1) {
          // Vùng chưa quét: tối, đồng màu nền canvas
          imgData.data[idx] = 21;
          imgData.data[idx + 1] = 24;
          imgData.data[idx + 2] = 27;
          imgData.data[idx + 3] = 255;
        } else if (val < 50) {
          // Sàn đã quét (free space): trắng/xám rất nhạt
          imgData.data[idx] = 232;
          imgData.data[idx + 1] = 234;
          imgData.data[idx + 2] = 237;
          imgData.data[idx + 3] = 255;
        } else {
          // Tường: chỉ tô đậm ô biên (giáp free/unknown) để ra viền mỏng,
          // ô nằm sâu trong khối tường giữ màu như free space (không lộ khối đặc).
          const edge = !isWall(x - 1, y) || !isWall(x + 1, y) || !isWall(x, y - 1) || !isWall(x, y + 1);
          if (edge) {
            imgData.data[idx] = 15;
            imgData.data[idx + 1] = 23;
            imgData.data[idx + 2] = 42;
          } else {
            imgData.data[idx] = 232;
            imgData.data[idx + 1] = 234;
            imgData.data[idx + 2] = 237;
          }
          imgData.data[idx + 3] = 255;
        }
      }
    }
    offCtx.putImageData(imgData, 0, 0);
    mapOffscreenRef.current = offCanvas;
  }, [mapData, mapInfo]);

  const [isDrag, setIsDrag] = useState(false);
  const dragStartRef = useRef({ x: 0, y: 0, panX: 0, panY: 0 });

  // Place mode: null | 'goal' (đặt đích Nav2) | 'pose' (đặt pose ban đầu AMCL).
  // Cùng cơ chế click + kéo để chọn hướng; callback khác nhau lúc thả chuột.
  const [placeMode, setPlaceMode] = useState(null);

  // Panel danh sách map đã lưu trên Pi (~/maps), gọi GET /api/maps
  const [showMapList, setShowMapList] = useState(false);
  const [savedMaps, setSavedMaps] = useState([]);
  const [mapListLoading, setMapListLoading] = useState(false);

  const fetchMapList = useCallback(() => {
    if (!apiBase) return;
    setMapListLoading(true);
    fetch(`${apiBase}/api/maps`)
      .then((r) => r.json())
      .then((d) => setSavedMaps(d.maps || []))
      .catch(() => setSavedMaps([]))
      .finally(() => setMapListLoading(false));
  }, [apiBase]);

  useEffect(() => {
    if (showMapList) fetchMapList();
  }, [showMapList, fetchMapList]);

  const handleDeleteMap = useCallback((name) => {
    if (!apiBase) return;
    if (!window.confirm(`Xóa map "${name}" khỏi Pi? Không thể hoàn tác.`)) return;
    fetch(`${apiBase}/api/map?name=${encodeURIComponent(name)}`, { method: 'DELETE' })
      .then((r) => { if (!r.ok) throw new Error(); })
      .then(fetchMapList)
      .catch(() => alert(`Xóa map "${name}" thất bại.`));
  }, [apiBase, fetchMapList]);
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

    ctx.fillStyle = '#1a1d21';
    ctx.fillRect(0, 0, width, height);

    ctx.save();
    // Center + pan + zoom. Negative Y scale flips axis so ROS world coords (Y-up) work naturally.
    ctx.translate(width / 2 + pan.x, height / 2 + pan.y);
    ctx.scale(zoom, -zoom);

    const offCanvas = mapOffscreenRef.current;
    if (offCanvas && mapInfo) {
      const { resolution, width: mWidth, height: mHeight, origin_x, origin_y } = mapInfo;

      ctx.save();
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = 'high';
      ctx.translate(origin_x, origin_y + mHeight * resolution);
      ctx.scale(resolution, -resolution);
      ctx.drawImage(offCanvas, 0, 0);
      ctx.restore();
    } else {
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.05)';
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
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(navPath[0].x, navPath[0].y);
      for (let i = 1; i < navPath.length; i++) {
        ctx.lineTo(navPath[i].x, navPath[i].y);
      }
      
      // Nền phát sáng tỏa nhẹ xung quanh đường đi
      ctx.strokeStyle = 'rgba(245, 158, 11, 0.18)';
      ctx.lineWidth = 0.05;
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';
      ctx.stroke();

      // Nét vẽ chính đứt quãng chuyển động cuộn chảy (Flowing Path)
      ctx.strokeStyle = 'rgb(245, 158, 11)';
      ctx.lineWidth = 0.02;
      ctx.setLineDash([0.15, 0.10]); // nét đứt quãng (mét)
      ctx.lineDashOffset = -animTime * 0.25; // chuyển động tiến lên phía trước
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';
      ctx.stroke();
      ctx.restore();
    }

    // --- Navigation goal marker (committed or draft preview) ---
    const goal = draftGoal || navGoal;
    if (goal) {
      const drafting = !!draftGoal;
      // pose draft = xanh dương; goal succeeded = emerald, failed = coral, else amber.
      let gc = '245, 158, 11';
      if (drafting && placeMode === 'pose') gc = '59, 130, 246';
      else if (!drafting && navStatus === 'succeeded') gc = '16, 185, 129';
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

      // 1. Tia laser quét, rất nhạt để không lấn át map
      lidarScan.forEach((pt) => {
        const grad = ctx.createLinearGradient(0, 0, pt.x, pt.y);
        grad.addColorStop(0, 'rgba(239, 68, 68, 0.05)');
        grad.addColorStop(1, 'rgba(239, 68, 68, 0.01)');

        ctx.strokeStyle = grad;
        ctx.lineWidth = 0.008;
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(pt.x, pt.y);
        ctx.stroke();
      });

      // 2. Điểm va chạm LiDAR, không glow
      ctx.fillStyle = 'rgba(239, 68, 68, 0.7)';
      lidarScan.forEach((pt) => {
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, 0.018, 0, 2 * Math.PI);
        ctx.fill();
      });

      ctx.restore();
    }

    // --- Pulse nhẹ quanh robot (chu kỳ 2s) ---
    const pulseRadius = (animTime % 2.0) * 0.8;
    const pulseAlpha = 1.0 - (animTime % 2.0) / 2.0;
    ctx.save();
    ctx.beginPath();
    ctx.arc(rx, ry, pulseRadius, 0, 2 * Math.PI);
    ctx.strokeStyle = `rgba(16, 185, 129, ${pulseAlpha * 0.25})`;
    ctx.lineWidth = 0.015;
    ctx.stroke();
    ctx.restore();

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
    if (!mapOffscreenRef.current) {
      ctx.fillStyle = 'rgba(200, 205, 210, 0.55)';
      ctx.font = `${Math.min(14, width * 0.03)}px monospace`;
      ctx.textAlign = 'center';
      ctx.fillText('Đang chờ dữ liệu SLAM...', width / 2, height / 2 + 36);
      ctx.font = `${Math.min(11, width * 0.022)}px monospace`;
      ctx.fillText('ros2 launch livar_bot slam.launch.py', width / 2, height / 2 + 56);
    }

    if (mapInfo) {
      ctx.fillStyle = 'rgba(200, 205, 210, 0.7)';
      ctx.font = '11px monospace';
      ctx.textAlign = 'left';
      ctx.fillText(
        `${mapInfo.width}×${mapInfo.height}  res=${mapInfo.resolution}m  zoom=${zoom.toFixed(0)}px/m`,
        12,
        height - 10
      );
    }
  }, [robotPose, mapInfo, lidarScan, navPath, navGoal, navStatus, draftGoal, placeMode, zoom, pan, animTime]);

  // --- Pointer handling: pan in normal mode, place goal in goal mode ---
  const handleMouseDown = (e) => {
    if (placeMode) {
      const rect = canvasRef.current.getBoundingClientRect();
      goalStartRef.current = screenToWorld(e.clientX - rect.left, e.clientY - rect.top);
      setDraftGoal({ ...goalStartRef.current, theta: 0 });
      return;
    }
    setIsDrag(true);
    dragStartRef.current = { x: e.clientX, y: e.clientY, panX: pan.x, panY: pan.y };
  };

  const handleMouseMove = (e) => {
    if (placeMode && goalStartRef.current) {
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
    if (placeMode && goalStartRef.current) {
      const g = draftGoal || { ...goalStartRef.current, theta: 0 };
      if (placeMode === 'pose') {
        onSetInitPose?.(g.x, g.y, g.theta);
      } else {
        onSetGoal?.(g.x, g.y, g.theta);
      }
      goalStartRef.current = null;
      setDraftGoal(null);
      setPlaceMode(null); // one-shot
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
          style={{ touchAction: 'none', cursor: placeMode ? 'crosshair' : undefined }}
        />

        {/* Place mode hint */}
        {placeMode && (
          <div className="map-hint">
            <Crosshair size={13} strokeWidth={2} aria-hidden="true" />
            {placeMode === 'pose'
              ? 'Nhấp để đặt vị trí robot · kéo để chọn hướng'
              : 'Nhấp để đặt đích · kéo để chọn hướng'}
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

        {/* Saved maps panel (~/maps trên Pi) */}
        {showMapList && (
          <div className="map-list-panel">
            <div className="map-list-header">
              <span>Map đã lưu ({savedMaps.length})</span>
              <button className="map-btn" title="Đóng" onClick={() => setShowMapList(false)}>
                <X size={14} strokeWidth={2.5} />
              </button>
            </div>
            {mapListLoading ? (
              <div className="map-list-empty">Đang tải...</div>
            ) : savedMaps.length === 0 ? (
              <div className="map-list-empty">Chưa có map nào trong ~/maps</div>
            ) : (
              <ul className="map-list-items">
                {savedMaps.map((name) => (
                  <li key={name} className="map-list-item">
                    <span className="map-list-name">{name}</span>
                    <div className="map-list-actions">
                      <button
                        className="map-btn"
                        title="Tải về máy (.zip)"
                        onClick={() => onDownloadMap?.(name)}
                      >
                        <Download size={14} strokeWidth={2} />
                      </button>
                      <button
                        className="map-btn map-btn-danger"
                        title="Xóa map"
                        onClick={() => handleDeleteMap(name)}
                      >
                        <Trash2 size={14} strokeWidth={2} />
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        <div className="map-controls">
          <button
            className={`map-btn ${placeMode === 'goal' ? 'active' : ''}`}
            title={nav2Ready
              ? 'Đặt đích đến (click bản đồ, kéo chọn hướng)'
              : 'Chưa sẵn sàng: Nav2 chưa chạy (mới ở Mức 1 — dựng map)'}
            aria-pressed={placeMode === 'goal'}
            disabled={!nav2Ready}
            onClick={() => setPlaceMode((m) => (m === 'goal' ? null : 'goal'))}
          >
            <Target size={16} strokeWidth={2} />
          </button>
          <button
            className={`map-btn ${placeMode === 'pose' ? 'active' : ''}`}
            title="Đặt vị trí ban đầu của robot (2D Pose Estimate cho AMCL)"
            aria-pressed={placeMode === 'pose'}
            onClick={() => setPlaceMode((m) => (m === 'pose' ? null : 'pose'))}
          >
            <Navigation size={16} strokeWidth={2} />
          </button>
          <button
            className="map-btn"
            title="Lưu bản đồ lên Pi (.pgm/.yaml + .posegraph)"
            onClick={() => {
              const name = window.prompt('Tên map để lưu (~/maps/<tên>):', 'phong1');
              if (name) onSaveMap?.(name);
            }}
          >
            <Save size={16} strokeWidth={2} />
          </button>
          <button
            className="map-btn"
            title="Tải map đã lưu về máy tính (.zip)"
            onClick={() => {
              const name = window.prompt('Tên map để tải về máy (.zip):', 'phong1');
              if (name) onDownloadMap?.(name);
            }}
          >
            <Download size={16} strokeWidth={2} />
          </button>
          <button
            className={`map-btn ${showMapList ? 'active' : ''}`}
            title="Danh sách map đã lưu trên Pi"
            aria-pressed={showMapList}
            onClick={() => setShowMapList((v) => !v)}
          >
            <FolderOpen size={16} strokeWidth={2} />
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
