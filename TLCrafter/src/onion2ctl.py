import re
import json


# ==========================================
# Part 1: 解析 (Parsing)
# ==========================================

def split_arguments(expression):
    """
    将操作符后的参数部分分割成列表，正确处理嵌套括号。
    增加逻辑：忽略引号内的括号和空格，防止错误分割。
    """
    arguments = []
    current_arg = []
    bracket_level = 0
    in_quote = False
    quote_char = None

    for char in expression:
        # 1. 引号状态处理
        if char in ['"', "'"]:
            if not in_quote:
                in_quote = True
                quote_char = char
            elif char == quote_char:
                in_quote = False
            current_arg.append(char)
            continue

        # 2. 如果在引号内，直接追加字符，不处理括号逻辑
        if in_quote:
            current_arg.append(char)
            continue

        # 3. 常规括号层级逻辑
        if char == '(':
            bracket_level += 1
            current_arg.append(char)
        elif char == ')':
            bracket_level -= 1
            current_arg.append(char)
            if bracket_level == 0:  # End of a complete argument
                arguments.append(''.join(current_arg).strip())
                current_arg = []
        elif char.isspace() and bracket_level == 0:
            if current_arg:  # Add argument when outside parentheses
                arguments.append(''.join(current_arg).strip())
                current_arg = []
        else:
            current_arg.append(char)

    # Add the last argument if it exists
    if current_arg:
        arguments.append(''.join(current_arg).strip())

    return arguments


def clean_atomic_content(text):
    """
    清洗 Atomic 内容：移除换行符，压缩多余空格。
    解决 Mermaid 语法错误和公式格式问题的根源。
    """
    if not text:
        return ""
    # 将换行符、制表符替换为空格
    text = text.replace('\n', ' ').replace('\r', '').replace('\t', ' ')
    # 将连续多个空格合并为一个
    return re.sub(r'\s+', ' ', text).strip()


def parse_onion_ctl_structure(expression):
    """
    解析 OnionCTL 表达式字符串并将其转换为嵌套的字典结构。
    """
    expression = expression.strip()

    # -------------------------------------------------------
    # 2. Base Case: 匹配结构化的原子命题 (Atomic Proposition)
    # -------------------------------------------------------

    # 优先检查 Atomic，因为它是叶子节点
    # 使用正则判断是否是 Atomic 节点，兼容 (Atomic: ...) 和 (Atomic ...)
    if re.match(r"^\(\s*Atomic\b", expression):

        # 模式 A: (Atomic: "内容")
        new_format_match = re.search(r'^\(Atomic:\s*"(.*?)"\s*\)$', expression, re.DOTALL)
        if new_format_match:
            raw_content = new_format_match.group(1)
            return {"Atomic": clean_atomic_content(raw_content)}

        # 模式 B: (Atomic: { ... }) 旧字典格式
        content_match = re.search(r"\(Atomic:\s*\{(.*?)\}\s*\)", expression, re.DOTALL)
        if content_match:
            content_str = content_match.group(1)

            def extract_field(field_name, text):
                pattern = re.compile(rf"[\"']?{field_name}[\"']?\s*:\s*[\"'](.*?)[\"'](?:,|$)", re.IGNORECASE)
                m = pattern.search(text)
                return m.group(1) if m else ""

            var = extract_field("Var", content_str)
            rel = extract_field("Rel", content_str)
            formula = extract_field("Formula", content_str)

            # 拼接并清洗
            flat_formula = f"{var} {rel} {formula}"
            return {"Atomic": clean_atomic_content(flat_formula)}

        # 模式 C: (Atomic: 无引号内容) 保底处理
        # 警告：这可能误伤括号不匹配的情况，放在最后
        fallback_match = re.search(r"\(Atomic:\s*(.*)\)", expression, re.DOTALL)
        if fallback_match:
            raw_content = fallback_match.group(1).strip('" ')
            return {"Atomic": clean_atomic_content(raw_content)}

    # -------------------------------------------------------
    # 3. Recursive Step: 匹配常规操作符 (A, E, G, F, Implies, etc.)
    # -------------------------------------------------------
    # 匹配 (Operator Arg1 Arg2...)
    # \w+ 匹配操作符，\s+ 确保后面有空格分隔
    match = re.match(r"^\((\w+)\s+(.*)\)$", expression, re.DOTALL)
    if match:
        operator = match.group(1)
        rest = match.group(2)

        # 递归分割参数
        arguments = split_arguments(rest)

        if len(arguments) == 1:
            return {operator: parse_onion_ctl_structure(arguments[0])}
        else:
            return {operator: [parse_onion_ctl_structure(arg) for arg in arguments]}

    # 如果以上都无法解析，说明格式有问题或只是一个纯字符串（极少情况）
    # 返回原字符串作为保底，防止程序崩溃，但在前端可能会显示异常
    if expression:
        return expression

    raise ValueError(f"Invalid OnionCTL expression: {expression}")


