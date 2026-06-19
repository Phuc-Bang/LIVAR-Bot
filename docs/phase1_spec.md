# Spec: Phase 1 - Foundation & ROS2 (LIVAR-Bot)

## Objective
Establish the software foundation for **LIVAR-Bot**. This phase focuses on:
1. Creating the core ROS2 package structure (`livar_bot`).
2. Implementing the Motor Control Node which subscribes to `/cmd_vel` and controls the L298N motor driver using GPIO pins.
3. Defining the URDF model of the robot (`livar_bot.urdf.xacro`) and launching `robot_state_publisher` to build the TF tree.

## Tech Stack
- **OS**: Ubuntu 24.04 LTS (on Raspberry Pi 4)
- **Robot Middleware**: ROS2 Jazzy Jalisco
- **Programming Language**: Python 3.12 (for ROS2 nodes)
- **Libraries**:
  - `rclpy` (ROS2 Client Library for Python)
  - `gpiozero` or `gpiod` (for GPIO control on Ubuntu 24.04)
- **Robot Description**: URDF, Xacro

## Commands
- **Create Package**:
  ```bash
  ros2 pkg create --build-type ament_python livar_bot --dependencies rclpy geometry_msgs std_msgs nav_msgs
  ```
- **Build Package**:
  ```bash
  colcon build --packages-select livar_bot
  ```
- **Source Workspace**:
  ```powershell
  # Windows Powershell
  install/setup.ps1
  # Linux Bash (on Raspberry Pi)
  source install/setup.bash
  ```
- **Run Motor Node**:
  ```bash
  ros2 run livar_bot motor_node
  ```
- **Run Launch File**:
  ```bash
  ros2 launch livar_bot robot_state_publisher.launch.py
  ```
- **Run Tests**:
  ```bash
  colcon test --packages-select livar_bot
  ```

## Project Structure
```
livar_bot/
├── CMakeLists.txt (if using C++ or hybrid)
├── package.xml
├── setup.py
├── setup.cfg
├── livar_bot/
│   ├── __init__.py
│   ├── motor_node.py
│   └── gpio_wrapper.py
├── launch/
│   └── robot_state_publisher.launch.py
├── urdf/
│   └── livar_bot.urdf.xacro
├── config/
│   └── (future configuration files)
└── test/
    ├── test_gpio_wrapper.py
    └── test_motor_node.py
```

## Code Style
- **Python**: PEP 8 compliance, clear type hints where applicable.
- **ROS2 Nodes**: Follow standard ROS2 Python style conventions.
- **GPIO Wrapper**: Use a hardware abstraction layer (HAL) for GPIO to allow running/testing on Windows (non-Pi) development environments.
- **Example Snippet**:
  ```python
  class GPIOWrapper:
      def __init__(self, use_mock: bool = False):
          self.use_mock = use_mock
          if not self.use_mock:
              import gpiozero
              self.gpiozero = gpiozero
          else:
              self.gpiozero = None

      def set_pwm(self, pin: int, value: float) -> None:
          """value: 0.0 (stop) to 1.0 (full speed)"""
          if self.use_mock:
              print(f"[MOCK GPIO] Set PWM on pin {pin} to {value:.2f}")
          else:
              # actual gpiozero implementation
              pass
  ```

## Testing Strategy
- **Framework**: `pytest` integrated with ROS2 colcon test.
- **Mocking**: Mock the physical GPIO pin outputs to verify motor commands are translated correctly to PWM and Direction signals.
- **Tests**:
  - `test_gpio_wrapper.py`: Verify helper wrapper translates abstract motor commands (e.g., speed, direction) to physical pin states.
  - `test_motor_node.py`: Publish `/cmd_vel` messages to a mock node and verify it calls the GPIO wrapper with the expected values.

## Boundaries
- **Always**:
  - Keep separate files for GPIO interface and ROS2 logic to allow local testing on PC.
  - Check for existing ROS2 installation before building.
  - Standardize coordinate frames using REP-103/REP-105 (x: forward, y: left, z: up).
- **Ask First**:
  - Modifying base package dependencies in `package.xml`.
  - Changing Pin assignments for the L298N driver.
- **Never**:
  - Hardcode physical GPIO pin numbers inside the ROS2 node logic (keep them in a config file or node parameters).
  - Directly import hardware-specific packages (like `RPi.GPIO` or `gpiozero`) without mock fallbacks for local test runs.

## Success Criteria
- [ ] ROS2 package `livar_bot` builds successfully with `colcon build`.
- [ ] Motor node subscribes to `/cmd_vel` and translates linear/angular velocity to PWM & Direction signals for left and right motors.
- [ ] Mock tests for the motor node pass on local PC.
- [ ] URDF file `livar_bot.urdf.xacro` defines the required frames: `base_link`, `laser_frame`, `camera_link`, `imu_link`.
- [ ] Launch file successfully executes `robot_state_publisher` and broadcasts the static transforms.
- [ ] TF tree is validated using `tf2_tools` showing map -> odom -> base_link -> laser_frame / camera_link / imu_link.

## Open Questions
- What are the physical GPIO pin numbers used for ENA, ENB, IN1, IN2, IN3, IN4?
- What is the wheelbase distance and wheel radius for the robot? (Required for URDF and kinematics)
- Do we want a launch file that launches BOTH the motor node and the robot state publisher?
