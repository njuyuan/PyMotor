# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Tests for the policy-neutral scheduler tokenizer."""

import subprocess
import sys
from unittest.mock import Mock

import pytest

from motor.common.utils.singleton import ThreadSafeSingleton
from motor.config.coordinator import CoordinatorConfig, SchedulerType
from motor.coordinator.scheduler.tokenizer import TokenizerManager


@pytest.fixture(autouse=True)
def _fresh_singleton():
    ThreadSafeSingleton._instances.pop(TokenizerManager, None)
    yield
    ThreadSafeSingleton._instances.pop(TokenizerManager, None)


def _config(scheduler_type: SchedulerType) -> CoordinatorConfig:
    config = CoordinatorConfig()
    config.scheduler_config.scheduler_type = scheduler_type
    config.scheduler_config.kv_conductor_config.conductor_service = ""
    config.scheduler_config.kv_conductor_config.model_path = ""
    return config


class TestNeedsTokenizer:
    def test_smetric_enables_tokenizer_without_conductor_service(self):
        """SMetric needs prompt token ids even when no conductor_service is configured."""
        manager = TokenizerManager(_config(SchedulerType.SMETRIC))
        # model_path is empty so no tokenizer is loaded, but init ran past the gate.
        assert hasattr(manager, "openai_standard")

    def test_load_balance_skips_tokenizer(self):
        manager = TokenizerManager(_config(SchedulerType.LOAD_BALANCE))
        assert not hasattr(manager, "openai_standard")
        assert manager.tokenizer is None


class TestEncodePrompt:
    def test_text_prompt_goes_through_tokenizer(self):
        manager = TokenizerManager(_config(SchedulerType.LOAD_BALANCE))
        manager.tokenizer = Mock()
        manager.tokenizer.encode.return_value = [1, 2, 3]

        assert manager.encode_prompt("hello") == [1, 2, 3]
        manager.tokenizer.encode.assert_called_once_with("hello")

    def test_token_id_prompt_is_copied_without_tokenizing(self):
        manager = TokenizerManager(_config(SchedulerType.LOAD_BALANCE))
        manager.tokenizer = Mock()
        prompt = [5, 6, 7]

        encoded = manager.encode_prompt(prompt)

        assert encoded == [5, 6, 7]
        assert encoded is not prompt
        manager.tokenizer.encode.assert_not_called()

    @pytest.mark.parametrize("prompt", [[True, 1], [1, "x"], {"a": 1}, 3, None])
    def test_unsupported_prompts_yield_empty(self, prompt):
        manager = TokenizerManager(_config(SchedulerType.LOAD_BALANCE))
        manager.tokenizer = Mock()

        assert manager.encode_prompt(prompt) == []
        manager.tokenizer.encode.assert_not_called()

    def test_without_tokenizer_text_prompt_is_empty(self):
        manager = TokenizerManager(_config(SchedulerType.LOAD_BALANCE))
        assert manager.tokenizer is None
        assert manager.encode_prompt("hello") == []
        # A token-id list never needs the tokenizer.
        assert manager.encode_prompt([1, 2]) == [1, 2]


def test_import_does_not_load_any_scheduling_policy():
    """The tokenizer is policy-neutral: importing it must not pull in a policy module."""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; "
                "import motor.coordinator.scheduler.tokenizer; "
                "loaded = [m for m in sys.modules if m.startswith('motor.coordinator.scheduler.policy.')]; "
                "assert loaded == ['motor.coordinator.scheduler.policy.utils'], loaded"
            ),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
