#!/usr/bin/env bash
# 四季の朝と夜の8テーマを作る。使い方: examples/shiki.sh 書き出す場所
# 色はどれも、それぞれの絵から取り出したもの
set -euo pipefail
make_theme() { # 名前 明暗 背景の色味 主役の色...
  local name=$1 mode=$2 tint=$3
  shift 3
  uv run --quiet eiro "$pictures/$name.png" -n "$name" -m "$mode" --tint "$tint" --main "$@" -o "$out"
}
pictures="$(dirname "$0")/shiki"
out=${1:-out}
make_theme haru-asa light 8d5959 8d5959 7d8437
make_theme haru-yoru dark 4b373b 624146 4a5a2b eec757
make_theme natsu-asa light 668633 536f2a 7aa2a4
make_theme natsu-yoru dark 1f3716 2f4c1e f7d274 274845
make_theme aki-asa light c97a2a 93401a 846d2c
make_theme aki-yoru dark 5c2b13 d9732d f8cf61 4c5730
make_theme fuyu-asa light 4b705d 4b705d 9a3c1e
make_theme fuyu-yoru dark 2d3836 2d3836 f3cf74
