# Nav2 自主导航实战项目

> 配套「Java 后端转机器人软件 · 6 个月路线」的 W5–W13 核心实战项目。
> 目标：在 Gazebo 仿真里让一台差速小车完成 **建图 → 定位 → 自主导航 → 避障** 的完整闭环。
> 这是面试时最值得讲的那个项目——因为它覆盖了机器人软件工程师的全部核心能力。

---

## 0. 先看清楚：这个项目能教你什么

对 Java 后端出身的人，这个项目的价值不在"算法多深"，而在于它把你的工程能力接到了物理世界：

| 你已有的能力 | 在这个项目里的落点 |
|---|---|
| 分布式 / 解耦 | ROS2 的节点-话题架构，感知/规划/控制三模块分离 |
| 接口即契约 | `cmd_vel` / `scan` / `odom` 就是模块间的接口，换了底盘只要契约不变 |
| 系统稳定性 | `cmd_vel_safety` 节点 = 限幅 + 看门狗，就是后端熟悉的熔断/降级思路 |
| CI/CD | 见文末「进阶」章节 |

一句话：**算法决定机器人上限，工程决定它能不能稳定跑。这个项目练的是后者。**

---

## 1. 环境准备（W1 的内容，务必先跑通）

本机是 Windows，项目需要 Linux。两种方案二选一：

### 方案 A：Ubuntu 22.04 + ROS2 Humble（推荐）
```
# 按官方文档安装 ROS2 Humble
# https://docs.ros.org/en/humble/Installation.html
sudo apt update && sudo apt install ros-humble-desktop ros-humble-slam-toolbox \
  ros-humble-nav2-bringup ros-humble-teleop-twist-keyboard
```

### 方案 B：Docker（不想装双系统）
```bash
docker run -it --net=host --env DISPLAY=$DISPLAY \
  -v /tmp/.X11-unix:/tmp/.X11-unix \
  osrf/ros:humble-desktop-full bash
# 注意：该镜像虽名 "desktop-full"，但未预装 Gazebo ROS 插件 / Nav2 / SLAM，需补装
apt update && apt install -y \
  ros-humble-gazebo-ros-pkgs ros-humble-nav2-bringup \
  ros-humble-slam-toolbox ros-humble-teleop-twist-keyboard
```
> 国内网络建议在容器内把 ROS apt 源换成清华源 `https://mirrors.tuna.tsinghua.edu.cn/ros2/ubuntu`（`Types: deb`，不要带 `deb-src`），否则下载可能极慢。
> Windows 无 X Server 时可做 headless 验证：用 `gazebo_ros/launch/gzserver.launch.py` 替代 `gazebo.launch.py`，通过话题与地图产物验证建图/导航（详见 `verify/` 目录）。

### 方案 C：直接用已固化并实测通过的镜像（本机 Docker 最快）

本机已将 Gazebo ROS 插件、Nav2 全栈、SLAM Toolbox、teleop、ros2_control 全部装好并固化（数据位于 D 盘）：

```bash
docker run -it --net=host --env DISPLAY=$DISPLAY \
  -v /tmp/.X11-unix:/tmp/.X11-unix \
  -v <本项目路径>:/root/nav2_demo \
  nav2-humble-full:verified bash
# 镜像内已编译好项目：source /root/nav2_ws/install/setup.bash 即可直接 ros2 launch
```

该镜像已在全新容器中复验：`colcon build` 通过、SLAM 建图成功、Nav2 导航目标 5.5 秒 SUCCEEDED（0 次恢复）。镜像内已额外装好 `x11-apps`、`mesa-utils`、`x11-utils`，可直接做图形界面调试。

### 方案 D：Windows + VcXsrv 显示 Gazebo / RViz2 图形界面（本机已实测）

本机已安装 **VcXsrv 21.1.16.1**（免管理员版，位于 `D:\VcXsrv`），并实测 Gazebo 与 RViz2 窗口均正常渲染。

