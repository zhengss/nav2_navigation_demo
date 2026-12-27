# One-click launcher: VcXsrv + Gazebo GUI inside Docker container
# Usage (run from ANY directory):
#   powershell -ExecutionPolicy Bypass -File "F:\workbuddy\2026-12-21-20-46-56\nav2_navigation_demo\scripts\start_gui.ps1"

$ErrorActionPreference = "Stop"
$vcxsrv = "D:\VcXsrv\vcxsrv.exe"
$container = "nav2_demo"

if (-not (Test-Path $vcxsrv)) {
    Write-Output "VcXsrv not found at $vcxsrv"
    exit 1
}

# 1. Start VcXsrv if not running
if (-not (Get-Process -Name vcxsrv -ErrorAction SilentlyContinue)) {
    Write-Output "Starting VcXsrv on display :0 ..."
    Start-Process -FilePath $vcxsrv -ArgumentList ":0","-multiwindow","-clipboard","-wgl","-ac","-noreset"
    Start-Sleep -Seconds 3
} else {
    Write-Output "VcXsrv already running"
}

# 2. Ensure Docker engine and container are running
$null = docker info 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Output "Docker engine is not running. Start Docker Desktop manually first."
    exit 1
}
$null = docker start $container 2>$null

# 3. Stop any previous GUI simulation
# NOTE: avoid embedded double quotes in the bash -c argument (PowerShell 5.1 native-arg quoting bug)
$killCmd = "pkill -9 -f '[g]zserver'; pkill -9 -f '[g]zclient'; pkill -9 -f '[r]os2.launch'; pkill -9 -f '[s]lam_toolbox'; pkill -9 -f '[r]viz2'; pkill -9 -f '[c]md_vel_safety'; sleep 1"
docker exec $container bash -c $killCmd

# 4. Launch Gazebo GUI (robot + world)
$envArgs = "-e", "DISPLAY=host.docker.internal:0", "-e", "LIBGL_ALWAYS_SOFTWARE=1"
$robotCmd = 'source /opt/ros/humble/setup.bash && source /root/nav2_ws/install/setup.bash && ros2 launch nav2_demo spawn_robot.launch.py > /root/gui_robot.log 2>&1'
docker exec -d @envArgs $container bash -c $robotCmd
Start-Sleep -Seconds 14

# 5. Launch SLAM Toolbox + RViz2 (loads config/nav2_default_view.rviz)
$slamCmd = 'source /opt/ros/humble/setup.bash && source /root/nav2_ws/install/setup.bash && ros2 launch nav2_demo slam.launch.py > /root/gui_slam.log 2>&1'
docker exec -d @envArgs $container bash -c $slamCmd

# 6. Arrange Gazebo + RViz2 side by side (xdotool inside container)
docker cp "$PSScriptRoot\gui_layout.sh" "${container}:/root/gui_layout.sh"
docker exec $container bash /root/gui_layout.sh

Write-Output "Gazebo + SLAM + RViz2 GUI launched and arranged side by side."
Write-Output "One-click demo drive + save map: powershell -ExecutionPolicy Bypass -File `"$PSScriptRoot\gui_demo_drive.ps1`""
Write-Output "Manual drive: docker exec -it $container bash -c 'source /opt/ros/humble/setup.bash; ros2 run teleop_twist_keyboard teleop_twist_keyboard'"
Write-Output "Logs: docker exec $container tail -f /root/gui_slam.log"
