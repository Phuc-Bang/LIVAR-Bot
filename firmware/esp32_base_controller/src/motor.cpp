#include "motor.h"
#include "config.h"

// Thiết lập chế độ chân GPIO làm ngõ ra điều khiển mạch cầu H L298N
void setupMotors() {
  pinMode(L_IN1, OUTPUT); pinMode(L_IN2, OUTPUT);
  pinMode(R_IN3, OUTPUT); pinMode(R_IN4, OUTPUT);
  pinMode(L_EN, OUTPUT);  pinMode(R_EN, OUTPUT);
}

// Hàm ghi lệnh điều khiển động cơ riêng biệt (speed ∈ [-1.0, 1.0])
// Chân IN1/IN2 (hoặc IN3/IN4) điều khiển chiều quay (Tiến/Lùi)
// Chân EN điều khiển tốc độ thông qua độ rộng xung PWM (analogWrite)
void writeMotor(int in_a, int in_b, int pin_en, float speed) {
  bool fwd = speed >= 0.0f;
  digitalWrite(in_a, fwd ? HIGH : LOW);
  digitalWrite(in_b, fwd ? LOW  : HIGH);
  
  // Ánh xạ tỉ lệ tốc độ [-1..1] ra giá trị duty cycle PWM [0..255]
  int duty = (int)(fabsf(speed) * 255.0f);
  if (duty > 255) duty = 255;
  analogWrite(pin_en, duty);
}

// Hàm phối trộn tốc độ (Differential Drive Mixer)
// v: vận tốc tuyến tính thẳng (m/s)
// w: vận tốc xoay góc (rad/s)
void applyCmd(float v, float w) {
  // Tính vận tốc riêng cho mỗi bánh dựa trên chiều rộng cơ sở của robot
  float v_left  = v - (w * WHEEL_BASE / 2.0f);
  float v_right = v + (w * WHEEL_BASE / 2.0f);
  
  // Chuẩn hóa vận tốc về khoảng [-1.0, 1.0] ứng với tốc độ tối đa cho phép
  float pwm_left  = v_left  / MAX_SPEED;
  float pwm_right = v_right / MAX_SPEED;
  
  // Giới hạn giá trị trong khoảng [-1.0, 1.0] để tránh tràn thang đo duty cycle
  pwm_left  = constrain(pwm_left,  -1.0f, 1.0f);
  pwm_right = constrain(pwm_right, -1.0f, 1.0f);
  
  // Ghi giá trị xuống động cơ thông qua mạch L298N
  writeMotor(L_IN1, L_IN2, L_EN, pwm_left);
  writeMotor(R_IN3, R_IN4, R_EN, pwm_right);

  // In log debug ra cổng Serial0 (UART - COM8 trên PC)
  Serial0.printf("[MOTOR] Target: v=%.3f w=%.3f | Left=%.1f%% Right=%.1f%%\n", 
                v, w, pwm_left * 100.0f, pwm_right * 100.0f);
}