**一键启动**（任意目录均可执行，会同时打开 Gazebo + SLAM 建图 + RViz2 三个图形窗口）：
```powershell
powershell -ExecutionPolicy Bypass -File "F:\workbuddy\2026-12-21-20-46-56\nav2_navigation_demo\scripts\start_gui.ps1"
```
> 若项目移动了位置，把引号内路径换成实际 `start_gui.ps1` 的完整路径即可；不要直接用 `.\scripts\start_gui.ps1`，那要求当前目录恰好是项目根目录。

**怎么用（3 步演示，实测通过）**：

1. **启动 GUI**：执行上面的 `start_gui.ps1`。它会自动拉起 VcXsrv、Gazebo、SLAM Toolbox、RViz2，并用 `xdotool` 把 Gazebo 放左边、RViz2 放右边。RViz 加载 `config/nav2_default_view.rviz`（Fixed Frame=`map`，TopDownOrtho 俯视，含 TF / RobotModel / LaserScan / Map 显示），不会再出现 `Frame [map] does not exist`。
2. **让小车动起来建图**（二选一）：
   - 一键自动演示 17 秒并保存地图：
     ```powershell
     powershell -ExecutionPolicy Bypass -File "F:\workbuddy\2026-12-21-20-46-56\nav2_navigation_demo\scripts\gui_demo_drive.ps1"
     ```
   - 或手动键盘驾驶（窗口获得焦点后按 `i` 前进、`j/l` 转向、`k` 后退、`s` 停车）：
     ```powershell
     docker exec -it nav2_demo bash -c "source /opt/ros/humble/setup.bash; ros2 run teleop_twist_keyboard teleop_twist_keyboard"
     ```
   此时 RViz 右侧会实时出现灰色已探索区域、白色激光雷达点、小车模型与 TF 坐标；地图保存在容器内 `/root/gui_demo_map.pgm` + `.yaml`（并已同步一份到 `verify/maps/`）。演示截图见 `verify/gui_demo_final.png`。
3. **自动导航**：用 `navigation.launch.py` 加载刚保存的地图，在 RViz 工具栏点 `SetGoal`（2D Goal Pose）后在地图上点目标，小车会经 `/cmd_vel` → `/cmd_vel_safe` 护栏自动规划避障前往：
   ```bash
   docker exec -it nav2_demo bash -c 'source /opt/ros/humble/setup.bash && source /root/nav2_ws/install/setup.bash && ros2 launch nav2_demo navigation.launch.py map:=/root/gui_demo_map.yaml'
   ```
   也可用命令行发目标：`ros2 topic pub --once /goal_pose geometry_msgs/msg/PoseStamped "{header: {frame_id: 'map'}, pose: {position: {x: 1.0, y: 0.0}, orientation: {w: 1.0}}}"`

> Gazebo 视角可用鼠标左/右键拖动旋转、滚轮缩放；RViz 可用滚轮缩放地图。

**手动启动方式**：
```powershell
# 1. Windows 侧启动 X Server（端口 6000，-ac 允许容器连接）
Start-Process "D:\VcXsrv\vcxsrv.exe" -ArgumentList ":0","-multiwindow","-clipboard","-wgl","-ac","-noreset"
```
```bash
# 2. 容器内启动 Gazebo GUI（关键是这两个环境变量）
docker exec -d -e DISPLAY=host.docker.internal:0 -e LIBGL_ALWAYS_SOFTWARE=1 nav2_demo \
  bash -c 'source /opt/ros/humble/setup.bash && source /root/nav2_ws/install/setup.bash && ros2 launch nav2_demo spawn_robot.launch.py'
```

**三个必须记住的坑（本机实测得出）**：
1. `DISPLAY` 必须是 `host.docker.internal:0`，**不是** `127.0.0.1:0`——Docker Desktop for Windows 的 `--network=host` 并不共享宿主机 loopback，容器连 `127.0.0.1:6000` 会 `Connection refused (errno=111)`。
2. 必须设 `LIBGL_ALWAYS_SOFTWARE=1`（Mesa llvmpipe 软件渲染）。**绝对不要设 `LIBGL_ALWAYS_INDIRECT=1`**——它会让 Gazebo 的 OGRE/GLX 直接段错误（`gzserver` exit code -11）。
3. 需要图形界面时必须使用 `gazebo.launch.py`（含 `gzclient`）；纯 headless 验证才用 `verify/verify_sim_only.launch.py`。

