# `docs/game/` — 游戏版本私有知识库

本目录承载随商业游戏版本演进的私有规则与术语表，与工具代码（`crates/`、`python/`、`skills/`）及工具契约（[`docs/tooling/`](../tooling/)）在生命周期上解耦：

- [`GAME_VERSION`](GAME_VERSION)：单行版本指针，记录当前 `rules/` 与 `terminology/` 已核验对齐的游戏版本。
- [`rules/`](rules/)：面向人类与 Agent 的精炼机制参考手册，每篇以 `## 锚点` 结尾，供 `mct rules anchors` 监测底层实现漂移。
- [`terminology/`](terminology/README.md)：中英文术语与全自动生成的实体名称表（`<!-- names: <kind> -->`，由 `mct pack terminology` 从 `mechpacks/packs/mechabellum/data/` 生成）。

## 维护纪律

1. **新鲜度校验**：任何跨工作区查询均通过 `mct rules <status|list|grep|show|path|anchors>` 进行；若 `docs/game/GAME_VERSION` 落后于目标 `mechpacks` 或已安装游戏，工具会显式输出 `STALE` 告警。
2. **最小漂移表面积**：数值留在 `mechpacks/packs/mechabellum/data/`，fixture 清单留在 `mechpacks/tests/`，名称表留在 `docs/game/terminology/`；`docs/game/rules/` 只记录机制语义、边界与 `## 锚点`。
3. **锚点分级刷新**：版本升级时运行 `mct rules anchors --since <OLD>`：
   - `[RED]`（符号消失或声明变更）：升级必改项；
   - `[YELLOW]`（仅 arm64 指令流变化）：抽查 `mct decomp query c <Symbol> --since <OLD>` 确认是否属于功能变化；
   - `[GREEN]`（零变化）：跳过不查。
4. **双轨 Tag**：`tools-v<semver>` 负责工具与预编译二进制发版；`game-v<GAME_VERSION>` 负责每次游戏版本对齐完本目录后的不可变快照，与 `mechpacks` 的 `mechabellum-v<GAME_VERSION>` 一一对应。
