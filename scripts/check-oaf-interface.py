#!/usr/bin/env python3
import pathlib
import re
import sys


def strip_c_comments(text):
    out = []
    i = 0
    state = "code"
    quote = ""
    while i < len(text):
        if state == "code":
            if text.startswith("//", i):
                out.extend("  ")
                i += 2
                state = "line"
            elif text.startswith("/*", i):
                out.extend("  ")
                i += 2
                state = "block"
            elif text[i] in "\"'":
                quote = text[i]
                out.append(text[i])
                i += 1
                state = "string"
            else:
                out.append(text[i])
                i += 1
        elif state == "line":
            if text[i] == "\n":
                out.append("\n")
                state = "code"
            else:
                out.append(" ")
            i += 1
        elif state == "block":
            if text.startswith("*/", i):
                out.extend("  ")
                i += 2
                state = "code"
            else:
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
        else:
            out.append(text[i])
            if text[i] == "\\" and i + 1 < len(text):
                i += 1
                out.append(text[i])
            elif text[i] == quote:
                state = "code"
            i += 1
    return "".join(out)


def strip_inactive_c_branches(text):
    frames = []
    output = []
    for line in text.splitlines(keepends=True):
        active = all(frame[2] for frame in frames)
        directive = line.lstrip()
        if re.match(r"#\s*if\b", directive):
            condition = not re.match(r"#\s*if\s+0\b", directive)
            current = active and condition
            frames.append([active, current, current])
            output.append("\n" if line.endswith("\n") else "")
        elif re.match(r"#\s*else\b", directive) and frames:
            parent, taken, _ = frames[-1]
            current = parent and not taken
            frames[-1][1] = taken or current
            frames[-1][2] = current
            output.append("\n" if line.endswith("\n") else "")
        elif re.match(r"#\s*elif\b", directive) and frames:
            parent, taken, _ = frames[-1]
            current = parent and not taken
            frames[-1][1] = taken or current
            frames[-1][2] = current
            output.append("\n" if line.endswith("\n") else "")
        elif re.match(r"#\s*endif\b", directive) and frames:
            frames.pop()
            output.append("\n" if line.endswith("\n") else "")
        else:
            output.append(line if active else ("\n" if line.endswith("\n") else ""))
    return "".join(output)


def strip_lua_comments(text):
    out = []
    i = 0
    state = "code"
    quote = ""
    long_equals = ""
    while i < len(text):
        if state == "code":
            long_match = re.match(r"--\[(=*)\[", text[i:])
            if long_match:
                long_equals = long_match.group(1)
                out.extend(" " * len(long_match.group(0)))
                i += len(long_match.group(0))
                state = "long"
            elif text.startswith("--", i):
                out.extend("  ")
                i += 2
                state = "line"
            elif text[i] in "\"'":
                quote = text[i]
                out.append(text[i])
                i += 1
                state = "string"
            else:
                out.append(text[i])
                i += 1
        elif state == "line":
            if text[i] == "\n":
                out.append("\n")
                state = "code"
            else:
                out.append(" ")
            i += 1
        elif state == "long":
            if text.startswith("]" + long_equals + "]", i):
                out.extend(" " * (len(long_equals) + 2))
                i += len(long_equals) + 2
                state = "code"
            else:
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
        else:
            out.append(text[i])
            if text[i] == "\\" and i + 1 < len(text):
                i += 1
                out.append(text[i])
            elif text[i] == quote:
                state = "code"
            i += 1
    return "".join(out)


def extract_lua_table(text, start):
    if start >= len(text) or text[start] != "{":
        return None
    depth = 0
    quote = ""
    i = start
    while i < len(text):
        char = text[i]
        if quote:
            if char == "\\":
                i += 2
                continue
            if char == quote:
                quote = ""
        elif char in "\"'":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i], i + 1
        i += 1
    return None


