/**
 * LIVAR-Bot — ESP32 micro-ROS Base Controller
 * ============================================
 * Vai trò (theo kiến trúc oomwoo sw-base-controller): ESP32 là base controller
 * điều khiển động cơ + đọc IMU, giao tiếp Pi qua micro-ROS (USB serial). Pi lo
 * LiDAR/SLAM/Nav2. Node này:
 *
 *   - Subscribe  /cmd_vel  (geometry_msgs/Twist) → tính tốc độ 2 bánh → PWM L298N.
 *   - Publish    /odom     (nav_msgs/Odometry)   → ước lượng từ cmd (covariance CAO
 *                                                   vì motor TT KHÔNG có encoder).
 *   - Publish    /imu/data (sensor_msgs/Imu)     → MPU-6050 qua I2C.
 *
 * EKF (robot_localization) bên Pi fuse /odom + /imu/data → /odometry/filtered.
 *
 * L298N chỉ có 2 kênh → 4 motor đấu trái(trước+sau)‖ kênh A, phải(trước+sau)‖ kênh B.
 * Điều khiển vi sai (differential drive) như motor_node.py / motor_odom_node.py.
 *
 * ⚠️ Chỉnh CHÂN GPIO + thông số robot ở khối CONFIG bên dưới cho khớp đấu nối thật.
 */

#include <Arduino.h>
#include <Wire.h>
#include <math.h>

#if __has_include(<micro_ros_platformio.h>)
#include <micro_ros_platformio.h>
#define USE_MICRO_ROS_PLATFORMIO
#else
#include <micro_ros_arduino.h>
#endif
#include <rcl/rcl.h>
#include <rclc/rclc.h>
#include <rclc/executor.h>

#include <geometry_msgs/msg/twist.h>
#include <nav_msgs/msg/odometry.h>
#include <sensor_msgs/msg/imu.h>
#include <micro_ros_utilities/string_utilities.h>

// ============================ CONFIG ============================
#if defined(CONFIG_IDF_TARGET_ESP32S3)
// --- Chân L298N cho ESP32-S3 (Tránh các chân Flash/PSRAM 26-37 của N16R8) ---
static const int L_EN  = 4;   // ENA — PWM kênh trái
static const int L_IN1 = 5;   // IN1
static const int L_IN2 = 6;   // IN2
static const int R_EN  = 7;   // ENB — PWM kênh phải
static const int R_IN3 = 15;  // IN3
static const int R_IN4 = 16;  // IN4

// --- I2C MPU-6050 cho ESP32-S3 ---
static const int I2C_SDA = 17;
static const int I2C_SCL = 18;
#else
// --- Chân L298N cho ESP32 WROOM chuẩn ---
static const int L_EN  = 25;  // ENA — PWM kênh trái
static const int L_IN1 = 26;  // IN1
static const int L_IN2 = 27;  // IN2
static const int R_EN  = 33;  // ENB — PWM kênh phải
static const int R_IN3 = 14;  // IN3
static const int R_IN4 = 12;  // IN4

// --- I2C MPU-6050 cho ESP32 WROOM chuẩn ---
static const int I2C_SDA = 21;
static const int I2C_SCL = 22;
#endif

static const uint8_t MPU_ADDR = 0x68;

// --- Thông số robot (khớp motor_node.py) ---
static const float WHEEL_BASE = 0.14f;   // m — khoảng cách 2 bánh
static const float MAX_SPEED  = 0.30f;   // m/s — vận tốc ứng với PWM 100%

// --- PWM (LEDC) ---
static const int PWM_FREQ = 20000;       // 20 kHz (ngoài dải nghe được)
static const int PWM_RES  = 8;           // 8-bit → 0..255
static const int PWM_CH_L = 0;
static const int PWM_CH_R = 1;

// --- Tần suất publish ---
static const float ODOM_RATE = 20.0f;    // Hz

// --- Watchdog cmd_vel: mất kết nối agent/Pi → tự dừng motor ---
static const uint32_t CMD_VEL_TIMEOUT_MS = 500;
// ===============================================================

// micro-ROS entities
rclc_support_t support;
rcl_allocator_t allocator;
rcl_node_t node;
rclc_executor_t executor;

rcl_subscription_t cmd_vel_sub;
rcl_publisher_t odom_pub;
rcl_publisher_t imu_pub;

geometry_msgs__msg__Twist cmd_vel_msg;
nav_msgs__msg__Odometry odom_msg;
sensor_msgs__msg__Imu imu_msg;

rcl_timer_t timer;

// Trạng thái điều khiển + odom
volatile float g_v = 0.0f;   // vận tốc tuyến tính lệnh (m/s)
volatile float g_w = 0.0f;   // vận tốc góc lệnh (rad/s)
volatile uint32_t g_last_cmd_ms = 0;  // mốc thời gian nhận /cmd_vel gần nhất
float g_x = 0.0f, g_y = 0.0f, g_theta = 0.0f;
uint32_t g_last_us = 0;

#define RCCHECK(fn) { rcl_ret_t rc = (fn); if (rc != RCL_RET_OK) { return false; } }
#define RCSOFT(fn)  { (void)(fn); }

