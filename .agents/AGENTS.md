# Custom rules for LIVAR-Bot firmware development

## 1. Code Commenting & Explanations
- Always write detailed inline comments explaining:
  - The differential drive velocity equations (speed mixing for left and right channels).
  - Non-blocking I2C timeouts and fallback logic (to prevent system lockups when sensors like MPU-6050 are disconnected).
  - Micro-ROS state machine and lifecycle states (handshake, callbacks, watchdog timeouts).

## 2. Debug Logging Over UART
- Always add verbose debug logging using the hardware serial port **`Serial0`** (UART mapped to TX0/RX0 and PC COM8 at 115200 baud).
- **CRITICAL:** Do NOT use `Serial` for debug prints, as it is mapped to the Native USB CDC transport (Pi `/dev/ttyACM0`) and will corrupt the micro-ROS binary data stream.
