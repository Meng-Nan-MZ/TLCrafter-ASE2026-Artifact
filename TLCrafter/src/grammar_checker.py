import ast
import re
from onion2stl import ASP, MetricScope, Relation, Event, Logic, OnionNode


# ==========================================
# 1. OnionSTL 语法检查逻辑 (Enhanced)
# ==========================================

def get_node_repr(node):
    """辅助函数：获取节点的简短描述，用于错误上下文"""
    if isinstance(node, ASP):
        return f"ASP(Var='{node.Var}', Rel='{node.Rel}')"
    elif isinstance(node, MetricScope):
        return f"MetricScope({node.Operator})"
    elif isinstance(node, Relation):
        return f"Relation({node.Operator})"
    elif isinstance(node, Event):
        return f"Event({node.Operator})"
    elif isinstance(node, Logic):
        return f"Logic({node.Operator})"
    return type(node).__name__


def validate_onion_tree(node, parent_path="Root"):
    """
    递归验证 OnionSTL 对象树的语义规则。
    Args:
        node: 当前节点
        parent_path: 从根节点到当前节点的路径描述字符串
    """
    # 0. 基础类型检查
    if not isinstance(node, OnionNode):
        return f"[Structure Error] at '{parent_path}': \n   Expected an OnionNode (ASP, MetricScope, etc.), but got '{type(node).__name__}'."

    current_repr = get_node_repr(node)
    current_path = f"{parent_path} -> {current_repr}"

    # --- ASP ---
    if isinstance(node, ASP):
        valid_rels = [">", ">=", "<", "<=", "==", "!="]
        if node.Rel not in valid_rels:
            return f"[ASP Error] at '{current_path}': \n   Invalid operator '{node.Rel}'. Allowed: {valid_rels}"
        if not node.Var:
            return f"[ASP Error] at '{current_path}': \n   'Var' (variable name) cannot be empty."
        # Formula 允许是 str 或 int/float，不做强制限制

    # --- MetricScope ---
    elif isinstance(node, MetricScope):
        valid_ops = ["Global", "Globally", "Future", "Always", "Eventually", "Historically", "Once"]
        if node.Operator not in valid_ops:
            return f"[MetricScope Error] at '{current_path}': \n   Invalid operator '{node.Operator}'. Allowed: {valid_ops}"

        # Interval 检查
        if not isinstance(node.Interval, list) or len(node.Interval) != 2:
            return f"[MetricScope Error] at '{current_path}': \n   Interval must be a list of 2 elements (e.g. [0, 10]), but got {node.Interval}."

        # Child 检查
        if node.Child is None:
            return f"[Structure Error] at '{current_path}': \n   Missing 'Child' node."

        return validate_onion_tree(node.Child, current_path)

    # --- Relation ---
    elif isinstance(node, Relation):
        valid_ops = ["And", "Or", "Implies", "Until", "Since"]
        if node.Operator not in valid_ops:
            return f"[Relation Error] at '{current_path}': \n   Invalid operator '{node.Operator}'."

        # Temporal Relation Interval Check
        if node.Operator in ["Until", "Since"]:
            if not isinstance(node.Interval, list) or len(node.Interval) != 2:
                return f"[Relation Error] at '{current_path}': \n   Operator '{node.Operator}' requires a valid time interval [min, max]."

        # Left/Right Check
        if node.Left is None:
            return f"[Structure Error] at '{current_path}': \n   Missing 'Left' operand."
        if node.Right is None:
            return f"[Structure Error] at '{current_path}': \n   Missing 'Right' operand."

        # 递归检查左子树
        err_left = validate_onion_tree(node.Left, current_path + " (Left)")
        if err_left: return err_left

        # 递归检查右子树
        return validate_onion_tree(node.Right, current_path + " (Right)")

    # --- Event ---
    elif isinstance(node, Event):
        valid_ops = ["Rise", "Fall"]
        if node.Operator not in valid_ops:
            return f"[Event Error] at '{current_path}': \n   Invalid operator '{node.Operator}'. Allowed: Rise, Fall"

        if node.Child is None:
            return f"[Structure Error] at '{current_path}': \n   Missing 'Child' node."

        return validate_onion_tree(node.Child, current_path)

    # --- Logic ---
    elif isinstance(node, Logic):
        valid_ops = ["Not"]
        if node.Operator not in valid_ops:
            return f"[Logic Error] at '{current_path}': \n   Invalid operator '{node.Operator}'. Allowed: Not"

        if node.Child is None:
            return f"[Structure Error] at '{current_path}': \n   Missing 'Child' node."

        return validate_onion_tree(node.Child, current_path)

    return None


