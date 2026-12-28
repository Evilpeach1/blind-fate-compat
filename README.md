# blind-fate-compat

`blind-fate-compat` 帮助把已有的纯 Python 状态逻辑接入 Blind Fate SDK v2。`Reducer` 把只返回新状态的二元函数接入 `Ruleset`；`Adapter` 把 `decode`、`initial`、`advance` 组装成共用 `schema`、`revision` 和 `records` 的 `Decoder` 与 `Ruleset`。

本包只依赖 `blind-fate-sdk>=2.0.0,<=2.0.1`，支持 Python 3.12 和 3.13。发现、持久化和副作用仍由宿主负责。它是 Blind Fate 生态里的独立适配插件，按 SDK 的公开契约与[主项目](https://github.com/Evilpeach1/Blind-Fate)关联。

**许可证：**[MIT](LICENSE) · [Blind Fate 生态全景](https://github.com/Evilpeach1/Blind-Fate/blob/main/docs/ecosystem.md)

## 版本说明

**对外版本为 `blind-fate-compat 0.1.1 · P1`**

`0.1.1` 是本适配器的安装版本。`V2` 是 Blind Fate 的模块接口代际，对应 `blind_fate_sdk.v2`。适配器把应用的计算函数接到这套接口上。模块接口保持 V2 时，SDK 可以独立发布修复版本，本页记录实际验证过的 SDK 版本。

对外名称里的 `P1` 表示插件发布面向 Blind Fate 的 P1 接口代际。适配器实际使用的是 V2 模块接口，安装时只要求 SDK。用于演示装配的示例可以由宿主另外安装 hooks 和 Bridge，这两项不会成为适配器发行包的依赖。

## 安装

独立仓库的 0.1.0 固定在 SDK 2.0.0。0.1.1 支持 Windows CPython 3.12 和 3.13，已分别验证上游 `v0.4.3` 中的 SDK 2.0.0 和 `v0.4.4` 中的 SDK 2.0.1。两种安装都只需要 SDK，内核、hooks 和 Bridge 由需要它们的宿主另行安装。

在本仓库根目录的干净虚拟环境里安装当前源码。以下命令从上游 Git 标签取得依赖，使用旧组合时将 `v0.4.4` 换成 `v0.4.3`。离线安装时可用相应的本地 wheel 路径替换引号内的 Git 依赖。

```powershell
python -m pip install . "blind-fate-sdk @ git+https://github.com/Evilpeach1/Blind-Fate.git@v0.4.4#subdirectory=sdk"
python -m pip check
```

装配时，`Reducer` 和 `Adapter` 通过签名绑定检查位置参数，不会执行回调。使用 `functools.wraps` 时，公布的签名和最外层包装器的签名都必须能接收约定的位置参数。检查不能保证包装器内部正确转发参数或返回符合约定的结果。

## 从未发布的草稿迁移

首发版 `0.1.0` 新增的 `Reducer` 与 `Adapter` 并列，保留现有 `Adapter` 的关键字签名。删除旧的五个回调参数，没有别名或自动转换。旧版生成的局部解码函数无法通过 bridge 的顶层身份检查，手工调用通过也不能证明可以启动 Windows 子进程。

| 草稿参数 | 现在怎样接入 |
| --- | --- |
| `decode_bytes`、`missing`、`rejected` | 写一个顶层 `decode(frame)`，把 `frame.content` 传给原函数。正常值返回 `Reading(value)`，缺测返回 `Reading(None, ("missing",))`，明确非法时抛 `RejectError`。 |
| `initial_state` | 直接传 `initial=business.initial`，该函数无参数并返回初始状态。 |
| `transition` | 二元函数只返回新状态时，直接传给 `Reducer` 的 `reducer` 参数。需要事件或注记时，用顶层 `advance(state, previous, current)` 返回 `Update(state, events, notes)`。 |

解码器始终接收 SDK 的 `Frame`，返回 `Reading`。参数个数相同的 `decode(bytes)` 仍需顶层包装。业务函数返回的 `None` 应按原含义显式映射为缺测或拒绝。不要把普通异常转换成拒绝。空字节串在进入解码器前就会被宿主拒绝，示例用 `b"?"` 表示缺测。业务语义变化时应更新 `revision`，记录类名、字段名或顺序变化时应另开 schema 和记录类型。已有历史保留原定义并用副本重放核对，适配器不会改写旧数据。

## 直接复用二元 reducer

已有 `initial() -> S` 和 `reducer(state, action) -> S` 时，把两个顶层同步纯函数交给 `Reducer`，再把实例传给 SDK 的 `Ruleset.rules`。下面展示如何把它装入 `Ruleset`。业务函数由应用自己的模块提供，模块开发约定见主项目的[插件指南](https://github.com/Evilpeach1/Blind-Fate/blob/main/docs/plugins.md)。

```python
from typing import Never

from blind_fate_compat import Reducer
from blind_fate_sdk.v2 import Ruleset

from . import business


def plain_ruleset() -> Ruleset[int, int, Never]:
    return Ruleset(
        schema="counter.v1",
        revision="plain.v1",
        rules=Reducer(initial=business.initial, reducer=business.advance),
    )
```

在提供者的 `pyproject.toml` 现有 `[project.entry-points."blind_fate.rules.v2"]` 表内追加一行。

```toml
"counter.plain" = "blind_fate_counter.provider:plain_ruleset"
```

宿主显式选择 `connect(source, decoder="counter", rules="counter.plain")`，为它使用独立存档。原来的 `counter` 规则、入口和历史保持原样。两个规则共用同一份契约。

- 构造参数仅限关键字。两个回调分别按 0 和 2 个位置参数检查，必须可从模块顶层导入。不要使用闭包、lambda、绑定方法、异步函数或生成器。
- `advance` 只调用 `reducer(state, current.value)`，将完整返回值当作新状态并包装成 `Update`。返回值必须是内核支持的不可变值，类型与初始状态完全一致。有自定义记录时在 SDK 工厂的 `records` 中声明。
- 业务函数看不到前驱、序号或时间。规则不产生事件或注记，宿主仍会记录 `sequence_gap` 等原因。需要前驱、事件、注记或已有函数返回 `Update` 时，使用下方的 `Adapter`。
- `Reducer` 原样传播异常。显式 `RejectError` 表示业务拒绝，普通规则异常或非法状态会使 Runtime 整批不提交。业务规则是否需要累计溢出检查，由应用自己定义和测试。

## 使用 Adapter 保留事件和前驱逻辑

把业务函数留在应用自己的模块中。下面展示接入方式。函数应保存在可导入模块中，工厂和钩子也要在模块顶层声明。

```python
from blind_fate_compat import Adapter
from blind_fate_hooks.v1 import Contract, hookimpl
from blind_fate_sdk.v2 import Decoder, Frame, Observation, Reading, RejectError, Ruleset, Update

from . import business
from .business import Added, accepts

SCHEMA = "counter.v1"


def decode(frame: Frame) -> Reading[int]:
    if frame.content == b"?":
        return Reading(None, ("missing",))
    amount = business.decode(frame.content)
    if amount is None:
        raise RejectError
    return Reading(amount)


def advance(
    state: int, previous: Observation[int] | None, current: Observation[int]
) -> Update[int, Added]:
    total = business.advance(state, current.value)
    if not accepts(total):
        raise RejectError
    notes = () if previous is None else ("consecutive",)
    return Update(total, (Added(current.value, total),), notes)


adapter = Adapter(
    schema=SCHEMA, revision="v1", records=(Added,),
    decode=decode, initial=business.initial, advance=advance,
)


def decoder() -> Decoder[int]:
    return adapter.decoder()


def ruleset() -> Ruleset[int, int, Added]:
    return adapter.ruleset()


@hookimpl
def get_contract(schema: str) -> Contract:
    return Contract(schema=SCHEMA, accepts=accepts)
```

- `Adapter` 检查三个模块顶层 Python 函数的身份、同步性和位置参数。它把 `decode` 原样交给 SDK，自身的 `initial` 和 `advance` 直接满足 `Rules`。类构造器、lambda、闭包、绑定方法、可调用实例或主脚本中的定义都不是可用回调。异步函数和生成器也不适用。每个工厂必须是顶层、同步、无参函数。SDK 泛型只写在类型注解里；Python 运行时构造 `Reading(4)`，不要写 `Reading[int](4)`。
- `previous` 和 `current` 使用 SDK 的 `Observation`。首条、跳号、中断、拒绝和失败后，`previous` 可以为 `None`。状态类型保持不变，事件和注记使用元组。回调应纯粹且确定，重放时不再调用解码器。
- 把持久化记录声明成顶层 `@dataclass(frozen=True, slots=True)`，直接继承 `object`。所有字段都必须参与初始化，字段值也须递归不可变；不要使用继承、自定义相等逻辑或隐藏字段。把记录放入 `records`。示例的记录为 `Added(amount, total)`。契约校验器 `accepts(value)` 也必须是顶层同步纯函数，返回严格的 `bool`。
- 组合提供者另需 `blind-fate-hooks>=1.1,<2`。在应用自己的 `pyproject.toml` 中声明 `blind_fate.decoder.v2` 和 `blind_fate.rules.v2` 下的入口，以及 `blind_fate.contract.v1` 下与 schema 同名的入口。每组同名入口只能有一个。

编辑发行包的 `pyproject.toml` 时，向已有 entry-point 表追加项目；不要复制并重复声明同一个 `[project.entry-points."..."]` 表。迁移测试要先比较每个输入位置的业务输出、拒绝、Gap 和事件，再比较最终状态。最终状态偶然相同不能证明窗口、去重或连续性逻辑一致。更多模块测试约定见主项目的[插件指南](https://github.com/Evilpeach1/Blind-Fate/blob/main/docs/plugins.md)。

## 安装并验证重启

按上面的安装步骤准备适配器和 SDK。运行下例还需安装应用自己的解码器和规则提供者。旧宿主组合使用内核 0.4.3、SDK 2.0.0、hooks 1.1.0 和 Bridge 2.1.0，新组合使用内核 0.4.4、SDK 2.0.1、hooks 1.1.1 和 Bridge 2.1.1。

下面的宿主代码展示如何查询应用提供的入口并启动运行时。示例中的 `counter` 名称和业务模块由应用提供。保存为独立的 `run_counter.py` 后执行 `python -B run_counter.py`。Windows 的 `spawn` 需要主入口保护。预期输出为 `7 (Added(amount=4, total=7),) 2`，表示累计值、第二条事件和重放条数。

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from blind_fate import Sample, Source
from blind_fate.runtime import Runtime
from blind_fate_bridge import connect, query

if __name__ == "__main__":
    source = Source("run", "local", 0, "counter", "synthetic")
    query("decoder", "counter", api=2)
    query("rules", "counter", api=2)
    plugin = connect(source, decoder="counter", rules="counter")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "counter.db"
        with Runtime(plugin, path) as writer:
            writer.accept(Sample(source, 1, 10, b"3"))
            result = writer.accept(Sample(source, 2, 20, b"4"))
        with Runtime(plugin, path) as restored:
            assert restored.history()[1] == result
            print(restored.snapshot().state, result.events, restored.stats().startup_replay_rows)
```

把示例中的规则查询和 `connect` 的 `rules` 参数都改成 `counter.plain`，使用新的临时目录运行，预期输出为 `7 () 2`。

在本仓库根目录验证源码和测试：

```powershell
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -e . -r requirements-dev.txt "blind-fate-sdk @ git+https://github.com/Evilpeach1/Blind-Fate.git@v0.4.4#subdirectory=sdk"
& .\.venv\Scripts\python.exe -m pytest -q tests
& .\.venv\Scripts\python.exe -m ruff check blind_fate_compat tests
& .\.venv\Scripts\python.exe -m ruff format --check blind_fate_compat tests
& .\.venv\Scripts\python.exe -m mypy --strict blind_fate_compat
```
