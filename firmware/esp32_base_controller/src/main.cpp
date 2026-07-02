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
 */

#include <Arduino.h>
#include <Wire.h>
#include <math.h>
#include <esp_task_wdt.h>

#include "config.h"
#include "motor.h"
#include "imu.h"
#include "odom.h"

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

// ----------------------- Callbacks -----------------------
// Hàm callback kích hoạt mỗi khi nhận lệnh vận tốc mới từ topic /cmd_vel (Pi)
void cmdVelCallback(const void* msgin) {
  const geometry_msgs__msg__Twist* m = (const geometry_msgs__msg__Twist*)msgin;
  g_v = m->linear.x;
  g_w = m->angular.z;
  g_last_cmd_ms = millis(); // Cập nhật mốc thời gian nhận lệnh cuối cùng
  applyCmd(g_v, g_w);       // Áp dụng tính toán tốc độ lên động cơ ngay lập tức

  // Log nhận dữ liệu tốc độ ra cổng UART (COM8 PC)
  Serial0.printf("[ROS2] Recv /cmd_vel: v=%.3f, w=%.3f\n", g_v, g_w);
}

// Timer Callback chạy định kỳ (20Hz) để cập nhật Odometry và publish các topic
void timerCallback(rcl_timer_t* timer, int64_t) {
  if (timer == NULL) return;

  // Watchdog: quá lâu không có /cmd_vel mới (agent/Pi chết, cáp rớt...) -> dừng cứng động cơ.
  // Không chờ safety_node bên Pi vì nếu kết nối ROS đã đứt, ESP32 phải tự động bảo vệ.
  if (millis() - g_last_cmd_ms > CMD_VEL_TIMEOUT_MS) {
    g_v = 0.0f;
    g_w = 0.0f;
    applyCmd(0.0f, 0.0f);
    Serial0.println("[WARN] Watchdog triggered! cmd_vel timeout. Stopping motors.");
  }

  uint32_t now_us = micros();
  float dt = (now_us - g_last_us) / 1e6f;
  g_last_us = now_us;
  if (dt <= 0.0f || dt > 0.5f) return;  // Bỏ qua nếu bước thời gian quá lớn bất thường

  // 1. Tích phân động học vi sai odom từ vận tốc lệnh (vì robot không có encoder vật lý)
  float v = g_v, w = g_w;
  g_x += v * cos(g_theta) * dt;
  g_y += v * sin(g_theta) * dt;
  g_theta += w * dt;

  int64_t stamp_ns = rmw_uros_epoch_nanos(); // Lấy mốc thời gian từ ROS2 Epoch

  // 2. Điền thông tin và Publish topic /odom
  odom_msg.header.stamp.sec = (int32_t)(stamp_ns / 1000000000LL);
  odom_msg.header.stamp.nanosec = (uint32_t)(stamp_ns % 1000000000LL);
  odom_msg.pose.pose.position.x = g_x;
  odom_msg.pose.pose.position.y = g_y;
  double qz, qw; setQuatFromYaw(g_theta, qz, qw); // Quy đổi góc Yaw sang Quaternion
  odom_msg.pose.pose.orientation.z = qz;
  odom_msg.pose.pose.orientation.w = qw;
  odom_msg.twist.twist.linear.x = v;
  odom_msg.twist.twist.angular.z = w;
  
  // Set độ nhiễu (covariance) cao để EKF (robot_localization) ưu tiên tin IMU và Lidar hơn
  odom_msg.pose.covariance[0]  = 0.5; odom_msg.pose.covariance[7]  = 0.5; odom_msg.pose.covariance[35] = 0.5;
  odom_msg.twist.covariance[0] = 0.5; odom_msg.twist.covariance[7] = 0.5; odom_msg.twist.covariance[35] = 0.5;
  RCSOFT(rcl_publish(&odom_pub, &odom_msg, NULL));

  // 3. Đọc dữ liệu cảm biến và Publish topic /imu/data
  float ax, ay, az, gx, gy, gz;
  readIMU(ax, ay, az, gx, gy, gz);
  imu_msg.header.stamp = odom_msg.header.stamp;
  imu_msg.linear_acceleration.x = ax;
  imu_msg.linear_acceleration.y = ay;
  imu_msg.linear_acceleration.z = az;
  imu_msg.angular_velocity.x = gx;
  imu_msg.angular_velocity.y = gy;
  imu_msg.angular_velocity.z = gz;
  imu_msg.orientation_covariance[0] = -1.0;  // Báo cho EKF biết "chưa tích phân hướng (orientation)"
  RCSOFT(rcl_publish(&imu_pub, &imu_msg, NULL));
}