def check_stl_grammar(text):
    """
    [External API] 检查 OnionSTL 语法
    """
    if not text: return "Input is empty."

    # 1. 预处理
    text = text.replace("```python", "").replace("```", "").strip()
    placeholder_pattern = r'(?<!["\'])\b([a-zA-Z_][a-zA-Z0-9_]*#)(?!["\'])'
    text = re.sub(placeholder_pattern, r'"\1"', text)
    # 2. Python 语法检查 (能够提供行号)
    try:
        ast.parse(text)
    except SyntaxError as e:
        # 提供非常详细的 Python 语法错误
        return (f"[Syntax Error] at Line {e.lineno}, Column {e.offset}:\n"
                f"   {e.text.strip() if e.text else ''}\n"
                f"   Reason: {e.msg}\n"
                f"   (Tip: Check for missing commas, unmatched parentheses, or unclosed quotes)")

    # 3. 实例化对象树
    safe_context = {
        "ASP": ASP, "MetricScope": MetricScope, "Relation": Relation,
        "Event": Event, "Logic": Logic,
        "list": list, "str": str, "int": int, "float": float
    }

    try:
        onion_tree = eval(text, {"__builtins__": None}, safe_context)
    except NameError as e:
        return f"[Instantiation Error]: Undefined variable or class name used: {str(e)}."
    except TypeError as e:
        return f"[Instantiation Error]: Argument mismatch in constructor: {str(e)}."
    except Exception as e:
        return f"[Instantiation Error]: {str(e)}"

    # 4. 语义递归检查
    error_msg = validate_onion_tree(onion_tree)

    if error_msg:
        return error_msg
    return "The syntax is correct!"


# ==========================================
# 2. LTL (Lisp-style) 语法检查逻辑 (Enhanced)
# ==========================================

def check_ltl_grammar(text):
    """
    [External API] 检查 LTL 语法 (Lisp prefix style)
    """
    if not text: return "Input is empty."

    # 定义 LTL 语法规则 (操作符: 参数数量)
    operators = {
        "Globally": 1, "Eventually": 1, "Next": 1, "NOT": 1,
        "G": 1, "F": 1, "X": 1,
        "Implies": 2, "AND": 2, "OR": 2, "U": 2, "Until": 2,
    }

    # 内部辅助函数
    def is_atomic_clause(clause):
        # 允许带空格的原子命题: (Atomic: "signal > 5")
        # 更加严格的正则，确保引号闭合
        return re.match(r'^\(Atomic:\s*".*?"\)$', clause.strip()) is not None

    def check_brackets(expression):
        stack = []
        for i, char in enumerate(expression):
            if char == "(":
                stack.append(i)
            elif char == ")":
                if not stack:
                    snippet = expression[max(0, i - 10):i + 1]
                    return f"[Bracket Error] Unexpected ')' at position {i} near '...{snippet}'"
                stack.pop()
        if stack:
            last_open = stack[-1]
            snippet = expression[last_open:min(len(expression), last_open + 15)]
            return f"[Bracket Error] Unclosed '(' at position {last_open} starting with '{snippet}...'"
        return None

    def extract_operator_and_arguments(expression):
        expression = expression.strip()
        if not expression.startswith("(") or not expression.endswith(")"):
            return None, None
        inner = expression[1:-1].strip()

        match = re.match(r"^([\w:]+)(.*)", inner, re.DOTALL)
        if match:
            operator = match.group(1).strip()
            arguments = match.group(2).strip()
            return operator, arguments
        return None, None

    def extract_sub_expressions(arguments):
        results = []
        depth = 0
        current_chunk = []

        for char in arguments:
            if char == '(':
                depth += 1
                current_chunk.append(char)
            elif char == ')':
                depth -= 1
                current_chunk.append(char)
                if depth == 0:
                    results.append("".join(current_chunk).strip())
                    current_chunk = []
            elif depth > 0:
                current_chunk.append(char)
            elif char.strip():
                pass  # Ignore whitespace outside balanced parens

        return results

    def validate(expression, context="Top Level"):
        """
        递归验证函数
        Args:
            expression: 当前要验证的字符串子句
            context: 父级操作符上下文，用于报错信息
        """
        expression = expression.strip()
        if not expression: return None  # Empty lines are ignored in split logic, but safe check here

        snippet = expression[:30] + "..." if len(expression) > 30 else expression

        # 1. 基础格式检查
        if not expression.startswith("(") or not expression.endswith(")"):
            return f"[Format Error] inside '{context}': \n   Clause must be enclosed in parentheses. Found: '{snippet}'"

        operator, arguments = extract_operator_and_arguments(expression)
        if not operator:
            return f"[Parse Error] inside '{context}': \n   Could not extract operator from: '{snippet}'"

        # 2. 原子命题检查 (Base Case)
        if operator == "Atomic:" or operator == "Atomic":
            if not is_atomic_clause(expression):
                return f"[Atomic Error] inside '{context}': \n   Invalid format. Expected (Atomic: \"...\"), but got: '{snippet}'"
            return None

        # 3. 操作符检查
        if operator not in operators:
            return f"[Operator Error] inside '{context}': \n   Unknown operator '{operator}' in clause '{snippet}'."

        # 4. 参数数量检查
        args = extract_sub_expressions(arguments)
        expected_count = operators[operator]

        if len(args) != expected_count:
            return (f"[Argument Error] inside '{operator}': \n"
                    f"   Expected {expected_count} arguments, but got {len(args)}.\n"
                    f"   Clause: '{snippet}'")

        # 5. 递归检查参数
        for i, arg in enumerate(args):
            # 传递更丰富的上下文，例如 "Implies (Argument 1)"
            new_context = f"{operator} (Arg {i + 1})"
            res = validate(arg, new_context)
            if res: return res

        return None

    # --- 开始执行 LTL 检查 ---

    # 预处理：移除多余空行，但保留整体结构以便报错
    full_expression = "".join(line.strip() for line in text.splitlines() if line.strip())

    # 1. 括号匹配
    bracket_err = check_brackets(full_expression)
    if bracket_err:
        return bracket_err

    # 2. 递归验证
    validation_err = validate(full_expression)
    if validation_err:
        return validation_err

    return "The syntax is correct!"

