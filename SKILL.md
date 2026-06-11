---
name: error-log-analyzer
description: 错误日志智能解析工具。自动解析错误日志，识别错误类型、提取关键信息、分析根因、提供修复建议。支持多种日志格式和编程语言。当用户需要分析错误日志、排查bug、解析报错信息时触发。
---

# 错误日志智能解析

## 概述

本skill帮助用户快速解析和理解错误日志，自动识别错误类型、提取关键堆栈信息、分析可能根因，并提供修复建议。

**核心能力：**
- 多语言错误日志解析（Python/Java/Node/Go/Rust等）
- 错误类型自动识别与分类
- 堆栈信息智能提取
- 根因分析与推理
- 修复建议生成
- 错误模式识别（重复错误、关联错误）
- 历史错误记录与统计

---

## 快速命令参考

所有操作通过 `scripts/log_analyzer.py` 脚本执行。

### 初始化
```bash
python scripts/log_analyzer.py init
```

### 日志分析
```bash
# 分析粘贴的日志
python scripts/log_analyzer.py analyze --text "Traceback (most recent call last)..."

# 从文件分析
python scripts/log_analyzer.py analyze --file "error.log"

# 指定语言
python scripts/log_analyzer.py analyze --text "..." --language python

# 指定分析深度
python scripts/log_analyzer.py analyze --text "..." --depth deep
```

### 历史管理
```bash
# 列出历史分析
python scripts/log_analyzer.py list

# 查看分析详情
python scripts/log_analyzer.py view --id analysis_xxx

# 搜索历史错误
python scripts/log_analyzer.py search --keyword "TypeError"

# 统计错误模式
python scripts/log_analyzer.py stats

# 删除记录
python scripts/log_analyzer.py delete --id analysis_xxx
```

---

## 数据存储结构

```
data/
└── analyses.json         # 分析记录存储
```

### analyses.json 格式

```json
{
  "analyses": [
    {
      "id": "analysis_001",
      "created_at": "2024-01-07T10:00:00Z",
      "language": "python",
      "error_type": "TypeError",
      "error_message": "unsupported operand type(s) for +: 'int' and 'str'",
      "severity": "medium",
      "root_cause": "尝试将整数和字符串进行加法运算",
      "stack_trace": {
        "file": "app.py",
        "line": 42,
        "function": "calculate_total",
        "code": "total = price + quantity"
      },
      "related_errors": [],
      "fix_suggestions": [
        {
          "description": "确保quantity为整数类型",
          "code_fix": "total = price + int(quantity)",
          "confidence": "high"
        }
      ],
      "raw_log": "Traceback..."
    }
  ]
}
```

---

## 支持的错误类型

### Python
- TypeError, ValueError, KeyError, IndexError
- AttributeError, ImportError, ModuleNotFoundError
- RuntimeError, StopIteration, ZeroDivisionError
- FileNotFoundError, PermissionError
- 自定义异常

### Java
- NullPointerException, ClassCastException
- ArrayIndexOutOfBoundsException
- SQLException, IOException
- IllegalArgumentException
- StackOverflowError, OutOfMemoryError

### JavaScript/Node
- TypeError, ReferenceError, SyntaxError
- RangeError, URIError
- UnhandledPromiseRejection
- ENOENT, ECONNREFUSED

### Go
- panic: runtime error
- nil pointer dereference
- index out of range

### 通用
- OOM (Out of Memory)
- Stack Overflow
- Timeout
- Connection Refused
- Permission Denied

---

## 工作流程

### 流程一：交互式分析

```
用户: 帮我分析这个报错
     Traceback (most recent call last):
       File "app.py", line 42, in calculate_total
         total = price + quantity
     TypeError: unsupported operand type(s) for +: 'int' and 'str'

AI: 🔍 正在分析错误日志...

    ✅ 分析完成！

    ## 🔴 错误分析报告
    
    ### 基本信息
    | 项目 | 详情 |
    |------|------|
    | 错误类型 | TypeError |
    | 严重程度 | 中等 |
    | 语言 | Python |
    | 文件 | app.py |
    | 行号 | 42 |
    | 函数 | calculate_total |
    
    ### 错误描述
    尝试将整数（int）和字符串（str）进行加法运算。
    变量 `price` 是整数类型，而 `quantity` 是字符串类型。
    
    ### 根因分析
    `quantity` 变量的值来自字符串输入（如用户输入或配置文件），
    未经类型转换直接参与了数值运算。
    
    ### 🔧 修复建议
    
    **方案1（推荐）- 类型转换**
    ```python
    # 修改前
    total = price + quantity
    
    # 修改后
    total = price + int(quantity)
    ```
    置信度：⭐⭐⭐ 高
    
    **方案2 - 输入验证**
    ```python
    try:
        quantity = int(quantity)
        total = price + quantity
    except ValueError:
        raise ValueError(f"无效的数量值: {quantity}")
    ```
    置信度：⭐⭐⭐ 高
    
    ### 💡 预防建议
    1. 在函数入口添加类型检查
    2. 使用类型注解标注参数类型
    3. 对外部输入进行统一类型转换
    
    ---
    是否需要保存此分析？
```

### 流程二：批量日志分析

```bash
python scripts/log_analyzer.py analyze --file "app.log" --depth deep
```

---

## 意图识别

| 意图 | 触发关键词 | 映射命令 |
|------|-----------|---------|
| 分析错误 | "分析报错"、"这个错误什么意思"、"帮我看看这个bug" | `analyze` |
| 查看历史 | "之前的错误分析"、"历史报错记录" | `list` |
| 统计模式 | "常见错误"、"错误统计"、"错误模式" | `stats` |

---

## 错误处理

```
# 日志内容为空
AI: ⚠️ 请提供需要分析的错误日志内容。

# 无法识别语言
AI: ⚠️ 无法自动识别编程语言。
    请指定语言类型：python / java / javascript / go / rust

# 日志格式不标准
AI: ⚠️ 日志格式不标准，尝试通用模式解析...
    如果解析结果不准确，请提供更完整的日志信息。
```

---

## 依赖

- Python >= 3.8
- 无需额外第三方库

## 许可证

MIT License