// ----------------------- Motor / L298N -----------------------
void setupMotors() {
  pinMode(L_IN1, OUTPUT); pinMode(L_IN2, OUTPUT);
  pinMode(R_IN3, OUTPUT); pinMode(R_IN4, OUTPUT);
  ledcSetup(PWM_CH_L, PWM_FREQ, PWM_RES); ledcAttachPin(L_EN, PWM_CH_L);
  ledcSetup(PWM_CH_R, PWM_FREQ, PWM_RES); ledcAttachPin(R_EN, PWM_CH_R);
}

// speed ∈ [-1, 1]
void writeMotor(int in_a, int in_b, int pwm_ch, float speed) {
  bool fwd = speed >= 0.0f;
  digitalWrite(in_a, fwd ? HIGH : LOW);
  digitalWrite(in_b, fwd ? LOW  : HIGH);
  int duty = (int)(fabsf(speed) * 255.0f);
  if (duty > 255) duty = 255;
  ledcWrite(pwm_ch, duty);
}

void applyCmd(float v, float w) {
  // Differential drive (khớp motor_node.py)
  float v_left  = v - (w * WHEEL_BASE / 2.0f);
  float v_right = v + (w * WHEEL_BASE / 2.0f);
  float pwm_left  = v_left  / MAX_SPEED;   // -1..1
  float pwm_right = v_right / MAX_SPEED;
  pwm_left  = constrain(pwm_left,  -1.0f, 1.0f);
  pwm_right = constrain(pwm_right, -1.0f, 1.0f);
  writeMotor(L_IN1, L_IN2, PWM_CH_L, pwm_left);
  writeMotor(R_IN3, R_IN4, PWM_CH_R, pwm_right);
}

// ----------------------- MPU-6050 -----------------------
void mpuWrite(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg); Wire.write(val);
  Wire.endTransmission();
}

void setupIMU() {
  Wire.begin(I2C_SDA, I2C_SCL);
  mpuWrite(0x6B, 0x00);  // PWR_MGMT_1: wake up
  mpuWrite(0x1B, 0x00);  // GYRO_CONFIG: ±250 °/s
  mpuWrite(0x1C, 0x00);  // ACCEL_CONFIG: ±2g
}

// Đọc accel (m/s²) + gyro (rad/s)
void readIMU(float& ax, float& ay, float& az, float& gx, float& gy, float& gz) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x3B);
  Wire.endTransmission(false);
  Wire.requestFrom((int)MPU_ADDR, 14, (int)true);
  int16_t raw_ax = (Wire.read() << 8) | Wire.read();
  int16_t raw_ay = (Wire.read() << 8) | Wire.read();
  int16_t raw_az = (Wire.read() << 8) | Wire.read();
  Wire.read(); Wire.read();  // bỏ qua temperature
  int16_t raw_gx = (Wire.read() << 8) | Wire.read();
  int16_t raw_gy = (Wire.read() << 8) | Wire.read();
  int16_t raw_gz = (Wire.read() << 8) | Wire.read();

  const float A = 9.80665f / 16384.0f;         // ±2g → m/s²
  const float G = (M_PI / 180.0f) / 131.0f;    // ±250°/s → rad/s
  ax = raw_ax * A; ay = raw_ay * A; az = raw_az * A;
  gx = raw_gx * G; gy = raw_gy * G; gz = raw_gz * G;
}

// ----------------------- Odometry -----------------------
void setQuatFromYaw(float yaw, double& qz, double& qw) {
  qz = sin(yaw * 0.5);
  qw = cos(yaw * 0.5);
}

// ----------------------- Callbacks -----------------------
void cmdVelCallback(const void* msgin) {
  const geometry_msgs__msg__Twist* m = (const geometry_msgs__msg__Twist*)msgin;
  g_v = m->linear.x;
  g_w = m->angular.z;
  g_last_cmd_ms = millis();
  applyCmd(g_v, g_w);
}

