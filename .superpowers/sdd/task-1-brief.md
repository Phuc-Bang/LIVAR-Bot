### Task 1: Package Registration
**Files:**
- Modify: [setup.py](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/setup.py#L46-L57)
- Modify: [package.xml](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/package.xml#L10-L16)

- [ ] **Step 1: Add console script entry point to `setup.py`**
  Add `'explorer_node = livar_bot.explorer_node:main',` to `entry_points['console_scripts']` in `setup.py`.

  *Target replacement content in `setup.py`:*
  ```python
          'console_scripts': [
              'motor_node = livar_bot.motor_node:main',
              'imu_node = livar_bot.imu_node:main',
              'motor_odom_node = livar_bot.motor_odom_node:main',
              'safety_node = livar_bot.safety_node:main',
              'yolo_node = livar_bot.yolo_node:main',
              'fusion_decision_node = livar_bot.fusion_decision_node:main',
              'web_node = livar_bot.web_node:main',
              'camera_node = livar_bot.camera_node:main',
              'explorer_node = livar_bot.explorer_node:main',
          ],
  ```

- [ ] **Step 2: Add ROS2 dependencies to `package.xml`**
  Add standard dependencies under existing depends:
  ```xml
    <depend>tf2_ros</depend>
    <depend>nav2_msgs</depend>
  ```

- [ ] **Step 3: Run package compile check**
  Run from ssh or terminal: `colcon build --packages-select livar_bot`
  Expected: Successful compilation of setup files.

- [ ] **Step 4: Commit**
  Run:
  ```bash
  git add src/livar_bot/setup.py src/livar_bot/package.xml
  git commit -m "build: register explorer_node executable and add package dependencies"
  ```

---

