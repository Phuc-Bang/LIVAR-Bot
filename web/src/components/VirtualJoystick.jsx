import { useRef, useState, useEffect } from 'react';
import { Gamepad2 } from 'lucide-react';

export default function VirtualJoystick({ onMove }) {
  const containerRef = useRef(null);
  const stickRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [stickPos, setStickPos] = useState({ x: 0, y: 0 });

  const maxDist = 60; // Max drag radius in pixels

  const handleStart = (e) => {
    setDragging(true);
  };

  useEffect(() => {
    const handleMove = (e) => {
      if (!dragging || !containerRef.current) return;
      
      const rect = containerRef.current.getBoundingClientRect();
      const centerX = rect.left + rect.width / 2;
      const centerY = rect.top + rect.height / 2;
      
      let clientX, clientY;
      if (e.touches) {
        clientX = e.touches[0].clientX;
        clientY = e.touches[0].clientY;
      } else {
        clientX = e.clientX;
        clientY = e.clientY;
      }
      
      let dx = clientX - centerX;
      let dy = clientY - centerY;
      
      const distance = Math.sqrt(dx * dx + dy * dy);
      if (distance > maxDist) {
        dx = (dx / distance) * maxDist;
        dy = (dy / distance) * maxDist;
      }
      
      setStickPos({ x: dx, y: dy });
      
      // Map to ROS2 cmd_vel
      // Drag up -> +linear.x, Drag left -> +angular.z
      const linear = -(dy / maxDist) * 0.2; // Max speed: 0.2 m/s
      const angular = -(dx / maxDist) * 1.0; // Max turn: 1.0 rad/s
      
      onMove(linear, angular);
    };

    const handleEnd = () => {
      if (dragging) {
        setDragging(false);
        setStickPos({ x: 0, y: 0 });
        onMove(0.0, 0.0); // Stop robot
      }
    };

    window.addEventListener('mousemove', handleMove);
    window.addEventListener('mouseup', handleEnd);
    window.addEventListener('touchmove', handleMove, { passive: false });
    window.addEventListener('touchend', handleEnd);

    return () => {
      window.removeEventListener('mousemove', handleMove);
      window.removeEventListener('mouseup', handleEnd);
      window.removeEventListener('touchmove', handleMove);
      window.removeEventListener('touchend', handleEnd);
    };
  }, [dragging, onMove]);

  return (
    <div className="bento-card col-4">
      <div className="card-header">
        <div className="card-title">
          <Gamepad2 size={18} strokeWidth={2} aria-hidden="true" /> Điều khiển Thủ công
        </div>
        <div className="card-subtitle">VIRTUAL JOYSTICK</div>
      </div>
      
      <div className="joystick-wrapper">
        <div 
          ref={containerRef} 
          className="joystick-zone"
          onMouseDown={handleStart}
          onTouchStart={handleStart}
        >
          <div className="joystick-base"></div>
          <div 
            ref={stickRef}
            className="joystick-stick"
            style={{
              transform: `translate(${stickPos.x}px, ${stickPos.y}px)`,
              left: 'calc(50% - 25px)',
              top: 'calc(50% - 25px)',
            }}
          ></div>
        </div>
      </div>
    </div>
  );
}
