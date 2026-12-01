#!/bin/sh
set -eu
cd "$(dirname "$0")"
glslangValidator -V -S comp smoke.comp -o saturate.spv
cc -O2 -Wall smoke.c -o smoke -lvulkan -lm
cc -O2 -Wall render.c -o render -lvulkan -lm
cd thermal-probe
glslangValidator -V -S comp saturate.comp -o saturate.spv
cc -O2 -Wall probe.c -o probe -lvulkan -lm
