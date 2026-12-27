# Demo drive: move the robot for ~17s so SLAM builds a map in RViz, then save the map.
# Usage: powershell -ExecutionPolicy Bypass -File "F:\workbuddy\2026-12-21-20-46-56\nav2_navigation_demo\scripts\gui_demo_drive.ps1"

$ErrorActionPreference = "Stop"
$container = "nav2_demo"
$root = Split-Path -Parent $PSScriptRoot

docker cp "$root\verify\gui_demo_drive.py" "${container}:/root/gui_demo_drive.py"
docker exec $container bash -c 'source /opt/ros/humble/setup.bash && python3 /root/gui_demo_drive.py'
docker exec $container bash -c 'source /opt/ros/humble/setup.bash && timeout 15 ros2 run nav2_map_server map_saver_cli -f /root/gui_demo_map'

Write-Output "Demo finished. Map saved inside container: /root/gui_demo_map.pgm + .yaml"