---

## 2. 编译项目

```bash
mkdir -p ~/nav2_ws/src && cd ~/nav2_ws/src
# 把本项目的 src/nav2_demo 拷进来
cp -r <本目录>/src/nav2_demo .
cd ~/nav2_ws
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install
source install/setup.bash
```

---

## 3. 四个阶段运行（对应 W5–W12）

### 阶段 1：生成小车（W5）
```bash
# 终端 1
ros2 launch nav2_demo spawn_robot.launch.py
```
应看到 Gazebo 里出现一台带雷达的蓝色小车，房间有墙和橙色障碍物。

### 阶段 2：SLAM 建图（W6–W7）
```bash
# 终端 2
ros2 launch nav2_demo slam.launch.py
# 终端 3：键盘控制小车走遍房间
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=cmd_vel_safe
# 走完后保存地图
ros2 run nav2_map_server map_saver_cli -f ~/nav2_map
```
得到 `nav2_map.yaml` 和 `nav2_map.pgm`。

### 阶段 3：AMCL 定位（W7–W8）
```bash
ros2 launch nav2_demo localization.launch.py map:=$HOME/nav2_map.yaml
```
在 RViz 里用 "2D Pose Estimate" 给出小车初始位置，观察粒子云收敛。

### 阶段 4：自主导航（W9–W12）
```bash
# 终端 1 保持 spawn_robot 运行
# 终端 2
ros2 launch nav2_demo navigation.launch.py map:=$HOME/nav2_map.yaml
```
在 RViz 用 "2D Goal Pose" 点一个目标点，小车应自动规划路径、避开障碍物、到达目标。

---

## 4. 项目结构

```
nav2_navigation_demo/
├── README.md                       ← 你正在看的
└── src/nav2_demo/
    ├── package.xml / setup.py      ← 包元数据与安装配置
    ├── launch/
    │   ├── spawn_robot.launch.py   ← Gazebo + 小车 + 安全护栏
    │   ├── slam.launch.py          ← 建图
    │   ├── localization.launch.py  ← AMCL 定位
    │   └── navigation.launch.py    ← 完整导航栈
    ├── config/
    │   ├── nav2_params.yaml        ← Nav2 全栈参数
    │   └── slam_toolbox.yaml       ← SLAM 参数
    ├── worlds/room.world           ← 仿真房间 + 障碍物
    ├── urdf/diff_robot.urdf.xacro  ← 差速小车模型（含雷达）
    └── nav2_demo/
        └── cmd_vel_safety.py       ← 速度限幅 + 看门狗节点
```

---

## 5. 数据流架构（面试必讲）

```
   /scan (雷达) ──┬──→ slam_toolbox / amcl ──→ map→odom 变换
                  └──→ costmap (局部/全局代价地图)
   /odom ─────────────→ costmap + AMCL
                              │
   RViz 目标点 ──→ bt_navigator (行为树) ──→ planner_server (全局路径)
                              │
                              ↓
                     controller_server (DWB 局部控制)
                              │
                          /cmd_vel
                              │
                  ┌───────────↓───────────┐
                  │  cmd_vel_safety        │  ← 限幅 + 看门狗（你的创新点）
                  │  /cmd_vel → /cmd_vel_safe
                  └───────────┬───────────┘
                              ↓
                    Gazebo 差速底盘
```

**关键点**：感知 → 规划 → 控制数据单向流动，谁依赖谁一目了然。模块间靠话题（接口契约）解耦，换底盘或换规划器互不影响。

---

## 6. 面试高频问题（用这个项目回答）

**Q：仿真里成功率 95%，真机只有 40%，怎么处理？**
分三层排查：① 传感器噪声差异（在仿真里加噪声复现失败）；② 物理参数差异（摩擦、质量、惯量）；③ 控制链路差异（延迟、频率、死区）。再讲域随机化和数据采集缩小 Sim2Real Gap。

**Q：大模型/Agent 规划出的动作怎么保证不让机器人乱动？**
三层防护——模型层（工具白名单 + Prompt 约束）、逻辑层（动作合法性校验 + 前后置条件）、物理层（本项目 `cmd_vel_safety` 的限幅 + 看门狗 + 急停冗余）。

