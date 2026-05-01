# Fabric Chaincode Test Agent

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-green.svg)](LICENSE)
[![CI](https://github.com/user/fabric-chaincode-test-agent/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)

AI-powered automated testing agent for Hyperledger Fabric chaincode. Analyzes chaincode business logic through deep AI reasoning, automatically generates comprehensive Go test code, runs tests via Docker, and produces detailed coverage reports.

**中文** | [English](#english)

---

## 功能特性

- **AI 长链推理分析**: 深度解析链码业务逻辑、接口定义和分支条件，自动设计覆盖所有路径的测试用例
- **自动测试代码生成**: 基于分析结果生成符合 Go 社区最佳实践的表格驱动测试代码（table-driven tests），使用 Fabric 官方 MockStub
- **Docker 集成测试**: 自动通过 Docker 启动 Fabric 测试网络，运行测试并收集覆盖率数据
- **覆盖率报告**: 生成 Markdown 和 HTML 格式的详细测试报告，标注未覆盖代码路径
- **多 AI 后端**: 支持 OpenAI (GPT-4o)、Anthropic Claude、Ollama 本地模型，可自由切换
- **CLI 工具**: 命令行一键分析、生成、测试、报告

### 实际效果

已在 3 个供应链溯源链码项目中应用：

| 指标 | 使用前 | 使用后 | 提升 |
|------|--------|--------|------|
| 测试覆盖率 | ~45% | ~92% | +47% |
| 测试编写时间 | ~8h | ~2.5h | -70% |
| 回归测试成本 | 手动 | 自动化 | - |

## 快速开始

### 安装

```bash
git clone https://github.com/your-username/fabric-chaincode-test-agent.git
cd fabric-chaincode-test-agent
pip install -e .
```

### 配置

创建配置文件 `config.yaml`:

```yaml
ai_backend: openai        # openai | claude | local
model: gpt-4o             # 或 claude-sonnet-4-20250514, llama3
api_key: "your-api-key"
temperature: 0.2
max_tokens: 8192
```

或使用环境变量:

```bash
export FCTA_AI_BACKEND=openai
export FCTA_API_KEY=your-api-key
export FCTA_MODEL=gpt-4o
```

### 使用

```bash
# 分析链码并展示测试用例设计
fcta analyze ./examples/supply_chain/chaincode.go -c config.yaml

# 生成 Go 测试代码
fcta generate ./examples/supply_chain/chaincode.go -o test_generated.go -c config.yaml

# 一键运行完整测试流程（分析 → 生成 → 测试 → 报告）
fcta run ./examples/supply_chain/chaincode.go -c config.yaml

# 从现有覆盖率文件生成报告
fcta report coverage.out -o report.md --threshold 85
```

## 架构

```
┌─────────────────────────────────────────────────────────────┐
│                    ChaincodeTestAgent                        │
├─────────────┬──────────────┬───────────────┬────────────────┤
│  Analyzer   │  Generator   │ Docker Runner │ Coverage/Report│
│             │              │               │                │
│ • AST 解析  │ • Go 代码生成 │ • Docker SDK  │ • 覆盖率解析   │
│ • AI 推理   │ • MockStub   │ • 测试执行    │ • MD/HTML 报告 │
│ • 用例设计  │ • 表格驱动   │ • 超时控制    │ • 阈值检查     │
└──────┬──────┴──────┬───────┴───────┬───────┴───────┬────────┘
       │             │               │               │
       ▼             ▼               ▼               ▼
┌─────────────────────────────────────────────────────────────┐
│                    AI Backend Layer                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │ OpenAI GPT-4o│  │ Claude Sonnet│  │ Ollama Local │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
└─────────────────────────────────────────────────────────────┘
```

## 测试流程

```
1. 读取链码源码  →  2. AI 分析逻辑  →  3. 设计测试用例
       ↓                                      ↓
   AST 静态分析                          分支覆盖矩阵
       ↓                                      ↓
4. 生成 Go 测试代码  →  5. Docker 运行测试  →  6. 收集覆盖率
       ↓                                      ↓
   MockStub 模式                        go tool cover
       ↓                                      ↓
                7. 生成测试报告 (MD/HTML)
```

## 示例

### 供应链溯源链码

`examples/supply_chain/` 包含一个完整的供应链溯源链码，实现了：

- 产品注册（createProduct）
- 产品查询（queryProduct）
- 产品转移（transferProduct）
- 状态更新（updateStatus）
- 历史记录查询（getHistory）

生成的测试代码自动覆盖所有成功/失败/边界场景：

```go
func TestCreateProduct(t *testing.T) {
    testCases := []struct {
        name           string
        args           [][]byte
        expectStatus   int
        expectContains string
    }{
        {"CreateProduct_Success", [][]byte{...}, shim.OK, "P001"},
        {"CreateProduct_MissingArgs", [][]byte{...}, shim.ERROR, "Invalid number"},
        {"CreateProduct_EmptyID", [][]byte{...}, shim.ERROR, "cannot be empty"},
        // ...
    }
}
```

## 配置参考

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `ai_backend` | `openai` | AI 后端：openai / claude / local |
| `model` | `gpt-4o` | 模型名称 |
| `api_key` | `""` | API 密钥（local 后端不需要） |
| `base_url` | `""` | 自定义 API 地址 |
| `temperature` | `0.2` | 推理温度（越低越确定） |
| `max_tokens` | `8192` | 最大输出 token 数 |
| `docker.timeout_seconds` | `300` | Docker 测试超时（秒） |
| `coverage.threshold_percent` | `80` | 覆盖率阈值（百分比） |
| `output.test_file_suffix` | `_generated_test.go` | 生成文件后缀 |
| `output.report_format` | `markdown` | 报告格式：markdown / html |

## 支持的场景

- 供应链溯源（Supply Chain Traceability）
- 政务数据共享（Government Data Sharing）
- 企业资产登记（Enterprise Asset Registry）
- 产品防伪验证（Product Authenticity）
- 食品溯源（Food Traceability）
- 任何基于 Hyperledger Fabric 的 Go 链码

---

<a name="english"></a>
## English Documentation

### What It Does

This tool uses AI to automatically test Hyperledger Fabric chaincode:

1. **Analyze** — Parses chaincode source (AST + AI reasoning) to understand all functions, branches, and business rules
2. **Design** — AI designs comprehensive test cases covering every branch and edge case
3. **Generate** — Produces idiomatic Go test code using table-driven tests and Fabric's MockStub
4. **Execute** — Runs tests via Docker, collects coverage profiles
5. **Report** — Generates Markdown/HTML coverage reports with uncovered path annotations

### Requirements

- Python 3.9+
- Go 1.21+ (for running generated tests)
- Docker (optional, for containerized test execution)

### Installation

```bash
pip install -e .
```

### Quick Usage

```bash
# Analyze chaincode
fcta analyze ./path/to/chaincode.go

# Generate tests
fcta generate ./path/to/chaincode.go -o chaincode_test.go

# Run full pipeline
fcta run ./path/to/chaincode.go
```

## License

Apache License 2.0 — see [LICENSE](LICENSE)
