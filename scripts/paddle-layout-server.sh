#!/bin/bash

set -ex

SCRIPT_DIR="$(dirname "$(readlink -f "$0")")"
pushd "${SCRIPT_DIR}"

source activate /data/wuziming/miniconda3/envs/paddleocrvl/

PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True python paddle-layout-server.py