# ==========================================
# Part 2: 转换 (Translation)
# ==========================================

def format_atomic_proposition(ap_dict):
    """
    将原子命题字典转换为字符串形式。
    """
    com = ap_dict.get("Com", "")
    var = ap_dict.get("Var", "")
    rel = ap_dict.get("Rel", "==")
    val = ap_dict.get("Formula", "")

    lhs = f"{com}_{var}" if com and com.lower() != "system" else var
    return f"({lhs} {rel} {val})"


def onionCTL_to_string(onion_struct):
    """
    递归地将 OnionCTL 字典结构转换为标准 CTL 公式字符串。
    """
    if isinstance(onion_struct, dict):
        for key, value in onion_struct.items():
            # --- Branching Operators (CTL 特有) ---
            if key == "A":  # All paths
                return f"A{onionCTL_to_string(value)}"
            elif key == "E":  # Exists path
                return f"E{onionCTL_to_string(value)}"

            # --- Temporal Operators ---
            elif key in ["G", "Globally"]:
                return f"G({onionCTL_to_string(value)})"
            elif key in ["F", "Eventually", "Finally"]:
                return f"F({onionCTL_to_string(value)})"
            elif key in ["X", "Next"]:
                return f"X({onionCTL_to_string(value)})"
            elif key in ["U", "Until"]:
                if isinstance(value, list) and len(value) == 2:
                    return f"({onionCTL_to_string(value[0])} U {onionCTL_to_string(value[1])})"
                else:
                    raise ValueError(f"Until (U) requires 2 arguments, got: {value}")
            elif key in ["W", "WeakUntil"]:
                if isinstance(value, list) and len(value) == 2:
                    return f"({onionCTL_to_string(value[0])} W {onionCTL_to_string(value[1])})"
                else:
                    raise ValueError(f"WeakUntil (W) requires 2 arguments")

            # --- Logic Operators ---
            elif key == "Implies":
                if not isinstance(value, list) or len(value) != 2:
                    raise ValueError(f"Invalid Implies format: {value}")
                return f"({onionCTL_to_string(value[0])} -> {onionCTL_to_string(value[1])})"

            elif key == "AND":
                if not isinstance(value, list):
                    raise ValueError(f"Invalid AND format: {value}")
                return f"({' & '.join(onionCTL_to_string(v) for v in value if v is not None)})"

            elif key == "OR":
                if not isinstance(value, list):
                    raise ValueError(f"Invalid OR format: {value}")
                return f"({' | '.join(onionCTL_to_string(v) for v in value if v is not None)})"

            elif key == "NOT":
                return f"!({onionCTL_to_string(value)})"

            # --- Atomic Proposition ---
            elif key == "Atomic":
                if isinstance(value, dict):
                    return format_atomic_proposition(value)
                elif isinstance(value, str):
                    # [FIXED] 移除 .replace(" ", "_") 以保留自然可读性
                    # [FIXED] 增加 clean_atomic_content 确保无换行
                    clean_val = clean_atomic_content(value.strip('"'))
                    return f"({clean_val})"
                else:
                    raise ValueError(f"Invalid Atomic format: {value}")

            else:
                # 兼容部分简写，如直接 {key: val} 形式
                pass

    elif isinstance(onion_struct, list):
        return " ".join(onionCTL_to_string(v) for v in onion_struct)

    return str(onion_struct)


# ==========================================
# Part 3: 调用入口 (Pipeline)
# ==========================================

def convert_onion_string_to_ctl(onion_string):
    """
    Pipeline function: String -> Dict -> CTL String
    """
    try:
        # Step 1: Parse String to Dict
        parsed_structure = parse_onion_ctl_structure(onion_string)
        # Step 2: Convert Dict to CTL String
        ctl_formula = onionCTL_to_string(parsed_structure)
        return ctl_formula, parsed_structure
    except Exception as e:
        import traceback
        traceback.print_exc()
        return None, f"Error: {str(e)}"


if __name__ == "__main__":
    # Test case with quotes and parentheses inside Atomic
    onionctl_expression = """
    (A
        (G
            (Implies
                (Atomic: "output_angular_rate == average(A, B)")
                (E  
                    (F  
                        (Atomic: {Com: "System", Var: "light", Rel: "==", Formula: "green"})
                    )
                )
            )
        )
    )
    """

    print("--- Input OnionCTL String ---")
    print(onionctl_expression.strip())
    final_ctl, intermediate_json = convert_onion_string_to_ctl(onionctl_expression)

    print("\n--- Final CTL Formula ---")
    print(final_ctl)
    print("\n--- Intermediate JSON ---")
    print(json.dumps(intermediate_json, indent=2))
