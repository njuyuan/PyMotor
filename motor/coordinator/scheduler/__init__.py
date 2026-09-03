# Copyright (c) Huawei Technologies Co., Ltd. 2025-2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""Scheduling: policies and runtime (ZMQ process).

Public symbols are loaded lazily (same convention as ``motor.coordinator.domain``) so that
importing a single policy, e.g. ``policy.smetric``, does not load every other policy or the
ZMQ runtime.
"""

from typing import TYPE_CHECKING

from motor.common.utils.lazy_exports import lazy_getattr

__all__ = [
    "BaseSchedulingPolicy",
    "LoadBalancePolicy",
    "RoundRobinPolicy",
    "Scheduler",
    "SchedulerClient",
    "SchedulerClientConfig",
    "SchedulerConnectionManager",
    "SchedulerRequest",
    "SchedulerRequestType",
    "SchedulerResponse",
    "SchedulerResponseType",
    "SchedulerServer",
    "SchedulingPolicyFactory",
]

if TYPE_CHECKING:
    from motor.coordinator.scheduler.policy.base import BaseSchedulingPolicy
    from motor.coordinator.scheduler.policy.factory import SchedulingPolicyFactory
    from motor.coordinator.scheduler.policy.load_balance import LoadBalancePolicy
    from motor.coordinator.scheduler.policy.round_robin import RoundRobinPolicy
    from motor.coordinator.scheduler.runtime import (
        SchedulerClient,
        SchedulerClientConfig,
        SchedulerConnectionManager,
        SchedulerRequest,
        SchedulerRequestType,
        SchedulerResponse,
        SchedulerResponseType,
        SchedulerServer,
    )
    from motor.coordinator.scheduler.scheduler import Scheduler

_RUNTIME = "motor.coordinator.scheduler.runtime"
_EXPORTS = {
    "Scheduler": ("motor.coordinator.scheduler.scheduler", "Scheduler"),
    "BaseSchedulingPolicy": ("motor.coordinator.scheduler.policy.base", "BaseSchedulingPolicy"),
    "LoadBalancePolicy": ("motor.coordinator.scheduler.policy.load_balance", "LoadBalancePolicy"),
    "RoundRobinPolicy": ("motor.coordinator.scheduler.policy.round_robin", "RoundRobinPolicy"),
    "SchedulingPolicyFactory": ("motor.coordinator.scheduler.policy.factory", "SchedulingPolicyFactory"),
    "SchedulerServer": (_RUNTIME, "SchedulerServer"),
    "SchedulerClient": (_RUNTIME, "SchedulerClient"),
    "SchedulerClientConfig": (_RUNTIME, "SchedulerClientConfig"),
    "SchedulerConnectionManager": (_RUNTIME, "SchedulerConnectionManager"),
    "SchedulerRequest": (_RUNTIME, "SchedulerRequest"),
    "SchedulerResponse": (_RUNTIME, "SchedulerResponse"),
    "SchedulerRequestType": (_RUNTIME, "SchedulerRequestType"),
    "SchedulerResponseType": (_RUNTIME, "SchedulerResponseType"),
}

__getattr__ = lazy_getattr(__name__, _EXPORTS)