# ==========================================
# 3. OnionCTL 语法检查逻辑
# ==========================================
def check_ctl_grammar(text):
    """
    [External API] 检查 OnionCTL 语法 (Enhanced: 支持冗余括号解包 + 结构化参数)
    """
    if not text: return "Input is empty."

    # 定义操作符
    PATH_QUANTIFIERS = {"A", "E"}
    TEMPORAL_OPERATORS = {
        "Globally", "G", "Eventually", "F", "Next", "X",
        "Until", "U", "WeakUntil", "W"
    }
    # 参数计数
    ctl_operators_map = {
        "A": 1, "E": 1,
        "Globally": 1, "G": 1, "Eventually": 1, "F": 1, "Next": 1, "X": 1,
        "Until": 2, "U": 2, "WeakUntil": 2, "W": 2,
        "Implies": 2, "AND": 2, "OR": 2, "NOT": 1,
    }

    # --- 辅助函数 ---

    def is_valid_atomic_clause(clause):
        clause = clause.strip()
        if not clause.startswith("(Atomic:") or not clause.endswith(")"):
            return False
        # 模式 1: { ... }
        if re.search(r"^\(Atomic:\s*\{.*\}\)$", clause, re.DOTALL): return True
        # 模式 2: " ... "
        if re.search(r"^\(Atomic:\s*\".*\"\)$", clause, re.DOTALL): return True
        return False

    def check_brackets(expression):
        stack = []
        for i, char in enumerate(expression):
            if char == "(":
                stack.append(i)
            elif char == ")":
                if not stack:
                    return f"[Bracket Error] Unexpected ')' at {i}"
                stack.pop()
        if stack:
            return f"[Bracket Error] Unclosed '(' at {stack[-1]}"
        return None

    def extract_operator_and_arguments(expression):
        expression = expression.strip()
        if not expression.startswith("(") or not expression.endswith(")"):
            return None, None
        inner = expression[1:-1].strip()
        # 匹配第一个单词作为操作符
        match = re.match(r"^([\w:]+)(.*)", inner, re.DOTALL)
        if match:
            return match.group(1).strip(), match.group(2).strip()
        return None, None

    def extract_sub_expressions(arguments):
        """
        分割参数列表，能够处理嵌套括号，同时保留 Atomic 内部的特殊字符（如 {}）
        """
        results = []
        depth = 0
        current_chunk = []
        in_quote = False

        arguments = arguments.strip()
        if not arguments: return []

        for i, char in enumerate(arguments):
            # 1. 引号处理
            if char == '"' and (i == 0 or arguments[i - 1] != '\\'):
                in_quote = not in_quote
                current_chunk.append(char)
                continue
            if in_quote:
                current_chunk.append(char)
                continue

            # 2. 括号层级
            if char == '(':
                depth += 1
                current_chunk.append(char)
            elif char == ')':
                depth -= 1
                current_chunk.append(char)
                if depth == 0:
                    results.append("".join(current_chunk).strip())
                    current_chunk = []
            elif depth > 0:
                current_chunk.append(char)
            else:
                # 3. 顶层字符处理 (关键修改)
                # 之前的逻辑会丢弃 depth==0 时的非空白字符，导致 Atomic: { ... } 解析为空
                # 对于非括号包裹的内容（如 Atomic 的参数），我们暂存入 chunk
                if not char.isspace():
                    current_chunk.append(char)
                elif current_chunk:  # 遇到空格且 chunk 不为空，说明可能是参数分隔（但在 OnionCTL 中参数通常由括号包裹）
                    # 注意：如果参数是 {Key: Val} 这种含空格的结构，简单的空格分割会出错
                    # 但在 OnionCTL 规范中，非 Atomic 的参数必须是 ( ... )
                    # Atomic 的参数由 validate 单独处理，不走这里
                    pass

        # 处理剩余部分
        if current_chunk:
            results.append("".join(current_chunk).strip())

        return results

    def validate(expression, context="Top Level"):
        expression = expression.strip()
        if not expression: return None

        snippet = expression[:30] + "..." if len(expression) > 30 else expression

        # 1. 基础格式
        if not expression.startswith("(") or not expression.endswith(")"):
            return f"[Format Error] inside '{context}': Must be enclosed in (). Found: '{snippet}'"

        # 2. 尝试提取操作符
        operator, arguments = extract_operator_and_arguments(expression)

        # --- FIX: 处理冗余括号 (Redundant Parentheses) ---
        # 如果提取失败（例如因为以 '(' 开头），且内容是平衡的单个组，则解包
        if not operator:
            inner = expression[1:-1].strip()
            if inner.startswith("(") and inner.endswith(")"):
                # 检查 inner 是否为单一的一组 (检查第一个 '(' 对应的 ')' 是否在末尾)
                depth = 0
                is_single_group = False
                for i, char in enumerate(inner):
                    if char == '(':
                        depth += 1
                    elif char == ')':
                        depth -= 1
                        if depth == 0:
                            if i == len(inner) - 1: is_single_group = True
                            break

                if is_single_group:
                    # 递归验证解包后的内容
                    return validate(inner, context)

            return f"[Parse Error] inside '{context}': Could not extract operator from: '{snippet}'"

        # 3. Atomic 检查 (特殊处理，不使用通用参数分割)
        if operator == "Atomic:" or operator == "Atomic":
            if not is_valid_atomic_clause(expression):
                return f"[Atomic Error] inside '{context}': Invalid format. Found: '{snippet}'"
            return None

        # 4. 操作符合法性
        if operator not in ctl_operators_map:
            return f"[Operator Error] inside '{context}': Unknown operator '{operator}'."

        # 5. 参数分割
        args = extract_sub_expressions(arguments)

        # 6. 参数数量检查
        expected_count = ctl_operators_map[operator]
        if operator in ["AND", "OR"]:
            if len(args) < 2: return f"[Argument Error] inside '{operator}': Expected >=2 args, got {len(args)}."
        elif len(args) != expected_count:
            return f"[Argument Error] inside '{operator}': Expected {expected_count} args, got {len(args)}."

        # 7. 递归验证 & 顺序检查
        for i, arg in enumerate(args):
            # 获取子句操作符用于检查
            child_op, _ = extract_operator_and_arguments(arg)
            # 如果 child_op 也是 None（因为冗余括号），这里先不报错，递归 validate 会处理

            # 顺序检查：Temporal -> Path (禁止 G 直接包含 A)
            if operator in TEMPORAL_OPERATORS and child_op in PATH_QUANTIFIERS:
                return (f"[Order Error] inside '{context}': Temporal operator '{operator}' "
                        f"cannot directly contain Path quantifier '{child_op}'.")

            res = validate(arg, f"{operator} (Arg {i + 1})")
            if res: return res

        return None

    # --- 执行 ---
    full_expression = text.strip()

    # 1. 括号检查
    bracket_err = check_brackets(full_expression)
    if bracket_err:
        return bracket_err

    # 2. 清理多余空白
    cleaned_expression = re.sub(r'\s+', ' ', full_expression)

    # 3. 验证并处理结果
    error_msg = validate(cleaned_expression)

    if error_msg:
        return error_msg
    else:
        return "The syntax is correct!"


if __name__ == "__main__":

    # 含义: 总是(AG)满足：如果 Power=On，则必然(AF)最终 State=Booted
    valid_ctl = """
    (A
        (G
            (Implies
                (Atomic: {Com: "System", Var: "Power", Rel: "==", Formula: "On"})
                (XA 
                    ( 
                        (Atomic: {Com: "System", Var: "State", Rel: "==", Formula: "Booted"})
                    )
                )
            )
        )
    )
    """
    print(">>> 测试样例:")
    print(check_ctl_grammar(valid_ctl))