void timerCallback(rcl_timer_t* timer, int64_t) {
  if (timer == NULL) return;

  // Watchdog: quá lâu không có /cmd_vel mới (agent/Pi chết, cáp rớt...) → dừng cứng.
  // Không chờ safety_node vì chuỗi ROS đã đứt, ESP32 phải tự bảo vệ.
  if (millis() - g_last_cmd_ms > CMD_VEL_TIMEOUT_MS) {
    g_v = 0.0f;
    g_w = 0.0f;
    applyCmd(0.0f, 0.0f);
  }

  uint32_t now_us = micros();
  float dt = (now_us - g_last_us) / 1e6f;
  g_last_us = now_us;
  if (dt <= 0.0f || dt > 0.5f) return;  // bỏ qua bước bất thường

  // 1. Tích phân odom từ vận tốc lệnh (không encoder → covariance cao)
  float v = g_v, w = g_w;
  g_x += v * cos(g_theta) * dt;
  g_y += v * sin(g_theta) * dt;
  g_theta += w * dt;

  int64_t stamp_ns = rmw_uros_epoch_nanos();

  // 2. Publish /odom
  odom_msg.header.stamp.sec = (int32_t)(stamp_ns / 1000000000LL);
  odom_msg.header.stamp.nanosec = (uint32_t)(stamp_ns % 1000000000LL);
  odom_msg.pose.pose.position.x = g_x;
  odom_msg.pose.pose.position.y = g_y;
  double qz, qw; setQuatFromYaw(g_theta, qz, qw);
  odom_msg.pose.pose.orientation.z = qz;
  odom_msg.pose.pose.orientation.w = qw;
  odom_msg.twist.twist.linear.x = v;
  odom_msg.twist.twist.angular.z = w;
  // Covariance cao (EKF sẽ tin IMU + LiDAR hơn) — khớp motor_odom_node.py
  odom_msg.pose.covariance[0]  = 0.5; odom_msg.pose.covariance[7]  = 0.5; odom_msg.pose.covariance[35] = 0.5;
  odom_msg.twist.covariance[0] = 0.5; odom_msg.twist.covariance[7] = 0.5; odom_msg.twist.covariance[35] = 0.5;
  RCSOFT(rcl_publish(&odom_pub, &odom_msg, NULL));

  // 3. Publish /imu/data
  float ax, ay, az, gx, gy, gz;
  readIMU(ax, ay, az, gx, gy, gz);
  imu_msg.header.stamp = odom_msg.header.stamp;
  imu_msg.linear_acceleration.x = ax;
  imu_msg.linear_acceleration.y = ay;
  imu_msg.linear_acceleration.z = az;
  imu_msg.angular_velocity.x = gx;
  imu_msg.angular_velocity.y = gy;
  imu_msg.angular_velocity.z = gz;
  imu_msg.orientation_covariance[0] = -1.0;  // báo "không cung cấp orientation"
  RCSOFT(rcl_publish(&imu_pub, &imu_msg, NULL));
}

// ----------------------- Setup / Loop -----------------------
void setStaticFrames() {
  // frame_id: odom, child_frame_id: base_footprint (khớp ekf.yaml / URDF)
  odom_msg.header.frame_id = micro_ros_string_utilities_set(odom_msg.header.frame_id, "odom");
  odom_msg.child_frame_id  = micro_ros_string_utilities_set(odom_msg.child_frame_id, "base_footprint");
  imu_msg.header.frame_id  = micro_ros_string_utilities_set(imu_msg.header.frame_id, "imu_link");
}

// Khởi tạo toàn bộ entity micro-ROS. Trả về false nếu agent chưa sẵn sàng
// (chưa chạy micro_ros_agent trên Pi) — gọi lại được nhiều lần, không side-effect
// nguy hiểm khi thất bại giữa chừng vì các entity sẽ được init lại từ đầu.
bool initMicroRos() {
  allocator = rcl_get_default_allocator();
  RCCHECK(rclc_support_init(&support, 0, NULL, &allocator));
  RCCHECK(rclc_node_init_default(&node, "esp32_base_controller", "", &support));

  RCCHECK(rclc_publisher_init_default(
    &odom_pub, &node,
    ROSIDL_GET_MSG_TYPE_SUPPORT(nav_msgs, msg, Odometry), "/odom"));
  RCCHECK(rclc_publisher_init_default(
    &imu_pub, &node,
    ROSIDL_GET_MSG_TYPE_SUPPORT(sensor_msgs, msg, Imu), "/imu/data"));
  RCCHECK(rclc_subscription_init_default(
    &cmd_vel_sub, &node,
    ROSIDL_GET_MSG_TYPE_SUPPORT(geometry_msgs, msg, Twist), "/cmd_vel"));

  const unsigned int period_ms = (unsigned int)(1000.0f / ODOM_RATE);
  RCCHECK(rclc_timer_init_default(&timer, &support, RCL_MS_TO_NS(period_ms), timerCallback));

  RCCHECK(rclc_executor_init(&executor, &support.context, 2, &allocator));
  RCCHECK(rclc_executor_add_subscription(
    &executor, &cmd_vel_sub, &cmd_vel_msg, &cmdVelCallback, ON_NEW_DATA));
  RCCHECK(rclc_executor_add_timer(&executor, &timer));
  return true;
}

void setup() {
  setupMotors();
  applyCmd(0.0f, 0.0f);
  setupIMU();

  // micro-ROS qua serial
#ifdef USE_MICRO_ROS_PLATFORMIO
  set_microros_serial_transports(Serial);
#else
  set_microros_transports();
#endif
  delay(2000);

  // Agent (Pi) có thể chưa chạy lúc ESP32 boot — retry thay vì treo cứng,
  // để không cần reset tay ESP32 mỗi khi khởi động lại thứ tự Pi/agent/ESP32.
  pinMode(2, OUTPUT);
  while (!initMicroRos()) {
    digitalWrite(2, !digitalRead(2));
    delay(300);
  }
  digitalWrite(2, LOW);

  setStaticFrames();
  g_last_us = micros();
  g_last_cmd_ms = millis();
}

void loop() {
  rclc_executor_spin_some(&executor, RCL_MS_TO_NS(20));
}
