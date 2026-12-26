# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Coordinator config validation for ShadowSched tracing."""

import json

import pytest

from motor.config.coordinator import CoordinatorConfig


def test_shadow_sched_defaults_disabled():
    config = CoordinatorConfig()
    assert config.shadow_sched_config.enable is False
    assert config.shadow_sched_config.trace_path == ""
    config.validate_config()


def test_shadow_sched_enable_requires_trace_path():
    config = CoordinatorConfig()
    config.shadow_sched_config.enable = True
    with pytest.raises(ValueError, match="trace_path cannot be empty"):
        config.validate_config()


def test_shadow_sched_loads_from_json(tmp_path):
    path = tmp_path / "user_config.json"
    path.write_text(
        json.dumps(
            {
                "motor_coordinator_config": {
                    "shadow_sched_config": {
                        "enable": True,
                        "trace_path": "/tmp/motor-shadow.jsonl",
                        "block_size": 64,
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    config = CoordinatorConfig.from_json(str(path))
    assert config.shadow_sched_config.enable is True
    assert config.shadow_sched_config.trace_path == "/tmp/motor-shadow.jsonl"
    assert config.shadow_sched_config.block_size == 64
