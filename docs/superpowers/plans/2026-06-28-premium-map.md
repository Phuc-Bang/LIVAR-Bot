# Premium Map Design Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nâng cấp cấu trúc vẽ đồ họa Canvas trong [MapView.jsx](file:///d:/AIoT/LIVAR-Bot/web/src/components/MapView.jsx) thành bản đồ phát sáng Cyberpunk Neon cao cấp với các luồng hoạt ảnh động mượt mà.

**Architecture:** Sử dụng trực tiếp ngữ cảnh vẽ 2D Canvas (`ctx`), tối ưu bằng Offscreen Canvas để làm mịn răng cưa bản đồ, thêm vòng lặp hoạt họa `requestAnimationFrame` chạy ở 60 FPS để điều khiển luồng hoạt ảnh cuộn chạy của đường đi và quạt quét radar.

**Tech Stack:** React 19, HTML5 Canvas 2D API, Lucide-React.

## Global Constraints
- Nền tảng hiển thị: Phải tương thích hoàn toàn với chế độ tối sâu (Zinc-900/950) của Web Dashboard hiện tại.
- Hiệu suất: Các vòng lặp hoạt ảnh `requestAnimationFrame` phải được tự động thu dọn (cleanup) khi Component bị hủy để tránh rò rỉ bộ nhớ.
- Tên tệp tin và đường dẫn: Sửa đổi trực tiếp [MapView.jsx](file:///d:/AIoT/LIVAR-Bot/web/src/components/MapView.jsx).

---

### Task 1: Vẽ phông nền lưới ma trận động (Dynamic Matrix Grid)

**Files:**
- Modify: [MapView.jsx](file:///d:/AIoT/LIVAR-Bot/web/src/components/MapView.jsx) (Phần vẽ background lưới)

**Interfaces:**
- Consumes: `zoom` và `pan` từ React State.
- Produces: Phông nền lưới tọa độ tự động co giãn và di chuyển.

- [ ] **Step 1: Khởi tạo biến lưu trữ hoạt ảnh và viết hàm vẽ nền lưới**
  
  Thay thế đoạn vẽ lưới phụ mặc định (khi chưa có bản đồ) bằng cấu trúc vẽ lưới ma trận bao phủ toàn bộ khung Canvas.
  Đoạn code vẽ lưới ma trận:
  ```javascript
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
  ```

- [ ] **Step 2: Chạy lệnh build để xác nhận không lỗi cú pháp**
  
  Run: `npm run build` ở thư mục `web/`
  Expected: Build thành công không có lỗi cú pháp.

- [ ] **Step 3: Commit**
  
  ```bash
  git add web/src/components/MapView.jsx
  git commit -m "style: add dynamic matrix grid background to map canvas"
  ```

---

### Task 2: Làm mịn bản đồ lưới và vẽ tường phát sáng (Offscreen Smooth & Neon Wall)

**Files:**
- Modify: [MapView.jsx](file:///d:/AIoT/LIVAR-Bot/web/src/components/MapView.jsx) (Hàm vẽ Occupancy Grid mapData)

**Interfaces:**
- Consumes: `mapData`, `mapInfo` chứa ma trận bản đồ SLAM.
- Produces: Hình ảnh bản đồ tường được bo mịn và viền phát sáng neon.

- [ ] **Step 1: Tạo và vẽ lên Offscreen Canvas để lọc mịn bilinear**
  
  Sử dụng một Canvas phụ lưu trữ đệm để vẽ bản đồ lưới thô trước, sau đó co giãn đè lên main canvas với chế độ làm mịn.
  Đoạn code triển khai:
  ```javascript
  if (mapData && mapInfo && mapData.length > 0) {
    const { resolution, width: mWidth, height: mHeight, origin_x, origin_y } = mapInfo;

    // Tạo Canvas phụ để lọc mịn
    const offCanvas = document.createElement('canvas');
    offCanvas.width = mWidth;
    offCanvas.height = mHeight;
    const offCtx = offCanvas.getContext('2d');
    const imgData = offCtx.createImageData(mWidth, mHeight);

    for (let i = 0; i < mapData.length; i++) {
      const val = mapData[i];
      const idx = i * 4;
      if (val === -1) {
        // Vùng chưa biết: Tối màu
        imgData.data[idx] = 4;     // R
        imgData.data[idx+1] = 6;   // G
        imgData.data[idx+2] = 10;  // B
        imgData.data[idx+3] = 250; // A
      } else if (val === 0) {
        // Vùng trống: Xanh đen mờ
        imgData.data[idx] = 0;
        imgData.data[idx+1] = 40;
        imgData.data[idx+2] = 60;
        imgData.data[idx+3] = 60;
      } else if (val > 65) {
        // Vùng vật cản/tường: Neon Cyan sáng
        imgData.data[idx] = 0;
        imgData.data[idx+1] = 240;
        imgData.data[idx+2] = 255;
        imgData.data[idx+3] = 255;
      } else {
        imgData.data[idx] = 0;
        imgData.data[idx+1] = 150;
        imgData.data[idx+2] = 180;
        imgData.data[idx+3] = 100;
      }
    }
    offCtx.putImageData(imgData, 0, 0);

    ctx.save();
    // Bật làm mịn Bilinear
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    
    // Đổ bóng phát sáng Neon cho tường
    ctx.shadowBlur = 12;
    ctx.shadowColor = '#00f0ff';
    
    ctx.translate(origin_x, origin_y);
    ctx.scale(resolution, resolution);
    ctx.drawImage(offCanvas, 0, 0);
    ctx.restore();
  }
  ```

- [ ] **Step 2: Chạy lệnh build để kiểm tra**
  
  Run: `npm run build` ở thư mục `web/`
  Expected: Build thành công.

- [ ] **Step 3: Commit**
  
  ```bash
  git add web/src/components/MapView.jsx
  git commit -m "feat: add offscreen map smoothing and neon wall glows"
  ```

---

### Task 3: Tích hợp sóng quét Radar và hoạt ảnh quét 360 độ (Radar Sweeper & Pulse)

**Files:**
- Modify: [MapView.jsx](file:///d:/AIoT/LIVAR-Bot/web/src/components/MapView.jsx) (Khởi tạo vòng lặp hoạt ảnh bằng requestAnimationFrame và vẽ radar)

**Interfaces:**
- Consumes: Vị trí Robot `robotPose`.
- Produces: Hoạt ảnh radar xoay tròn và vòng sóng định vị phát ra liên tục.

- [ ] **Step 1: Tạo React state lưu góc quay và hiệu ứng sóng**
  
  Khởi tạo biến `animationTime` thay đổi liên tục bằng `requestAnimationFrame`.
  ```javascript
  const [animTime, setAnimTime] = useState(0);
  
  useEffect(() => {
    let animId;
    const update = (time) => {
      setAnimTime(time / 1000.0); // Giây
      animId = requestAnimationFrame(update);
    };
    animId = requestAnimationFrame(update);
    return () => cancelAnimationFrame(animId);
  }, []);
  ```

- [ ] **Step 2: Vẽ sóng xung phát ra từ tâm Robot và quạt quét radar xoay**
  
  Thêm đoạn mã vẽ tại vị trí robot:
  ```javascript
  // Vẽ vòng sóng xung định vị (Pulse Wave)
  const pulseRadius = (animTime % 2.0) * 0.8; // Bán kính tăng từ 0 đến 0.8m
  const pulseAlpha = 1.0 - (animTime % 2.0) / 2.0; // Mờ dần
  ctx.beginPath();
  ctx.arc(rx, ry, pulseRadius, 0, 2 * Math.PI);
  ctx.strokeStyle = `rgba(0, 240, 255, ${pulseAlpha * 0.4})`;
  ctx.lineWidth = 0.015;
  ctx.stroke();

  // Vẽ quạt quét radar xoay 360 độ xung quanh robot
  const sweepAngle = animTime * 2.0; // Tốc độ xoay
  ctx.save();
  ctx.translate(rx, ry);
  ctx.rotate(-sweepAngle);
  
  // Vẽ hình quạt gradient mờ dần
  const radarGrad = ctx.createRadialGradient(0, 0, 0, 0, 0, 1.2);
  radarGrad.addColorStop(0, 'rgba(0, 240, 255, 0.25)');
  radarGrad.addColorStop(1, 'rgba(0, 240, 255, 0.0)');
  ctx.fillStyle = radarGrad;
  
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.arc(0, 0, 1.2, 0, Math.PI / 4); // Góc quét 45 độ
  ctx.closePath();
  ctx.fill();
  ctx.restore();
  ```

- [ ] **Step 3: Build và xác nhận hoạt động**
  
  Run: `npm run build`
  Expected: Hoạt động bình thường.

- [ ] **Step 4: Commit**
  
  ```bash
  git add web/src/components/MapView.jsx
  git commit -m "feat: add rotating radar sweep and active telemetry pulse wave"
  ```

---

### Task 4: Làm đường đi chuyển động cuộn chảy và hiệu ứng phát sáng LiDAR

**Files:**
- Modify: [MapView.jsx](file:///d:/AIoT/LIVAR-Bot/web/src/components/MapView.jsx) (Đoạn vẽ navPath và lidarScan)

**Interfaces:**
- Consumes: Dữ liệu tọa độ mảng `navPath` và `lidarScan`.
- Produces: Đường đi nhấp nháy chuyển động và hạt bụi laser đỏ phát sáng.

- [ ] **Step 1: Sửa đổi cách vẽ đường dẫn lộ trình thành Flowing Path**
  
  ```javascript
  if (navPath && navPath.length > 1) {
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(navPath[0].x, navPath[0].y);
    for (let i = 1; i < navPath.length; i++) {
      ctx.lineTo(navPath[i].x, navPath[i].y);
    }
    
    // Nền đường mờ phát sáng
    ctx.strokeStyle = 'rgba(245, 158, 11, 0.15)';
    ctx.lineWidth = 0.05;
    ctx.stroke();

    // Nét chính chạy trượt
    ctx.strokeStyle = 'rgb(245, 158, 11)';
    ctx.lineWidth = 0.02;
    ctx.setLineDash([0.15, 0.10]); // Vẽ nét đứt theo m
    ctx.lineDashOffset = -animTime * 0.2; // Trượt chạy ngược về phía trước
    ctx.lineJoin = 'round';
    ctx.stroke();
    ctx.restore();
  }
  ```

- [ ] **Step 2: Vẽ các hạt phát sáng LiDAR và tia quét gradient đỏ**
  
  ```javascript
  if (lidarScan && lidarScan.length > 0) {
    ctx.save();
    ctx.translate(rx, ry);
    ctx.rotate(-rtheta);

    // Vẽ tia laser mờ dần
    lidarScan.forEach((pt) => {
      const grad = ctx.createLinearGradient(0, 0, pt.x, pt.y);
      grad.addColorStop(0, 'rgba(239, 68, 68, 0.12)');
      grad.addColorStop(1, 'rgba(239, 68, 68, 0.01)');
      ctx.strokeStyle = grad;
      ctx.lineWidth = 0.012;
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(pt.x, pt.y);
      ctx.stroke();
    });

    // Vẽ hạt va chạm đỏ phát sáng
    ctx.shadowBlur = 8;
    ctx.shadowColor = 'rgb(239, 68, 68)';
    ctx.fillStyle = 'rgb(239, 68, 68)';
    lidarScan.forEach((pt) => {
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 0.022, 0, 2 * Math.PI);
      ctx.fill();
    });
    ctx.restore();
  }
  ```

- [ ] **Step 3: Chạy thử toàn bộ giao diện bằng Vite để nghiệm thu**
  
  Run: `npm run dev` trên laptop và mở trình duyệt để kiểm tra chuyển động và ánh sáng.

- [ ] **Step 4: Commit và kết thúc**
  
  ```bash
  git add web/src/components/MapView.jsx
  git commit -m "feat: implement premium flowing path animation and lidar particle glows"
  ```