// ----------------------- Setup / Loop -----------------------
void setStaticFrames() {
  // Gắn frame ID tương thích với file cấu hình SLAM/Nav2 và EKF trên Pi
  odom_msg.header.frame_id = micro_ros_string_utilities_set(odom_msg.header.frame_id, "odom");
  odom_msg.child_frame_id  = micro_ros_string_utilities_set(odom_msg.child_frame_id, "base_footprint");
  imu_msg.header.frame_id  = micro_ros_string_utilities_set(imu_msg.header.frame_id, "imu_link");
}

// Khởi tạo các thực thể của micro-ROS node, publisher, subscriber, timer, executor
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
  // Khởi tạo Serial0 phục vụ debug log độc lập lên PC (COM8) ở tốc độ 115200 baud
  Serial0.begin(115200);
  delay(1000);
  Serial0.println("====================================================");
  Serial0.println("KHOI DONG HE THONG BASE CONTROLLER ESP32-S3...");
  Serial0.println("====================================================");

  // Khởi tạo ngoại vi động cơ và IMU
  Serial0.println("[INIT] Dang thiet lap chan dong co...");
  setupMotors();
  applyCmd(0.0f, 0.0f); // Dừng động cơ ở trạng thái ban đầu
  
  Serial0.println("[INIT] Dang cau hinh cam bien IMU...");
  setupIMU();

  // Khởi tạo micro-ROS giao tiếp qua cổng Native USB (Serial)
  Serial0.println("[INIT] Dang cau hinh cong truyen thong micro-ROS...");
#ifdef USE_MICRO_ROS_PLATFORMIO
  set_microros_serial_transports(Serial);
#else
  set_microros_transports();
#endif
  delay(2000);

  // Vòng lặp chờ bắt tay (handshake) với micro-ROS Agent trên Pi
  // Nhấp nháy LED tích hợp trên chân 2 (nếu có) để báo hiệu đang chờ kết nối
  Serial0.println("[ROS2] Dang cho micro-ROS Agent tren Raspberry Pi ket noi...");
  pinMode(2, OUTPUT);
  while (!initMicroRos()) {
    digitalWrite(2, !digitalRead(2));
    delay(300);
    esp_task_wdt_reset();
  }
  digitalWrite(2, LOW);
  Serial0.println("[ROS2] micro-ROS Agent da ket noi!");

  // Đồng bộ hóa thời gian hệ thống với micro-ROS Agent (Pi) để khớp mốc thời gian (timestamp)
  Serial0.println("[ROS2] Dang dong bo thoi gian voi Agent...");
  if (rmw_uros_sync_session(1000) == RMW_RET_OK) {
    Serial0.println("[ROS2] Dong bo thoi gian thanh cong!");
  } else {
    Serial0.println("[WARN] Dong bo thoi gian that bai! Su dung uptime lam moc thoi gian.");
  }

  setStaticFrames();
  g_last_us = micros();
  g_last_cmd_ms = millis();
}

void loop() {
  // Thực thi quay executor để xử lý timer publish và các subscription callback
  rclc_executor_spin_some(&executor, RCL_MS_TO_NS(20));
}
