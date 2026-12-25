# mechtools

Mechabellum 私有游戏对齐工具链、版本知识库与 Agent Skill / Plugin 仓库。

公开仓库 [`qbisi/mechcore`](https://github.com/qbisi/mechcore) 与 [`qbisi/mechpacks`](https://github.com/qbisi/mechpacks) 对本仓库保持零依赖；有权限的成员在本机侧单向装配使用。

## 仓库分层

| 目录 | 演化频率 | 内容 |
| --- | --- | --- |
| `plugin.json`、`rules/AGENTS.md`、`skills/*/SKILL.md` | 慢变 | Antigravity 原生 Plugin 清单、极简常驻铁律与 5 个通用 Skill（兼容 Codex / T3 Code） |
| `crates/{adapter,protocol,mechtools}` | 慢变 | macOS 实机注入 Adapter（`libmechcore_adapter.dylib`）、探针协议与内部原生后端二进制 |
| `python/mct/`、`pyproject.toml` | 慢变 | 统一 `mct` CLI（`game` / `capture` / `fixtures` / `probe` / `bench` / `decomp` / `rules` / `pack` / `assets` / `corpus` / `check` / `doctor` / `gc`） |
| `docs/tooling/{cli,adapter,session}.md` | 慢变 | `mct` 与 Adapter 协议契约（详见 [`docs/README.md`](docs/README.md)） |
| `docs/game/{GAME_VERSION,rules/,terminology/}` | 快变 | 随游戏版本演进的私有规则参考手册、锚点与自动生成术语表 |

## 新环境一键安装

```sh
gh repo clone qbisi/mechtools ~/mechtools
~/mechtools/scripts/setup.sh
```

`setup.sh` 自动完成：

1. **注册 Agent 集成**：
   - Antigravity：`~/.gemini/config/plugins/mechtools -> ~/mechtools`（整包 Plugin，可在 UI 一键开关）
   - Codex / T3 Code：`~/.agents/skills/<skill> -> ~/mechtools/skills/<skill>`（存在 `~/.codex` 时同步链接）
2. **安装统一入口 `mct`**：以 editable 模式通过 `uv tool install` 安装到 `~/.local/bin/mct`（`git pull` 即生效；资产提取加 `--extras assets,font,render`）。
3. **安装内部原生后端（`mechtools` + `libmechcore_adapter.dylib`）**：默认从私有 GitHub Release（`tools-v*`）下载 macOS arm64 预编译包到 `~/.local/share/mechtools/bin/`，由 `mct` 透明透传调用，零本地 `target/`；无 Release 或开发 `crates/` 时加 `--from-source`（构建产物隔离在 `~/Library/Caches/mechtools/target`）；无游戏的 Linux 环境加 `--skills-only`。
4. **写入 `~/.config/mechtools/config.toml`** 并执行 `mct doctor` 自检。

移除全部本地软链：`~/mechtools/scripts/setup.sh --unlink`。

## 跨仓联调与 `MECHCORE_REV`

- `Cargo.toml` 通过 `git = "https://github.com/qbisi/mechcore", rev = "..."` 钉死核心依赖（与根目录 [`MECHCORE_REV`](MECHCORE_REV) 一致）。
- 需要联调本地未合并的 `mechcore` 改动时，在本地创建 gitignored 的 `.cargo/config.toml`：

```toml
[patch."https://github.com/qbisi/mechcore"]
mechcore-document = { path = "/Users/<you>/mechcore/crates/document" }
mechcore-mcfr = { path = "/Users/<you>/mechcore/crates/mcfr" }
```

## 缓存与 `work/` 维护规则

本地大产物统一位于 `work_root`（由 `~/.config/mechtools/config.toml` 或 `MECHTOOLS_WORK_ROOT` 指定，绝不提交到 Git）：

- **`decomp/<build>/` & `inputs/<build>/`**：仅保留最新 **N 与 N-1** 两版完整反编译；更早版本通过 `mct gc` 瘦身为 ~28 MiB 配置快照（删 `zword/`、`il2cppdumper/`、`index.sqlite`、`inputs/<ver>/` 及历史遗留 `ghidra/`/`cpp2il/`）。
- **`tools/` & `replay/`**：跨版本共享常驻。
- **`fixtures/`**：由 `mct fixtures gc` 按引用回收。
- **`scratch/`**：临时排查目录，默认 14 天 TTL。
- **Rust `target/`**：默认走预编译免构建；本地开发时通过 `mct gc --debug-target` 随时清理 `target/debug`。

```sh
mct gc --dry-run                                        # 盘点空间与可回收项（默认不删除）
mct gc --execute --keep-decomp 2 --keep-configs         # 执行瘦身回收
mct gc --execute --scratch --debug-target --fixtures    # 清理临时产物、debug 构建与过期录制
```

## 知识库维护与双轨 Tag

详见 [`docs/game/README.md`](docs/game/README.md)（文档总导航见 [`docs/README.md`](docs/README.md)）：

- `mct rules status` / `mct rules list` / `mct rules grep <pattern>` / `mct rules show <topic>` / `mct rules anchors` 支持在任意工作区检索与校验规则，并在 `docs/game/GAME_VERSION` 落后于目标 pack 时自动输出 `STALE` 告警。
- **双轨 Tag**：
  - `tools-v<semver>`：工具与预编译二进制发版（本机运行 `scripts/release.sh tools-v<semver>` 上传 macOS arm64 预编译包）；
  - `game-v<GAME_VERSION>`：游戏版本对齐完 `docs/game/` 后的快照标签（不触发 Rust 编译），与 `mechpacks` 的 `mechabellum-v<GAME_VERSION>` 一一对应。
