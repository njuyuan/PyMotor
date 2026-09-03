# Copyright (c) Huawei Technologies Co., Ltd. 2025-2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Scheduling policies and factory.

Public symbols are loaded lazily (same convention as ``motor.coordinator.domain``) so that
importing one policy module does not pull in the others and their dependencies.
"""

from typing import TYPE_CHECKING

from motor.common.utils.lazy_exports import lazy_getattr

__all__ = [
    "BaseSchedulingPolicy",
    "LoadBalancePolicy",
    "RoundRobinPolicy",
    "SMetricPolicy",
    "SchedulingPolicyFactory",
]

if TYPE_CHECKING:
    from motor.coordinator.scheduler.policy.base import BaseSchedulingPolicy
    from motor.coordinator.scheduler.policy.factory import SchedulingPolicyFactory
    from motor.coordinator.scheduler.policy.load_balance import LoadBalancePolicy
    from motor.coordinator.scheduler.policy.round_robin import RoundRobinPolicy
    from motor.coordinator.scheduler.policy.smetric import SMetricPolicy

_EXPORTS = {
    "BaseSchedulingPolicy": ("motor.coordinator.scheduler.policy.base", "BaseSchedulingPolicy"),
    "LoadBalancePolicy": ("motor.coordinator.scheduler.policy.load_balance", "LoadBalancePolicy"),
    "RoundRobinPolicy": ("motor.coordinator.scheduler.policy.round_robin", "RoundRobinPolicy"),
    "SMetricPolicy": ("motor.coordinator.scheduler.policy.smetric", "SMetricPolicy"),
    "SchedulingPolicyFactory": ("motor.coordinator.scheduler.policy.factory", "SchedulingPolicyFactory"),
}

__getattr__ = lazy_getattr(__name__, _EXPORTS)
