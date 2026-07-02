#ifndef CONFIG_H
#define CONFIG_H

#include <Arduino.h>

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
static const uint8_t MPU_ADDR = 0x68;

// --- Thông số robot ---
static const float WHEEL_BASE = 0.14f;   // m — khoảng cách 2 bánh
static const float MAX_SPEED  = 0.30f;   // m/s — vận tốc ứng với PWM 100%

// --- Tần suất publish ---
static const float ODOM_RATE = 20.0f;    // Hz

// --- Watchdog cmd_vel: mất kết nối agent/Pi → tự dừng motor ---
static const uint32_t CMD_VEL_TIMEOUT_MS = 500;

#endif // CONFIG_H
