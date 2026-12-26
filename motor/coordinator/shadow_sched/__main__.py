# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
# MindIE is licensed under Mulan PSL v2.
# You can use this software according to the terms and conditions of the Mulan PSL v2.
# You may obtain a copy of Mulan PSL v2 at:
#         http://license.coscl.org.cn/MulanPSL2
# THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY KIND,
# EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO NON-INFRINGEMENT,
# MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
# See the Mulan PSL v2 for more details.

"""CLI for ShadowSched offline search, fidelity checks, and self-verification."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from motor.coordinator.shadow_sched.controller import run_policy_iteration
from motor.coordinator.shadow_sched.fidelity import check_fidelity
from motor.coordinator.shadow_sched.models import POLICY_UNIFIED, PolicyCandidate
from motor.coordinator.shadow_sched.search import search_policies
from motor.coordinator.shadow_sched.simulator import ClusterSimulator, SimulatorConfig
from motor.coordinator.shadow_sched.trace import load_trace, write_trace
from motor.coordinator.shadow_sched.workload import attach_production_ttft, build_reuse_burst_trace


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Motor ShadowSched policy search and shadow validation")
    sub = parser.add_subparsers(dest="command", required=True)

    search_parser = sub.add_parser("search", help="Replay candidate policies on a recorded trace")
    _add_common_args(search_parser)
    search_parser.add_argument("--trace", required=True, help="JSONL trace path")
    search_parser.add_argument("--top-k", type=int, default=3)

    iterate_parser = sub.add_parser("iterate", help="Run one search + fidelity + recommend iteration")
    _add_common_args(iterate_parser)
    iterate_parser.add_argument("--trace", required=True, help="JSONL trace path")
    iterate_parser.add_argument("--top-k", type=int, default=3)
    iterate_parser.add_argument("--deployed-load-weight", type=float, default=1.0)
    iterate_parser.add_argument("--fidelity-threshold", type=float, default=0.08)

    verify_parser = sub.add_parser("verify", help="Self-check search and fidelity on a synthetic reuse burst")
    _add_common_args(verify_parser)
    verify_parser.add_argument("--out", default="", help="Optional path to write the synthetic trace")

    args = parser.parse_args(argv)
    config = SimulatorConfig(
        endpoint_count=args.endpoints,
        block_size=args.block_size,
        cache_blocks_per_endpoint=args.cache_blocks,
        prefill_tokens_per_sec=args.prefill_tps,
    )
    if args.command == "search":
        records = load_trace(args.trace)
        ranked = search_policies(records, simulator_config=config, top_k=args.top_k)
        print(json.dumps([item.to_dict() for item in ranked], indent=2, ensure_ascii=True))
        return 0
    if args.command == "iterate":
        records = load_trace(args.trace)
        deployed = PolicyCandidate(name="deployed", mode=POLICY_UNIFIED, load_weight=args.deployed_load_weight)
        result = run_policy_iteration(
            records,
            deployed,
            simulator_config=config,
            top_k=args.top_k,
            fidelity_threshold=args.fidelity_threshold,
        )
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=True))
        return 0 if result.fidelity.passed else 2
    return _run_verify(config, args.out)


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--endpoints", type=int, default=4)
    parser.add_argument("--block-size", type=int, default=4)
    parser.add_argument("--cache-blocks", type=int, default=256)
    parser.add_argument("--prefill-tps", type=float, default=200.0)


def _run_verify(config: SimulatorConfig, out_path: str) -> int:
    records = build_reuse_burst_trace()
    deployed = PolicyCandidate(name="unified_affinity_only", mode=POLICY_UNIFIED, load_weight=0.0)
    simulator = ClusterSimulator(config)
    deployed_run = simulator.replay(records, deployed)
    labeled = attach_production_ttft(
        records,
        {item.req_id: item.ttft_ms for item in deployed_run.requests},
    )
    if out_path:
        write_trace(Path(out_path), labeled)
    fidelity = check_fidelity(labeled, deployed_run, threshold=0.08, window_seconds=0.05)
    iteration = run_policy_iteration(
        labeled,
        deployed,
        simulator_config=config,
        top_k=3,
        fidelity_threshold=0.08,
        window_seconds=0.05,
    )
    report = {
        "fidelity": fidelity.to_dict(),
        "iteration": iteration.to_dict(),
        "deployed_mean_ttft_ms": deployed_run.mean_ttft_ms,
        "recommended_mean_ttft_ms": None if iteration.recommended is None else iteration.recommended.mean_ttft_ms,
    }
    print(json.dumps(report, indent=2, ensure_ascii=True))
    if not fidelity.passed:
        return 2
    if not iteration.accepted or iteration.recommended is None:
        return 3
    if iteration.recommended.mean_ttft_ms >= deployed_run.mean_ttft_ms:
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
