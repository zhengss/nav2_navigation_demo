#!/bin/bash
# Arrange Gazebo (left) and RViz2 (right) side by side on the X display.
export DISPLAY=host.docker.internal:0
GAZ=""
RVZ=""
for i in $(seq 1 30); do
  [ -z "$GAZ" ] && GAZ=$(xdotool search --onlyvisible --name '^Gazebo$' 2>/dev/null | head -n 1)
  [ -z "$RVZ" ] && RVZ=$(xdotool search --onlyvisible --name ' - RViz$' 2>/dev/null | head -n 1)
  [ -n "$GAZ" ] && [ -n "$RVZ" ] && break
  sleep 1
done
[ -n "$GAZ" ] && xdotool windowsize "$GAZ" 1060 760 windowmove "$GAZ" 20 60
[ -n "$RVZ" ] && xdotool windowsize "$RVZ" 1080 1080 windowmove "$RVZ" 1090 60
echo "layout: Gazebo=$GAZ RViz=$RVZ"
