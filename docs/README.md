# `docs/` — 文档总览

本仓库的文档按**演化周期与职责**分为两层：

| 目录 | 演化周期 | 内容 |
| --- | --- | --- |
| [`tooling/`](tooling/) | 慢变（随 `tools-v*`） | `mct` 原生命令契约（[`cli.md`](tooling/cli.md)）、实机会话生命周期（[`session.md`](tooling/session.md)）与进程内 Adapter 协议（[`adapter.md`](tooling/adapter.md)） |
| [`game/`](game/README.md) | 快变（随 `game-v*`） | 随商业游戏版本演进的私有机制规则手册（[`game/rules/`](game/rules/)）、版本指针（[`game/GAME_VERSION`](game/GAME_VERSION)）与中英文术语/自动生成名称表（[`game/terminology/`](game/terminology/README.md)） |

## 检索与自检命令

- 查询与校验游戏机制规则：`mct rules status` / `list` / `show <topic>` / `grep <pattern>` / `path [topic]` / `anchors`
- 同步或校验自动生成实体名称表：`mct pack terminology --check`
- 校验文档与 Skill 中的相对链接及标题锚点：`mct check docs` / `mct check skills`

## 跨仓库文档位置

为保持公开仓库零反向依赖，以下文档不在本仓库内：

- **中性引擎、文档格式与 MCFR 规范**：位于 `mechcore` 仓库的 `docs/spec/`（如 `docs/spec/document/layout.md`、`docs/spec/document/action.md`、`docs/spec/mcfr/mcfr.md`、`docs/spec/simulation/architecture.md`）。
- **版本化数值目录与实机回归 fixture**：位于 `mechpacks` 仓库的 `packs/mechabellum/data/` 与 `tests/`。
- **Agent 插件常驻铁律与 Skill**：位于仓库根目录的 [`rules/AGENTS.md`](../rules/AGENTS.md) 与 [`skills/`](../skills/)（保留在根目录以保持本仓库为合法 Antigravity 原生 Plugin）。
