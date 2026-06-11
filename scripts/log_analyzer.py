import argparse
import json
import sys
import os
import re
from datetime import datetime, timezone

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(SKILL_DIR, "data")
ANALYSES_FILE = os.path.join(DATA_DIR, "analyses.json")

ERROR_PATTERNS = {
    "python": {
        "traceback_start": r'Traceback \(most recent call last\):',
        "error_line": r'(\w+Error):\s*(.+)',
        "file_line": r'File\s+"([^"]+)",\s*line\s+(\d+),\s*in\s+(\w+)',
        "code_line": r'^\s{4}(.+)$'
    },
    "java": {
        "exception_start": r'(\w+(?:Exception|Error)):\s*(.+)',
        "at_line": r'at\s+([\w.$]+)\((\w+\.java):(\d+)\)',
        "caused_by": r'Caused by:\s*(\w+(?:Exception|Error)):\s*(.+)',
        "stack_frame": r'at\s+([\w.$<>]+)\(([\w.]+):(\d+)\)'
    },
    "javascript": {
        "error_type": r'(\w+(?:Error|Exception)):\s*(.+)',
        "at_line": r'at\s+([\w.<>]+)\s*\(([^:]+):(\d+):(\d+)\)',
        "unhandled": r'UnhandledPromiseRejection(?:Warning)?:?\s*(.+)',
        "enoent": r'Error:\s*(ENOENT|ECONNREFUSED|EACCES|EPERM):\s*(.+)'
    },
    "go": {
        "panic": r'panic:\s*(.+)',
        "nil_deref": r'panic:\s*runtime error:\s*invalid memory address or nil pointer dereference',
        "index_range": r'panic:\s*runtime error:\s*index out of range',
        "goroutine": r'goroutine\s+\d+\s+\[running\]'
    },
    "rust": {
        "panic": r'thread\s+\'[^\']+\'\s+panicked\s+at\s+[\'"](.+)[\'"]',
        "error": r'error\[(E\d+)\]:\s*(.+)',
        "unwrap": r'called\s+`Result::unwrap\(\)`\s+on\s+an\s+`Err`\s+value'
    }
}

SEVERITY_MAP = {
    "TypeError": "medium",
    "ValueError": "medium",
    "KeyError": "low",
    "IndexError": "low",
    "AttributeError": "medium",
    "ImportError": "high",
    "ModuleNotFoundError": "high",
    "RuntimeError": "high",
    "ZeroDivisionError": "low",
    "FileNotFoundError": "medium",
    "PermissionError": "high",
    "NullPointerException": "high",
    "ClassCastException": "medium",
    "StackOverflowError": "critical",
    "OutOfMemoryError": "critical",
    "ReferenceError": "medium",
    "SyntaxError": "high",
    "RangeError": "low"
}

COMMON_FIXES = {
    "TypeError": {
        "description": "类型错误，操作数类型不匹配",
        "suggestions": ["检查变量类型是否正确", "添加类型转换", "使用type()检查变量类型"]
    },
    "ValueError": {
        "description": "值错误，传入了不合法的值",
        "suggestions": ["检查输入值范围", "添加输入验证", "使用try-except捕获异常"]
    },
    "KeyError": {
        "description": "键错误，字典中不存在指定的键",
        "suggestions": ["使用dict.get()方法", "检查键是否存在", "使用in操作符预检查"]
    },
    "NullPointerException": {
        "description": "空指针异常，访问了null对象",
        "suggestions": ["添加null检查", "使用Optional类", "初始化变量"]
    },
    "ImportError": {
        "description": "导入错误，无法导入模块",
        "suggestions": ["检查模块是否安装", "确认模块名称拼写", "检查Python路径配置"]
    },
    "FileNotFoundError": {
        "description": "文件未找到",
        "suggestions": ["检查文件路径是否正确", "确认文件是否存在", "使用os.path.exists()预检查"]
    }
}