**Q：你做这个项目的难点是什么？**
挑 TF 坐标树和时间同步讲——`base_link / odom / map / laser_frame` 的关系，以及为什么 `use_sim_time` 必须全程一致。

---

## 7. 常见问题排查

| 现象 | 原因 | 解决 |
|---|---|---|
| 小车不动 | 差速插件订阅的是 `/cmd_vel_safe`，但没启动护栏节点；或轮子悬空、插件话题未 remap | 确认 safety 节点已启动；检查 URDF 中轮子中心离地高度 = 轮半径；用 `<remapping>cmd_vel:=cmd_vel_safe</remapping>` |
| launch 启动即退出，报 xacro stderr | URDF 重复定义了 xacro 内置常量 `pi` | 删除自定义 `<xacro:property name="pi" .../>` |
| `/scan` 无数据 | 用了 ROS1 插件名 `libgazebo_ros_laser.so` | ROS2 Humble 用 `libgazebo_ros_ray_sensor.so` + `<topic_name>/scan</topic_name>` |
| 控制循环掉频、代价地图刷 `queue is full` | 雷达未设 `<update_rate>`，Gazebo 默认按仿真步长跑到 ~1000Hz | URDF 传感器加 `<update_rate>20.0</update_rate>` |
| `Failed to create controller: nav2_dwb_controller::DWBController` | 插件名过时 | 改为 `dwb_core::DWBLocalPlanner` 并补齐 `critics` 配置 |
| `Node not recognized: RemovePassedGoals` | `bt_navigator.plugin_lib_names` 不全 | 用官方 Humble 完整插件列表（本仓库已修正） |
| TF 报错 `Lookup would not converge` | 坐标树断裂或时间不同步 | `ros2 run tf2_tools view_frames` 看树；检查 use_sim_time |
| 建图地图乱飞 | 里程计漂移大 / 轮子打滑 | 降低 max_wheel_acceleration，检查轮距参数 |
| 导航撞墙 / 反复触发恢复 | 膨胀半径过大堵死窄通道 | nav2_params.yaml 里调小 inflation_radius（本项目已调到 0.30） |
| AMCL 粒子发散 | 初始位姿给错 | RViz 用 2D Pose Estimate 重新给位姿 |

---

## 8. 进阶（做完基础版再加）

- **CI/CD**：用 GitHub Actions 跑 `colcon test` + flake8，对应后端工程能力迁移。
- **换真机**：把 Gazebo 差速插件换成真实底盘驱动节点，保持 `/cmd_vel_safe` 契约不变——这就是"接口即契约"的威力。
- **加 Agent 层**：接大模型做自然语言任务下发，重点补安全护栏（见 Q2）。

---

## 9. 实测验证结果（ROS2 Humble / Docker 容器内真实跑通）

本项目已在 `osrf/ros:humble-desktop-full` + 运行依赖的容器里完成端到端验证：

| 验证项 | 结果 |
|---|---|
| `colcon build --symlink-install` | 通过（BUILD_EXIT=0） |
| xacro URDF 展开 | 通过，零 stderr |
| Gazebo 差速底盘 + 激光雷达 | `/odom` 100Hz、`/scan` 20Hz（360 束，0.12–8.0m） |
| `cmd_vel_safety` 护栏链路 | `/cmd_vel` → `/cmd_vel_safe` → 底盘，实测生效 |
| SLAM 建图 | 生成 160×116、`0.05m/cell` 的 `nav2_map.pgm` + `.yaml`，含真实障碍结构 |
| Nav2 自主导航 | 目标 `(1.0, 0.0)`：**6.2 秒到达，0 次恢复，distance_remaining=0.0，SUCCEEDED** |

验证过程中修复的 8 个真实问题（都已同步进本仓库代码，见第 7 节排查表）：
xacro 常量 `pi` 重定义、ROS1 雷达插件名、差速插件话题 remap（曾绕过安全护栏）、驱动轮悬空 5cm、DWB 插件名、DWB `critics` 缺失、BT 插件列表不全、雷达默认 1000Hz 消息洪水。

