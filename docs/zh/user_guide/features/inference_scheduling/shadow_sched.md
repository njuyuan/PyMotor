# ShadowSched 持续调度寻优

## 特性介绍

ShadowSched 在生产流量旁路记录匿名请求轨迹，用 CPU 集群仿真回放候选调度策略，并在仿真保真度达标后推荐更优的 KV 亲和参数。在线路由默认不变；策略切换仍由运维确认后改配置完成。

一次策略迭代包含五步：

1. 记录匿名轨迹：block hash、到达时间、prompt/output token 数、生产 TTFT、选中实例。
2. 用当前已部署策略回放轨迹，得到仿真 TTFT。
3. 在同一轨迹上搜索 `load_balance`、`unified`、`load_gated` 及负载权重等候选。
4. 用窗口平均 TTFT 的 MAPE 检查仿真是否贴近生产。默认阈值 `0.08`，窗口 `300` 秒。
5. 仅当保真度通过且候选仿真 TTFT 优于已部署策略时给出推荐。

仿真建模每个 endpoint 的本地前缀缓存、排队等待和未命中 prefill 时间。它不替代 GPU kernel 级仿真，也不自动下发新策略。

## 特性使用

### 开启轨迹记录

在 `motor_coordinator_config.shadow_sched_config` 中设置：

```json
{
  "shadow_sched_config": {
    "enable": true,
    "trace_path": "/var/log/motor/shadow_sched.jsonl",
    "block_size": 128
  }
}
```

`block_size` 需与 KV 事件粒度一致。轨迹只保存哈希与时延，不保存原始 prompt。写盘失败只打 warning，不影响请求返回。

### 离线搜索与自检

```bash
python -m motor.coordinator.shadow_sched search --trace /var/log/motor/shadow_sched.jsonl
python -m motor.coordinator.shadow_sched iterate --trace /var/log/motor/shadow_sched.jsonl --deployed-load-weight 1.0
python -m motor.coordinator.shadow_sched verify
```

`search` 输出仿真平均 TTFT 最低的候选。`iterate` 额外做保真度检查：MAPE 超阈值时退出码为 `2`，且不推荐新策略。`verify` 用合成的高复用突发流量自检搜索与保真度闭环。

推荐结果需人工对照 [KV Cache 亲和性调度](kvcache_affinity.md) 修改 `scheduler_config.kv_affinity` 后生效。
