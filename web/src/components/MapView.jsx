import React, { useRef, useEffect, useState } from 'react';

export default function MapView({ robotPose, mapData, mapInfo, lidarScan }) {
  const canvasRef = useRef(null);
  const [zoom, setZoom] = useState(1.0);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isDrag, setIsDrag] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });

  // Map coordinates to canvas coordinates helper
  const worldToMap = (wx, wy, info) => {
    if (!info) return { x: 0, y: 0 };
    const mx = Math.floor((wx - info.origin_x) / info.resolution);
    const my = Math.floor((wy - info.origin_y) / info.resolution);
    // In ROS, y-axis goes up, but in HTML Canvas, y-axis goes down
    return { x: mx, y: info.height - my };
  };

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    // Set canvas resolution to match bounding box for sharpness
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    canvas.width = rect.width * dpr;
    canvas.height = rect.height * dpr;
    ctx.scale(dpr, dpr);

    const width = rect.width;
    const height = rect.height;

    // Clear background
    ctx.fillStyle = '#0b0b0d'; // deep zinc-950
    ctx.fillRect(0, 0, width, height);

    ctx.save();
    // Apply pan and zoom
    ctx.translate(width / 2 + pan.x, height / 2 + pan.y);
    ctx.scale(zoom, zoom);

    // If mapData is present, draw occupancy grid
    if (mapData && mapInfo && mapData.length > 0) {
      const { resolution, width: mWidth, height: mHeight, origin_x, origin_y } = mapInfo;
      
      // We will render map grid cells. To optimize, we can draw a temporary offscreen canvas,
      // but for standard occupancy grid (e.g. 100x100), raw canvas pixel filling is fine.
      const cellWidth = resolution;
      const cellHeight = resolution;
      
      // Calculate start and end indices of map coordinates relative to origin
      // origin_x/y is the bottom-left of the map in meters
      ctx.save();
      // Translate to map origin in world coordinates
      ctx.translate(origin_x, origin_y);
      
      for (let y = 0; y < mHeight; y++) {
        for (let x = 0; x < mWidth; x++) {
          const idx = x + y * mWidth;
          const val = mapData[idx];
          
          if (val === -1) {
            // Unknown
            ctx.fillStyle = 'rgba(24, 24, 27, 0.5)'; // zinc-900
          } else if (val === 0) {
            // Free space
            ctx.fillStyle = 'rgba(255, 255, 255, 0.05)'; // Light translucent white
          } else if (val > 50) {
            // Obstacle
            ctx.fillStyle = '#27272a'; // zinc-800
          } else {
            // Semi-obstacle
            ctx.fillStyle = '#18181b';
          }
          
          // Draw map cell. y is inverted in canvas compared to ROS
          ctx.fillRect(x * resolution, y * resolution, resolution * 1.05, resolution * 1.05);
        }
      }
      ctx.restore();
    } else {
      // Draw grid placeholder if no map data
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.02)';
      ctx.lineWidth = 1;
      const gridSize = 30;
      for (let x = -300; x < 300; x += gridSize) {
        ctx.beginPath();
        ctx.moveTo(x, -300);
        ctx.lineTo(x, 300);
        ctx.stroke();
      }
      for (let y = -300; y < 300; y += gridSize) {
        ctx.beginPath();
        ctx.moveTo(-300, y);
        ctx.lineTo(300, y);
        ctx.stroke();
      }
    }

    // Draw robot pose
    const rx = robotPose.x;
    const ry = robotPose.y;
    const rtheta = robotPose.theta; // in radians

    ctx.save();
    ctx.translate(rx, ry);
    ctx.rotate(rtheta);

    // Draw LiDAR rays
    if (lidarScan && lidarScan.length > 0) {
      ctx.strokeStyle = 'rgba(239, 68, 68, 0.2)'; // semi-translucent coral/red
      ctx.lineWidth = 0.02;
      lidarScan.forEach((pt) => {
        ctx.beginPath();
        ctx.moveTo(0, 0);
        ctx.lineTo(pt.x, pt.y);
        ctx.stroke();
        
        // Draw obstacle point
        ctx.fillStyle = '#ef4444';
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, 0.04, 0, 2 * Math.PI);
        ctx.fill();
      });
    }

    // Draw robot footprint / chassis (0.3m diameter)
    ctx.fillStyle = 'rgba(16, 185, 129, 0.2)'; // Emerald translucent
    ctx.strokeStyle = '#10b981'; // Emerald solid
    ctx.lineWidth = 0.03;
    
    ctx.beginPath();
    ctx.arc(0, 0, 0.15, 0, 2 * Math.PI);
    ctx.fill();
    ctx.stroke();

    // Draw robot direction arrow/triangle
    ctx.fillStyle = '#10b981';
    ctx.beginPath();
    ctx.moveTo(0.12, 0);
    ctx.lineTo(-0.08, 0.07);
    ctx.lineTo(-0.04, 0);
    ctx.lineTo(-0.08, -0.07);
    ctx.closePath();
    ctx.fill();

    ctx.restore(); // restore from robot translation/rotation

    ctx.restore(); // restore from translate(center) / pan & zoom
  }, [robotPose, mapData, mapInfo, lidarScan, zoom, pan]);

  const handleMouseDown = (e) => {
    setIsDrag(true);
    setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
  };

  const handleMouseMove = (e) => {
    if (!isDrag) return;
    setPan({
      x: e.clientX - dragStart.x,
      y: e.clientY - dragStart.y
    });
  };

  const handleMouseUp = () => {
    setIsDrag(false);
  };

  const handleZoom = (factor) => {
    setZoom((prev) => Math.max(0.2, Math.min(5.0, prev * factor)));
  };

  const handleReset = () => {
    setZoom(30.0); // Reset scale (e.g. 1m = 30px)
    setPan({ x: 0, y: 0 });
  };

  // Set initial zoom to appropriate scale on mount
  useEffect(() => {
    setZoom(60.0); // 1 meter = 60 pixels
  }, []);

  return (
    <div className="bento-card col-8">
      <div className="card-header">
        <div className="card-title">
          <span>🗺️</span> Bản đồ SLAM & LiDAR
        </div>
        <div className="card-subtitle">REAL-TIME MAP</div>
      </div>
      
      <div className="map-canvas-container">
        <canvas 
          ref={canvasRef} 
          className="map-canvas"
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onMouseLeave={handleMouseUp}
        />
        
        <div className="map-controls">
          <button className="map-btn" onClick={() => handleZoom(1.2)}>➕</button>
          <button className="map-btn" onClick={() => handleZoom(0.8)}>➖</button>
          <button className="map-btn" onClick={handleReset}>🔄</button>
        </div>
      </div>
    </div>
  );
}