**图形界面验证补充**：安装 VcXsrv 后已补做 GUI 实测——Gazebo 窗口（1392×481）与 RViz2 窗口（1200×846，OpenGL 4.5 / GLSL 4.5）均在 Windows 桌面正常显示，`/scan`（360 束、0.12–8.0m）与 `/odom` 数据正常，小车成功生成。配置与一键脚本见「方案 D」。

把项目跑通后，你就有了简历上那个"能讲 5 分钟"的实战项目。


## 10. 配套文档

`docs/` 目录收录两份配套资料：

| 文件 | 说明 |
|---|---|
| `docs/robot-realtime-control-architecture.docx` | 《机器人实时控制架构设计文档》v1.4：五层系统架构、运行时控制闭环、嵌入式实时控制、双足关节实时控制与 1 ms 时序、串口/CAN 桥接节点接口与状态机、CRC 字节级布局、实施路线 |
| `docs/java-to-robotics-6-month-plan.xlsx` | 《Java 后端转机器人软件 6 个月进度表》：26 周任务拆解、交付物与验收标准，可按周打勾跟踪 |

## 11. 安全护栏与工程化

`cmd_vel_safety` 是 Nav2 与底盘之间唯一的指令闸门，保持 `/cmd_vel → /cmd_vel_safe` 契约不变，提供四层保护：

| 保护 | 参数（可在 launch 或运行时修改） | 默认值 | 行为 |
|---|---|---|---|
| 限幅 | `max_linear` / `max_angular` | 0.4 m/s / 1.0 rad/s | 超出阈值直接钳位并计数 |
| 斜率限制 | `max_linear_accel` / `max_angular_accel` | 2.0 m/s² / 4.0 rad/s² | 限制相邻周期速度突变，防止打滑 |
| 数值合法性 | — | — | NaN / Inf 帧直接输出零速停车，不刷新看门狗 |
| 指令看门狗 | `watchdog_timeout` | 0.5 s | 超时自动发布零速，恢复后从零速重新斜坡 |

订阅 QoS 为 `RELIABLE + VOLATILE + depth=1`，避免积压旧指令干扰看门狗；节点以 10 Hz 发布 `/diagnostics`（`diagnostic_msgs/msg/DiagnosticArray`），包含 `watchdog_active`、`last_cmd_age_s`、`invalid_count`、`clamp_count`、`rate_limit_count`。所有数值参数支持运行时动态设置，非法值（非有限数或 ≤0）会被拒绝。

**单元测试**（`src/nav2_demo/test/test_cmd_vel_safety.py`，共 15 个用例，兼容 pytest 与 unittest）：

```bash
# 容器内（ROS2 原生 colcon test 通过 unittest 发现并执行）
cd /root/nav2_ws && source /opt/ros/humble/setup.bash && source install/setup.bash
colcon test --packages-select nav2_demo --event-handlers console_direct+
# 或直接 pytest（输出 JUnit 统计更直观）
python3 -m pytest -q src/nav2_demo/test
# 或在本地克隆目录中
python3 -m pytest -q src/nav2_demo/test/
```

**一键端到端验收**（编译 → 单元测试 → 安全护栏在线行为 → SLAM 建图 → Nav2 导航）：

```bash
bash /root/verify/e2e_check.sh
```

其中护栏在线验收 `verify/check_safety_governor.py` 会实际发送超限、NaN 与停发指令，断言限幅、斜率、零速停车与诊断上报。

**CI**：`.github/workflows/ci.yml` 在 `ros:humble-ros-base` 容器中随 push / PR 自动执行编译、单元测试与脚本语法检查。仓库采用 Apache-2.0 许可证（见 `LICENSE`）。

**实测记录**（ROS2 Humble / `nav2-humble-full:verified`）：`colcon build` 通过，15 个单元测试全部通过，护栏在线 5 项断言通过，SLAM 地图 160×116 @ 0.05 m 保存成功，Nav2 导航至 `(1.0, 0.0)` 状态 `SUCCEEDED`、0 次恢复；GitHub Actions CI 绿灯。
