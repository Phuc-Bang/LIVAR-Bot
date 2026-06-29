# 📄 Thiết kế Nâng Cấp Giao Diện Bản Đồ 2D SLAM Cao Cấp (Cyberpunk Neon)

Dự án nâng cấp này tập trung cải tạo bộ kết xuất Canvas trong [MapView.jsx](file:///d:/AIoT/LIVAR-Bot/web/src/components/MapView.jsx) để chuyển đổi từ một bản đồ lưới thô răng cưa thành một bản đồ hiển thị công nghệ cao, trực quan sinh động và phát sáng lộng lẫy (Premium Cyberpunk Neon).

---

## 🎨 Chi Tiết Kế Hoạch Nâng Cấp Thần Thái Bản Đồ

### 1. Nền lưới Ma Trận Di Động (Dynamic Matrix Grid)
- **Thiết kế:** Một mạng lưới các ô vuông xanh cyan cực mờ ảo làm phông nền phía sau bản đồ. Lưới này tự động co giãn và di chuyển mượt mà khi người dùng thực hiện thao tác Phóng to/Thu nhỏ (Zoom) hoặc Di chuyển bản đồ (Pan).
- **Mã nguồn:** Tính toán vị trí các đường lưới dựa trên góc và phạm vi `zoom`/`pan` hiện tại.

### 2. Làm Mịn Bản Đồ Lưới (Offscreen Map Smoothing)
- **Thiết kế:** Thay vì vẽ trực tiếp từng pixel lưới bản đồ gây răng cưa thô ráp, dữ liệu Occupancy Grid sẽ được vẽ nháp lên một **Offscreen Canvas (Canvas ẩn)** có kích thước đúng bằng lưới bản đồ thật, sau đó được vẽ đè lên Canvas chính với tính năng `imageSmoothingEnabled` được bật.
- **Màu sắc:** 
  - Vùng chưa biết: Tối sâu (`#04060a`)
  - Vùng trống đã quét: Xanh đen mờ (`rgba(0, 240, 255, 0.05)`)
  - Vùng tường vật cản: Sáng lấp lánh (`#00f0ff` kết hợp phát bóng)

### 3. Đường Tường Phát Sáng (Glowing Wall Contours)
- **Thiết kế:** Các ô lưới có giá trị vật cản (`&gt; 65`) sẽ được vẽ kèm hiệu ứng phát bóng (Drop Shadow Glow).
- **Thuộc tính đồ họa:**
  ```javascript
  ctx.shadowBlur = 16;
  ctx.shadowColor = '#00f0ff';
  ```

### 4. Sóng Quét Radar & Vòng Tròn Pulse Động (Radar Sweeper & Pulse)
- **Thiết kế:** 
  - Một tia quét radar dạng quạt xoay tròn 360 độ liên tục quanh Robot.
  - Vòng tròn sóng âm (Pulse Wave) tỏa ra từ Robot chu kỳ 2 giây để biểu thị định vị hoạt động.
- **Mã nguồn:** Sử dụng luồng hoạt ảnh `requestAnimationFrame` để cập nhật góc quét liên tục tại tần số 60 FPS.

### 5. Đường Lộ Trình Cuộn Chảy (Flowing Path Animation)
- **Thiết kế:** Đường chỉ dẫn kế hoạch di chuyển Nav2 (`/plan`) sẽ được vẽ bằng nét đứt phát sáng màu vàng hổ phách (Amber), các đoạn đứt tự động trượt chạy dọc theo hướng đi của Robot.
- **Thuộc tính đồ họa:**
  ```javascript
  ctx.setLineDash([8, 4]);
  ctx.lineDashOffset = -offset; // offset tăng liên tục theo thời gian
  ```

### 6. Hạt Sáng LiDAR Phát Quang (Glowing LiDAR Particles)
- **Thiết kế:** Các điểm va chạm vật lý của LiDAR được vẽ thành các đốm tròn màu đỏ rực rỡ pha cam với bóng mờ phát sáng bao quanh, các tia quét LiDAR từ robot tới điểm va chạm sử dụng hiệu ứng màu chuyển tiếp Gradient mờ dần.

---

## 🛠️ Kế Hoạch Xác Minh (Verification Plan)

### Kiểm Thử Thủ Công:
1. Chạy frontend dev trên laptop: `npm run dev` (truy cập `http://localhost:3000`).
2. Chạy mock backend trên laptop: `python src/livar_bot/livar_bot/web_node.py` để kiểm tra các hoạt ảnh lưới, tia laser LiDAR và đường đi chuyển động xem có mượt mà ở 60 FPS không.
3. Kiểm tra các thao tác Pan/Zoom xem bản vẽ nền lưới có co giãn chính xác không.
4. Bật robot thật trên Pi để kiểm chứng độ khớp của các nét tường phát sáng so với hình ảnh thực tế.
