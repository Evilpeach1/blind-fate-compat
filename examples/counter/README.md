# blind-fate-counter

这是可单独安装的本地示例。原有计数函数在 `blind_fate_counter/business.py`，只依赖 Python 标准库。SDK 和 hooks 的接入代码都在 `blind_fate_counter/provider.py`。

在装有 SDK v2 和 hooks v1 的独立环境中，先从本仓库根目录安装兼容包，再安装示例：

```powershell
py -m pip install -e .
py -m pip install --no-deps ./examples/counter
```

宿主还需安装内核和 bridge。安装后可用以下命令检查装配，再参照[兼容包说明](../../README.md)写入临时 SQLite 并重开。

```powershell
blind-fate-modules check counter counter
blind-fate-modules check counter counter.plain
```

| 入口组 | 名称 | 目标 |
| --- | --- | --- |
| `blind_fate.decoder.v2` | `counter` | `blind_fate_counter.provider:decoder` |
| `blind_fate.rules.v2` | `counter` | `blind_fate_counter.provider:ruleset` |
| `blind_fate.rules.v2` | `counter.plain` | `blind_fate_counter.provider:plain_ruleset` |
| `blind_fate.contract.v1` | `counter.v1` | `blind_fate_counter.provider` |

两个规则共用 `counter` 解码器和唯一的 `counter.v1` 契约。输入为 1 至 39 位 ASCII 十进制数字，单次增量范围为 0 至 2¹²⁸−1。`b"?"` 表示缺测，其他非法输入由解码器拒绝。缺测或拒绝保留原累计值并打断连续性。两种规则均可使用宿主默认值预算。

## 选择规则

```python
from blind_fate_bridge import connect

full = connect(source, decoder="counter", rules="counter")
plain = connect(source, decoder="counter", rules="counter.plain")
```

这里的 `source` 由宿主提供。两个入口的配置身份不同，请分别使用独立存档。已有 `counter` 历史继续用原入口恢复，切换规则重开同一存档会得到 `config_mismatch`。

| 行为 | `counter`（`v1`） | `counter.plain`（`plain.v1`） |
| --- | --- | --- |
| 连续输入 `b"3"`、`b"4"` | 累计值 7 | 累计值 7 |
| 第二条事件和规则注记 | `Added(amount=4, total=7)` 和 `consecutive` | 均为空 |
| 累计值超过 2¹²⁸−1 | 显式拒绝，保留原状态，提交 `rule_rejected` 回执 | Session 返回 `failed / invalid_transition`，Runtime 抛出 `WorkerLostError("rule_failure_uncommitted")`，整批回滚 |

`plain_ruleset()` 将 `Reducer(initial=business.initial, reducer=business.advance)` 直接传给 SDK 的 `Ruleset`。原始加法函数只接收累计值和当前增量，直接返回新累计值。它不检查累计溢出，也不读取前驱。跳号时内核仍会写入 `sequence_gap`。需要保留事件、连续性判断和业务溢出拒绝时，选择原 `counter`。