def load_analyses():
    if not os.path.exists(ANALYSES_FILE):
        return {"analyses": []}
    with open(ANALYSES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_analyses(data):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(ANALYSES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def generate_id():
    now = datetime.now(timezone.utc)
    return f"analysis_{now.strftime('%Y%m%d_%H%M%S')}"


def detect_language(log_text):
    if re.search(r'Traceback|Error:\s|def\s|import\s|raise\s', log_text):
        if re.search(r'at\s+[\w.$]+\([\w.]+:\d+\)', log_text):
            return "java"
        return "python"
    if re.search(r'at\s+[\w.<>]+\([^:]+:\d+:\d+\)', log_text):
        return "javascript"
    if re.search(r'panic:|goroutine\s+\d+', log_text):
        return "go"
    if re.search(r'thread\s+\'[^\']+\'\s+panicked|error\[E\d+\]', log_text):
        return "rust"
    return "unknown"


def parse_python_error(log_text):
    result = {"error_type": "Unknown", "error_message": "", "stack_trace": [], "language": "python"}
    patterns = ERROR_PATTERNS["python"]

    error_match = re.findall(patterns["error_line"], log_text)
    if error_match:
        last_error = error_match[-1]
        result["error_type"] = last_error[0]
        result["error_message"] = last_error[1]

    file_matches = re.findall(patterns["file_line"], log_text)
    for fm in file_matches:
        result["stack_trace"].append({
            "file": fm[0],
            "line": int(fm[1]),
            "function": fm[2]
        })

    if result["stack_trace"]:
        top = result["stack_trace"][0]
        result["stack_trace_summary"] = {
            "file": top["file"],
            "line": top["line"],
            "function": top["function"]
        }

    return result


def parse_java_error(log_text):
    result = {"error_type": "Unknown", "error_message": "", "stack_trace": [], "language": "java"}
    patterns = ERROR_PATTERNS["java"]

    exc_match = re.search(patterns["exception_start"], log_text)
    if exc_match:
        result["error_type"] = exc_match.group(1)
        result["error_message"] = exc_match.group(2)

    caused_match = re.search(patterns["caused_by"], log_text)
    if caused_match:
        result["root_cause_exception"] = caused_match.group(1)
        result["root_cause_message"] = caused_match.group(2)

    at_matches = re.findall(patterns["at_line"], log_text)
    for am in at_matches:
        result["stack_trace"].append({
            "method": am[0],
            "file": am[1],
            "line": int(am[2])
        })

    return result


def parse_js_error(log_text):
    result = {"error_type": "Unknown", "error_message": "", "stack_trace": [], "language": "javascript"}
    patterns = ERROR_PATTERNS["javascript"]

    error_match = re.search(patterns["error_type"], log_text)
    if error_match:
        result["error_type"] = error_match.group(1)
        result["error_message"] = error_match.group(2)

    unhandled_match = re.search(patterns["unhandled"], log_text)
    if unhandled_match:
        result["error_type"] = "UnhandledPromiseRejection"
        result["error_message"] = unhandled_match.group(1)

    enoent_match = re.search(patterns["enoent"], log_text)
    if enoent_match:
        result["error_type"] = enoent_match.group(1)
        result["error_message"] = enoent_match.group(2)

    at_matches = re.findall(patterns["at_line"], log_text)
    for am in at_matches:
        result["stack_trace"].append({
            "function": am[0],
            "file": am[1],
            "line": int(am[2]),
            "column": int(am[3])
        })

    return result


def parse_go_error(log_text):
    result = {"error_type": "Unknown", "error_message": "", "stack_trace": [], "language": "go"}
    patterns = ERROR_PATTERNS["go"]

    nil_match = re.search(patterns["nil_deref"], log_text)
    if nil_match:
        result["error_type"] = "nil_pointer_dereference"
        result["error_message"] = "nil pointer dereference"

    index_match = re.search(patterns["index_range"], log_text)
    if index_match:
        result["error_type"] = "index_out_of_range"
        result["error_message"] = "index out of range"

    panic_match = re.search(patterns["panic"], log_text)
    if panic_match and not nil_match and not index_match:
        result["error_type"] = "panic"
        result["error_message"] = panic_match.group(1)

    return result


def parse_rust_error(log_text):
    result = {"error_type": "Unknown", "error_message": "", "stack_trace": [], "language": "rust"}
    patterns = ERROR_PATTERNS["rust"]

    panic_match = re.search(patterns["panic"], log_text)
    if panic_match:
        result["error_type"] = "panic"
        result["error_message"] = panic_match.group(1)

    error_match = re.search(patterns["error"], log_text)
    if error_match:
        result["error_type"] = error_match.group(1)
        result["error_message"] = error_match.group(2)

    unwrap_match = re.search(patterns["unwrap"], log_text)
    if unwrap_match:
        result["error_type"] = "unwrap_error"
        result["error_message"] = "Called unwrap() on Err value"

    return result


def analyze_error(parsed, log_text):
    error_type = parsed.get("error_type", "Unknown")
    severity = SEVERITY_MAP.get(error_type, "medium")

    fix_info = COMMON_FIXES.get(error_type, {
        "description": f"{error_type}错误",
        "suggestions": ["查看错误信息定位问题", "检查相关代码逻辑", "搜索错误信息获取解决方案"]
    })

    fix_suggestions = []
    for i, suggestion in enumerate(fix_info.get("suggestions", [])):
        fix_suggestions.append({
            "description": suggestion,
            "confidence": "high" if i == 0 else "medium"
        })

    if parsed.get("stack_trace"):
        top = parsed["stack_trace"][0]
        if "function" in top:
            fix_suggestions.append({
                "description": f"检查 {top['file']} 第{top.get('line', '?')}行的 {top['function']} 函数",
                "confidence": "high"
            })

    analysis = {
        "error_type": error_type,
        "error_message": parsed.get("error_message", ""),
        "severity": severity,
        "language": parsed.get("language", "unknown"),
        "root_cause": fix_info.get("description", ""),
        "stack_trace": parsed.get("stack_trace", []),
        "fix_suggestions": fix_suggestions,
        "raw_log": log_text[:5000]
    }

    if parsed.get("stack_trace_summary"):
        analysis["stack_trace_summary"] = parsed["stack_trace_summary"]

    return analysis


def cmd_init(args):
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(ANALYSES_FILE):
        save_analyses({"analyses": []})
        return {"success": True, "message": "初始化完成"}
    return {"success": True, "message": "数据文件已存在"}


def cmd_analyze(args):
    log_text = ""

    if args.text:
        log_text = args.text
    elif args.file:
        if not os.path.exists(args.file):
            return {"success": False, "error": f"文件不存在: {args.file}"}
        try:
            with open(args.file, "r", encoding="utf-8") as f:
                log_text = f.read()
        except UnicodeDecodeError:
            try:
                with open(args.file, "r", encoding="gbk") as f:
                    log_text = f.read()
            except Exception as e:
                return {"success": False, "error": f"文件读取失败: {str(e)}"}
    else:
        return {"success": False, "error": "请提供日志内容 (--text) 或文件路径 (--file)"}

    if not log_text.strip():
        return {"success": False, "error": "日志内容为空"}

    language = args.language or detect_language(log_text)

    parsers = {
        "python": parse_python_error,
        "java": parse_java_error,
        "javascript": parse_js_error,
        "go": parse_go_error,
        "rust": parse_rust_error
    }

    parser_func = parsers.get(language)
    if parser_func:
        parsed = parser_func(log_text)
    else:
        parsed = {"error_type": "Unknown", "error_message": log_text[:200], "stack_trace": [], "language": language}

    analysis = analyze_error(parsed, log_text)
    analysis["id"] = generate_id()
    analysis["created_at"] = datetime.now(timezone.utc).isoformat()

    if args.depth == "deep":
        analysis["deep_analysis"] = {
            "error_frequency": "首次出现",
            "related_patterns": [],
            "impact_assessment": f"严重程度: {analysis['severity']}",
            "recommended_actions": [s["description"] for s in analysis["fix_suggestions"]]
        }

    data = load_analyses()
    data["analyses"].append(analysis)
    save_analyses(data)

    return {"success": True, "analysis": analysis}


def cmd_list(args):
    data = load_analyses()
    analyses = data.get("analyses", [])
    result = []
    for a in analyses:
        result.append({
            "id": a["id"],
            "error_type": a.get("error_type", ""),
            "severity": a.get("severity", ""),
            "language": a.get("language", ""),
            "created_at": a.get("created_at", "")
        })
    return {"success": True, "total": len(result), "analyses": result}


def cmd_view(args):
    data = load_analyses()
    for a in data.get("analyses", []):
        if a["id"] == args.id:
            return {"success": True, "analysis": a}
    return {"success": False, "error": f"分析记录不存在: {args.id}"}


def cmd_search(args):
    data = load_analyses()
    keyword = args.keyword.lower()
    results = []
    for a in data.get("analyses", []):
        if (keyword in a.get("error_type", "").lower() or
            keyword in a.get("error_message", "").lower() or
            keyword in a.get("raw_log", "").lower()):
            results.append(a)
    return {"success": True, "keyword": args.keyword, "total": len(results), "results": results}


def cmd_stats(args):
    data = load_analyses()
    analyses = data.get("analyses", [])

    if not analyses:
        return {"success": True, "message": "暂无分析记录", "stats": {}}

    type_counts = {}
    severity_counts = {}
    language_counts = {}

    for a in analyses:
        et = a.get("error_type", "Unknown")
        type_counts[et] = type_counts.get(et, 0) + 1
        sev = a.get("severity", "unknown")
        severity_counts[sev] = severity_counts.get(sev, 0) + 1
        lang = a.get("language", "unknown")
        language_counts[lang] = language_counts.get(lang, 0) + 1

    sorted_types = sorted(type_counts.items(), key=lambda x: x[1], reverse=True)

    return {
        "success": True,
        "stats": {
            "total_analyses": len(analyses),
            "by_error_type": dict(sorted_types[:10]),
            "by_severity": severity_counts,
            "by_language": language_counts,
            "most_common_error": sorted_types[0][0] if sorted_types else None
        }
    }


def cmd_delete(args):
    data = load_analyses()
    original_len = len(data["analyses"])
    data["analyses"] = [a for a in data["analyses"] if a["id"] != args.id]
    if len(data["analyses"]) < original_len:
        save_analyses(data)
        return {"success": True, "message": f"分析记录已删除: {args.id}"}
    return {"success": False, "error": f"分析记录不存在: {args.id}"}


def main():
    parser = argparse.ArgumentParser(description="错误日志智能解析")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("init")

    analyze_p = subparsers.add_parser("analyze")
    analyze_p.add_argument("--text", default=None)
    analyze_p.add_argument("--file", default=None)
    analyze_p.add_argument("--language", choices=["python", "java", "javascript", "go", "rust"], default=None)
    analyze_p.add_argument("--depth", choices=["normal", "deep"], default="normal")

    subparsers.add_parser("list")

    view_p = subparsers.add_parser("view")
    view_p.add_argument("--id", required=True)

    search_p = subparsers.add_parser("search")
    search_p.add_argument("--keyword", required=True)

    subparsers.add_parser("stats")

    del_p = subparsers.add_parser("delete")
    del_p.add_argument("--id", required=True)

    args = parser.parse_args()

    try:
        if args.command == "init":
            result = cmd_init(args)
        elif args.command == "analyze":
            result = cmd_analyze(args)
        elif args.command == "list":
            result = cmd_list(args)
        elif args.command == "view":
            result = cmd_view(args)
        elif args.command == "search":
            result = cmd_search(args)
        elif args.command == "stats":
            result = cmd_stats(args)
        elif args.command == "delete":
            result = cmd_delete(args)
        else:
            parser.print_help()
            return

        print(json.dumps(result, ensure_ascii=False, indent=2))

    except Exception as e:
        print(json.dumps({"success": False, "error": str(e)}, ensure_ascii=False, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
