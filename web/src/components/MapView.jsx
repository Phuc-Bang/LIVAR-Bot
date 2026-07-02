import { useRef, useEffect, useState, useCallback } from 'react';
import { Map as MapIcon, Plus, Minus, Crosshair, Target, X, Save, Navigation, Download, FolderOpen, Trash2 } from 'lucide-react';

export default function MapView({ robotPose, mapData, mapInfo, lidarScan, navPath, navGoal, navStatus, onSetGoal, onCancelGoal, onSaveMap, onSetInitPose, onDownloadMap, apiBase, nav2Ready }) {
  const canvasRef = useRef(null);
  const [zoom, setZoom] = useState(60.0);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [animTime, setAnimTime] = useState(0);

  useEffect(() => {
    let animId;
    const update = (time) => {
      setAnimTime(time / 1000.0);
      animId = requestAnimationFrame(update);
    };
    animId = requestAnimationFrame(update);
    return () => cancelAnimationFrame(animId);
  }, []);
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

      // Tạo Offscreen Canvas để vẽ bản đồ thô trước
      const offCanvas = document.createElement('canvas');
      offCanvas.width = mWidth;
      offCanvas.height = mHeight;
      const offCtx = offCanvas.getContext('2d');
      const imgData = offCtx.createImageData(mWidth, mHeight);

      for (let y = 0; y < mHeight; y++) {
        for (let x = 0; x < mWidth; x++) {
          const mapIdx = x + y * mWidth;
          const val = mapData[mapIdx];
          
          // Vẽ từ dưới lên trên cho đúng hướng tọa độ ảnh dọc
          const offscreenY = mHeight - 1 - y;
          const idx = (x + offscreenY * mWidth) * 4;

          if (val === -1) {
            // Vùng chưa biết: Trong suốt để hiển thị nền lưới ma trận bên dưới
            imgData.data[idx] = 8;
            imgData.data[idx + 1] = 10;
            imgData.data[idx + 2] = 14;
            imgData.data[idx + 3] = 0; // Alpha = 0
          } else if (val === 0) {
            // Vùng trống: Xanh cyan mờ
            imgData.data[idx] = 0;
            imgData.data[idx + 1] = 240;
            imgData.data[idx + 2] = 255;
            imgData.data[idx + 3] = 12; // Alpha = 12/255 (~5%)
          } else if (val > 65) {
            // Tường vật cản: Xanh cyan rực rỡ
            imgData.data[idx] = 0;
            imgData.data[idx + 1] = 240;
            imgData.data[idx + 2] = 255;
            imgData.data[idx + 3] = 255;
          } else {
            // Vùng costmap trung gian: Xanh dương mờ
            imgData.data[idx] = 0;
            imgData.data[idx + 1] = 150;
            imgData.data[idx + 2] = 255;
            imgData.data[idx + 3] = 40; // Alpha = 40/255
          }
        }
      }
      offCtx.putImageData(imgData, 0, 0);

      ctx.save();
      // Bật chế độ làm mịn Bilinear chất lượng cao
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = 'high';

      // Thiết lập hiệu ứng phát sáng Neon phát quang cho các ô tường màu cyan
      ctx.shadowBlur = 15;
      ctx.shadowColor = '#00f0ff';

      // Dịch chuyển về góc trên bên trái của bản đồ trong hệ trục tọa độ Canvas Y-up
      ctx.translate(origin_x, origin_y + mHeight * resolution);
      ctx.scale(resolution, -resolution); // Đảo trục Y của ảnh để vẽ xuôi dòng
      ctx.drawImage(offCanvas, 0, 0);
      ctx.restore();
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

      // 1. Vẽ tia laser quét dạng Gradient nhạt và mờ dần ra xa
      lidarScan.forEach((pt) => {
        const grad = ctx.createLinearGradient(0, 0, pt.x, pt.y);
        grad.addColorStop(0, 'rgba(239, 68, 68, 0.12)'); // nhạt ở tâm robot
        grad.addColorStop(1, 'rgba(239, 68, 68, 0.01)'); // tắt hẳn ở điểm cuối
        
        ctx.strokeStyle = grad;
        ctx.lineWidth = 0.012;
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(pt.x, pt.y);
        ctx.stroke();
      });

      // 2. Vẽ các hạt va chạm LiDAR màu đỏ phát sáng rực rỡ (Red Glow Particles)
      ctx.save();
      ctx.shadowBlur = 8;
      ctx.shadowColor = 'rgb(239, 68, 68)';
      ctx.fillStyle = 'rgb(239, 68, 68)';
      lidarScan.forEach((pt) => {
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, 0.022, 0, 2 * Math.PI);
        ctx.fill();
      });
      ctx.restore();
      
      ctx.restore();
    }

    // --- Radar Sweeper & Pulse Wave (drawn around robot) ---
    // 1. Vòng sóng Pulse định vị lan tỏa và mờ dần (chu kỳ 2s)
    const pulseRadius = (animTime % 2.0) * 0.8; // bán kính từ 0 đến 0.8m
    const pulseAlpha = 1.0 - (animTime % 2.0) / 2.0; // mờ dần theo thời gian
    ctx.save();
    ctx.beginPath();
    ctx.arc(rx, ry, pulseRadius, 0, 2 * Math.PI);
    ctx.strokeStyle = `rgba(0, 240, 255, ${pulseAlpha * 0.4})`;
    ctx.lineWidth = 0.015;
    ctx.stroke();
    ctx.restore();

    // 2. Tia quét Radar xoay tròn 360 độ xung quanh robot
    const sweepAngle = animTime * 1.5; // tốc độ xoay radar
    ctx.save();
    ctx.translate(rx, ry);
    ctx.rotate(-sweepAngle);
    
    // Tạo hình quạt phát sáng mờ dần từ robot ra ngoài 1.2m
    const radarGrad = ctx.createRadialGradient(0, 0, 0, 0, 0, 1.2);
    radarGrad.addColorStop(0, 'rgba(0, 240, 255, 0.2)');
    radarGrad.addColorStop(1, 'rgba(0, 240, 255, 0.0)');
    ctx.fillStyle = radarGrad;
    
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.arc(0, 0, 1.2, 0, Math.PI / 4); // Góc quét 45 độ
    ctx.closePath();
    ctx.fill();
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
  }, [robotPose, mapData, mapInfo, lidarScan, navPath, navGoal, navStatus, draftGoal, placeMode, zoom, pan, animTime]);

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
