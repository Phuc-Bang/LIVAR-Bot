#include "imu.h"
#include "config.h"

// Biến toàn cục xác định cảm biến MPU-6050 có phản hồi I2C hay không
bool g_imu_found = false;

// Hàm phụ ghi dữ liệu vào thanh ghi của MPU-6050 qua bus I2C
static void mpuWrite(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg); Wire.write(val);
  Wire.endTransmission();
}

// Khởi tạo IMU MPU-6050 dạng non-blocking
void setupIMU() {
  Wire.begin(I2C_SDA, I2C_SCL);
  Wire.setTimeOut(50); // Đặt timeout 50ms để ngăn Wire.endTransmission treo cứng chip
  
  // Gửi gói kiểm tra xem có thiết bị phản hồi tại địa chỉ 0x68 không
  Wire.beginTransmission(MPU_ADDR);
  if (Wire.endTransmission() == 0) {
    g_imu_found = true;
    mpuWrite(0x6B, 0x00);  // PWR_MGMT_1: Wake up (đánh thức cảm biến)
    mpuWrite(0x1B, 0x00);  // GYRO_CONFIG: Thiết lập dải đo Gyro ±250 °/s
    mpuWrite(0x1C, 0x00);  // ACCEL_CONFIG: Thiết lập dải đo Accel ±2g
    Serial0.println("[IMU] MPU-6050 da duoc phat hien va khoi tao thanh cong!");
  } else {
    g_imu_found = false;
    Serial0.println("[IMU] KHONG phat hien thay cam bien MPU-6050 tai dia chi 0x68! Bo qua IMU.");
  }
}

// Đọc gia tốc (m/s²) và tốc độ góc (rad/s)
// Tránh nghẽn I2C nếu cảm biến đột ngột bị lỏng hoặc đứt dây trong lúc chạy
void readIMU(float& ax, float& ay, float& az, float& gx, float& gy, float& gz) {
  if (!g_imu_found) {
    // Trả về 0 nếu không có cảm biến vật lý
    ax = ay = az = gx = gy = gz = 0.0f;
    return;
  }
  
  // Chỉ định đọc bắt đầu từ thanh ghi ACCEL_XOUT_H (0x3B)
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) {
    // Bỏ qua nếu mất kết nối bus giữa chừng
    ax = ay = az = gx = gy = gz = 0.0f;
    return;
  }
  
  // Yêu cầu nhận 14 byte dữ liệu thô (6 byte Accel, 2 byte Temp, 6 byte Gyro)
  if (Wire.requestFrom((int)MPU_ADDR, 14, (int)true) != 14) {
    ax = ay = az = gx = gy = gz = 0.0f;
    return;
  }
  
  int16_t raw_ax = (Wire.read() << 8) | Wire.read();
  int16_t raw_ay = (Wire.read() << 8) | Wire.read();
  int16_t raw_az = (Wire.read() << 8) | Wire.read();
  Wire.read(); Wire.read();  // bỏ qua dữ liệu nhiệt độ (temperature)
  int16_t raw_gx = (Wire.read() << 8) | Wire.read();
  int16_t raw_gy = (Wire.read() << 8) | Wire.read();
  int16_t raw_gz = (Wire.read() << 8) | Wire.read();

  // Hằng số đổi dữ liệu thô sang đơn vị vật lý SI chuẩn ROS
  const float A = 9.80665f / 16384.0f;         // ±2g -> m/s² (gia tốc trọng trường)
  const float G = (M_PI / 180.0f) / 131.0f;    // ±250°/s -> rad/s (radian trên giây)
  ax = raw_ax * A; ay = raw_ay * A; az = raw_az * A;
  gx = raw_gx * G; gy = raw_gy * G; gz = raw_gz * G;
}
