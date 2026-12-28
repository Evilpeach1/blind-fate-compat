# 连续采样窗口迁移示例

这里把旧业务中的纯函数留在 `blind_fate_window/business.py`，在独立提供者中显式声明 SDK v2 的 decoder、ruleset 和契约。`latency.window` 会在断流、缺测、拒绝或序号跳跃后丢弃不完整窗口；`latency.window.plain` 是刻意保留的反例，只用 `Reducer`，因此无法识别这些边界。

本例不是新的内核接口。宿主安装 `blind-fate-compat`、Blind Fate SDK v2、hooks v1 和 bridge 后，把下面入口加进提供者发行包的 `pyproject.toml`：

```toml
[project.entry-points."blind_fate.decoder.v2"]
"latency.window" = "blind_fate_window.provider:decoder"

[project.entry-points."blind_fate.rules.v2"]
"latency.window" = "blind_fate_window.provider:ruleset"
"latency.window.plain" = "blind_fate_window.provider:plain_ruleset"

[project.entry-points."blind_fate.contract.v1"]
"latency.ms.v1" = "blind_fate_window.provider"
```

然后运行 `blind-fate-modules check latency.window latency.window` 和 `blind-fate-modules check latency.window latency.window.plain`。同一份输入分别用不同规则时必须选用不同存档；修改语义时提升 `revision`。

这个示例聚焦于迁移语义：最终状态相同也可能掩盖窗口跨越 Gap、缺测或拒绝的错误。它展示了需要保留前驱观测的规则，以及只依赖当前状态和值的 `Reducer` 适用范围。