def split_lua_fields(body):
    fields = []
    start = 0
    stack = []
    quote = ""
    pairs = {"}": "{", "]": "[", ")": "("}
    i = 0
    while i < len(body):
        char = body[i]
        if quote:
            if char == "\\":
                i += 2
                continue
            if char == quote:
                quote = ""
        elif char in "\"'":
            quote = char
        elif char in "{[(":
            stack.append(char)
        elif char in "}])":
            if stack and stack[-1] == pairs[char]:
                stack.pop()
        elif char == "," and not stack:
            fields.append(body[start:i])
            start = i + 1
        i += 1
    fields.append(body[start:])
    return fields


def lua_call_apis(text, call_pattern):
    apis = set()
    for match in re.finditer(call_pattern, text, re.DOTALL):
        index = match.end()
        while index < len(text) and text[index].isspace():
            index += 1
        if index >= len(text) or text[index] != ",":
            continue
        index += 1
        while index < len(text) and text[index].isspace():
            index += 1
        extracted = extract_lua_table(text, index)
        if not extracted:
            continue
        body, _ = extracted
        for field in split_lua_fields(body):
            field_match = re.match(r"\s*api\s*=\s*(['\"])(.*?)\1\s*$", field, re.DOTALL)
            if field_match:
                apis.add(field_match.group(2))
    return apis


def fail(message):
    print(f"::error::{message}", file=sys.stderr)
    return 1


def require(pattern, text, message):
    if not re.search(pattern, text, re.DOTALL):
        return fail(message)
    return 0


def main():
    if len(sys.argv) != 3:
        return fail("用法: check-oaf-interface.py <fwx_ubus.c> <oaf_feature.lua>")

    c_text = strip_inactive_c_branches(strip_c_comments(pathlib.Path(sys.argv[1]).read_text()))
    lua_text = strip_lua_comments(pathlib.Path(sys.argv[2]).read_text())

    checks = (
        (r"\bfwx_api_import_feature\s*\(", c_text, "OAF 缺少 feature.bin 导入 API"),
        (r'UBUS_METHOD\s*\(\s*"common"\s*,\s*ubus_handle_common\s*,', c_text, "OAF 主程序缺少 fwx common 方法"),
        (r'UBUS_OBJECT_TYPE\s*\(\s*"fwx"\s*,\s*fwx_object_methods\s*\)', c_text, "OAF 主程序缺少 fwx ubus 对象类型"),
        (r"\bfwx_add_object\s*\(\s*&\s*fwx_object\s*\)\s*;", c_text, "OAF 主程序未通过 fwx_add_object 实际注册 fwx_object"),
    )
    for pattern, text, message in checks:
        status = require(pattern, text, message)
        if status:
            return status

    object_match = re.search(
        r"static\s+struct\s+ubus_object\s+fwx_object\s*=\s*\{(.*?)\}\s*;",
        c_text,
        re.DOTALL,
    )
    if not object_match:
        return fail("OAF 主程序缺少 fwx_object 定义")
    object_body = object_match.group(1)
    for pattern, message in (
        (r'\.name\s*=\s*"fwx"', "OAF fwx_object 的 .name 不是 fwx"),
        (r"\.type\s*=\s*&\s*fwx_object_type", "OAF fwx_object 未绑定 fwx_object_type"),
        (r"\.methods\s*=\s*fwx_object_methods", "OAF fwx_object 未绑定 fwx_object_methods"),
    ):
        status = require(pattern, object_body, message)
        if status:
            return status

    fwx_call = r"util\s*\.\s*ubus\s*\(\s*['\"]fwx['\"]\s*,\s*['\"]common['\"]"
    legacy_call = r"util\s*\.\s*ubus\s*\(\s*['\"]appfilter['\"]\s*,\s*['\"]common['\"]"
    status = require(fwx_call, lua_text, "OAF LuCI 未调用 fwx common，可能与主程序不匹配")
    if status:
        return status
    apis = lua_call_apis(lua_text, fwx_call)
    for api in ("get_feature_info", "import_feature"):
        if api not in apis:
            return fail(f"OAF LuCI 缺少 fwx common 的 {api} 调用")
    if re.search(legacy_call, lua_text, re.DOTALL):
        return fail("OAF LuCI 仍调用旧 appfilter ubus 对象")

    print("OAF 主程序与 LuCI 接口匹配: fwx/common")
    return 0


if __name__ == "__main__":
    sys.exit(main())
