import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Imu
import math

class MockSMBus:
    def __init__(self, bus=1):
        pass
    def read_i2c_block_data(self, addr, cmd, length):
        res = [0] * length
        if length >= 6:
            # Gán gia tốc Z = 16384 (0x4000) tức là ~1g khi đứng yên
            res[4] = 0x40
            res[5] = 0x00
        return res
    def write_byte_data(self, addr, cmd, val):
        pass

class IMUNode(Node):
    def __init__(self, use_mock_i2c: bool = True):
        super().__init__('imu_node')
        
        self.declare_parameter('use_mock_i2c', use_mock_i2c)
        self.declare_parameter('i2c_bus', 1)
        self.declare_parameter('device_address', 0x68)
        self.declare_parameter('publish_rate', 20.0) # Hz

        self.use_mock = self.get_parameter('use_mock_i2c').value
        self.bus_num = self.get_parameter('i2c_bus').value
        self.device_address = self.get_parameter('device_address').value
        rate = self.get_parameter('publish_rate').value

        self.publisher = self.create_publisher(Imu, 'imu/data', 10)

        # Setup SMBus
        if self.use_mock:
            self.bus = MockSMBus(self.bus_num)
            self.get_logger().info("IMUNode started in MOCK I2C Mode.")
        else:
            try:
                import smbus2
                self.bus = smbus2.SMBus(self.bus_num)
                # Wake up MPU-6050 (PWR_MGMT_1 = 0x6B)
                self.bus.write_byte_data(self.device_address, 0x6B, 0x00)
                self.get_logger().info("IMUNode started in PHYSICAL I2C Mode.")
            except Exception as e:
                self.get_logger().warn(
                    f"Physical IMU not found at {hex(self.device_address)} (Error: {e}). "
                    "Automatically falling back to MOCK IMU Mode!"
                )
                self.use_mock = True
                self.bus = MockSMBus(self.bus_num)

        self.timer = self.create_timer(1.0 / rate, self.timer_callback)

    def read_sensor_data(self) -> Imu:
        # Đọc 14 bytes từ địa chỉ MPU6050 khởi đầu 0x3B (ACCEL_XOUT_H)
        # 0x3B-0x40: Accel X/Y/Z, 0x41-0x42: Temp, 0x43-0x48: Gyro X/Y/Z
        raw_data = self.bus.read_i2c_block_data(self.device_address, 0x3B, 14)

        def to_signed_16(high, low):
            val = (high << 8) | low
            return val - 65536 if val > 32768 else val

        ax = to_signed_16(raw_data[0], raw_data[1])
        ay = to_signed_16(raw_data[2], raw_data[3])
        az = to_signed_16(raw_data[4], raw_data[5])
        
        gx = to_signed_16(raw_data[8], raw_data[9])
        gy = to_signed_16(raw_data[10], raw_data[11])
        gz = to_signed_16(raw_data[12], raw_data[13])

        # Hằng số chia đổi đơn vị
        # LSB/g mặc định cho +/- 2g là 16384.0. Nhân với g=9.80665 → m/s^2
        accel_scale = 9.80665 / 16384.0
        # LSB/deg/s mặc định cho +/- 250 deg/s là 131.0. Nhân với pi/180 → rad/s
        gyro_scale = (math.pi / 180.0) / 131.0

        msg = Imu()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'imu_link'

        msg.linear_acceleration.x = ax * accel_scale
        msg.linear_acceleration.y = ay * accel_scale
        msg.linear_acceleration.z = az * accel_scale

        msg.angular_velocity.x = gx * gyro_scale
        msg.angular_velocity.y = gy * gyro_scale
        msg.angular_velocity.z = gz * gyro_scale

        # Covariance ma trận
        msg.linear_acceleration_covariance[0] = 0.01
        msg.linear_acceleration_covariance[4] = 0.01
        msg.linear_acceleration_covariance[8] = 0.01

        msg.angular_velocity_covariance[0] = 0.001
        msg.angular_velocity_covariance[4] = 0.001
        msg.angular_velocity_covariance[8] = 0.001

        return msg

    def timer_callback(self):
        try:
            msg = self.read_sensor_data()
            self.publisher.publish(msg)
        except Exception as e:
            self.get_logger().error(f"Failed to read IMU: {str(e)}")

def main(args=None):
    rclpy.init(args=args)
    node = IMUNode(use_mock_i2c=False)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
