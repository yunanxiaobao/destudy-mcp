# 🇩🇪 DeStudy MCP & Skill — 德国硕士 DIY 申请数字化工作台

面向 **Claude Code / OpenAI Codex / Cursor / Claude Desktop / Google Antigravity** 的零冷启动 **MCP Server + Agent Skill**。

> 🔗 **架构演进说明（v1 → v2）**：本项目是 [destudy-agent (v1)](https://github.com/yunanxiaobao/destudy-agent) 的 **Agent-Native 轻量化重构版**。
> - **v1 (`destudy-agent`)** 探索了完整的自建 Agent Harness（双引擎手写 ReAct vs LangGraph CRAG、本地 `bge-m3` + `bge-reranker-v2-m3` 跨语言混合检索与三层离线评测）；
> - **v2 (`destudy-mcp`)** 则基于真实高频使用痛点重构了边界：**砍掉 4.5GB 本地模型冷启动与易过期的单校静态网页缓存**，把“当季最新章程细则”交给宿主 Agent 的**实时联网搜索（Live Web Search）**，而将本地 MCP + Skill 聚焦在通用搜索引擎做不到的 **1,611 项目全局 SQL 选校漏斗、确定性学分/绩点/断档计算、英文课程描述生成、以及个人选校 CRM 与动态 TodoList 闭环**。

```mermaid
flowchart LR
    U((Applicant)) <--> HOST["Host Agent\n(Claude Code / Codex / Cursor / Antigravity)"]
    HOST <-->|"1. Candidate Funnel (< 3ms SQL)"| CAT[("destudy.db\n1,611 German M.Sc. Programs")]
    HOST <-->|"2. Verify Latest Statutes"| WEB["Host Live Web Search\n(Official University URLs)"]
    HOST <-->|"3. Deterministic Audit & Templates"| TOOLS["DeStudy Core Tools\nGPA / ECTS / CV / Handbook / Budget"]
    HOST <-->|"4. Persist Shortlist & Checklist"| WS[("user_workspace.db\nProfile + Shortlist CRM + P0-P3 Todos")]
```

---

## 核心能力一览（拒绝伪需求）

| 维度 / 工具 | 类型 | 解决的留德 DIY 核心痛点 |
| :--- | :--- | :--- |
| **`search_programs` / `get_program`** | MCP Tool / SQL | 毫秒级横切筛选全德 **191 所高校 1,611 个英语硕士**（支持方向 `OR` 组合、`0` 学费过滤、冬/夏入学季、城市），输出官网链接供宿主实时核验当季章程 |
| **`analyze_transcript_and_gpa`** | MCP Tool / Math | 支持整张成绩单解析（兼容优/良/中/及格，自动剔除合格/通过与思政体育算出**专业核心课德国绩点**），并利用德国“一位小数截断规则”反推**剩余学分刷进 2.0 / 1.9 所需均分** |
| **`audit_ects_and_modules`** | MCP Tool / Audit | 支持 **`cs`（计算机）/ `ds_ai`（数据与AI）/ `ee_it`（电气电子自动化）/ `me_auto`（机械车辆机电）** 四大方向：同步折算 `180` / `240` ECTS，自动预警**CS 缺自动机与数据结构误填、DS 缺数理统计优化、EE 缺电磁场理论、机械缺热流三门课及工程力学 TM1–TM3 拆分**等头号拒信雷区 |
| **`generate_module_handbook_template`** | MCP Tool / Doc | 针对学校无英文教学大纲、尚未撰写课程描述的同学，一键生成含学时拆分（*Präsenzzeit / Selbststudium*）、ECTS 换算声明、章节框架与**教务签章栏**的标准英文 Markdown 草案 |
| **`validate_cv_timeline`** | MCP Tool / Audit | 校验欧标表格简历（*Tabellarischer Lebenslauf*）从高中毕业至今是否满足 `uni-assist` 严苛的 **无断档（*lückenlos*，无 >2 个月未说明空窗期）** 要求 |
| **`calc_study_budget`** | MCP Tool / Math | 一次算清 12 个月签证自保金（Sperrkonto）、`uni-assist` 阶梯申校费（`75€ + 30€×(n-1)`）、州学费及慕尼黑/德累斯顿/亚琛等不同城市两年真实总开销（EUR & CNY） |
| **`manage_workspace`** | MCP Tool / CRM | 将个人背景与实时联网核验后的选校政策独立持久化至 `data/user_workspace.db`（已加入 `.gitignore`，刷新项目库永不覆盖个人进度） |
| **`manage_todo_plan` / `build_timeline`** | MCP Tool / Plan | 结合最早截止日、VPD 6 周与 APS 12 周提前量及**国内高校寒暑假盖章窗口**，自动生成分优先级 **`P0 未来两周` / `P1 本月` / `P2 网申前` / `P3 签证赴德`** 可打勾待办清单 |
| **[`references/`](./references/)** | Skill Playbooks | **德式反美式煽情动机信（*Motivationsschreiben*）四段式精修规范** + **APS 审核路径判定（统招/专升本/中外合作 `2+2` vs `4+0`）与一对一成绩单模拟技术考官** |

---

## 快速安装与接入

仓库已内置包含 **1,611** 个项目的 `data/destudy.db`（仅 `940 KB`），克隆后**零数据构建步骤，开箱即用**：

```bash
git clone https://github.com/yunanxiaobao/destudy-mcp.git
cd destudy-mcp
uv sync
```

### 1. Claude Code（推荐：MCP + Skill 同时挂载）
```bash
# 挂载 MCP Server
claude mcp add destudy -- uv --directory /ABS/PATH/TO/destudy-mcp run destudy-mcp

# （可选）挂载 Skill SOP 与文书/APS 手册
ln -s /ABS/PATH/TO/destudy-mcp ~/.claude/skills/destudy
```

### 2. Cursor / Claude Desktop (`mcpServers` JSON)
```json
{
  "mcpServers": {
    "destudy": {
      "command": "uv",
      "args": ["--directory", "/ABS/PATH/TO/destudy-mcp", "run", "destudy-mcp"]
    }
  }
}
```

### 3. OpenAI Codex CLI (`~/.codex/config.toml`)
```toml
[mcp_servers.destudy]
command = "uv"
args = ["--directory", "/ABS/PATH/TO/destudy-mcp", "run", "destudy-mcp"]
```

### 4. 纯 CLI 零依赖运行（无需启动 MCP 进程）
核心逻辑全部基于 Python 标准库实现，可直接由任何支持 Bash 的 Agent 调用：
```bash
python scripts/destudy_cli.py --help
python scripts/destudy_cli.py gpa --score 83.6 --current-credits 120 --remaining-credits 35 --target-grade 2.0
```

---

## 维护与测试

```bash
# 运行单元与 MCP stdio 端到端集成测试
uv run --extra dev pytest -v

# （可选）从 DAAD 官方公开接口重拉最新全德英语硕士目录（不会触碰你的个人 user_workspace.db）
uv run --extra pipeline python scripts/refresh_data.py --daad --rebuild
```

## License

[MIT](./LICENSE)
