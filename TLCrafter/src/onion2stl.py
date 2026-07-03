import re
import ast


def stl_node_to_dict(node):
    """
    将 OnionNode 对象转换为带语义标签的字典，
    例如: {"Global [0, 10]": ChildDict}
    """
    if isinstance(node, ASP):
        # 叶子节点直接显示公式
        return f"{node.Var} {node.Rel} {node.Formula}"
    if isinstance(node, MetricScope):
        # 将 Operator 和 Interval 合并显示
        interval_str = f" {node.Interval}" if node.Interval and node.Interval != [0, 'inf'] else ""
        label = f"{node.Operator}{interval_str}"
        return {label: stl_node_to_dict(node.Child)}
    if isinstance(node, Relation):
        # Relation 也有 Interval (如 Until [0,5])
        interval_str = f" {node.Interval}" if node.Interval else ""
        label = f"{node.Operator}{interval_str}"
        return {label: [stl_node_to_dict(node.Left), stl_node_to_dict(node.Right)]}
    if isinstance(node, Event):
        # Rise / Fall
        return {node.Operator: stl_node_to_dict(node.Child)}
    if isinstance(node, Logic):
        # Not
        return {node.Operator: stl_node_to_dict(node.Child)}
    return str(node)


# ==========================================
# OnionSTL Node Definitions
# ==========================================

class OnionNode:
    """OnionSTL 节点的基类"""

    def to_stl(self):
        raise NotImplementedError("Subclasses must implement to_stl")

    def format_interval(self, interval):
        if not interval:
            return ""
        start, end = interval
        if str(start) == "0" and str(end) == "inf":
            return ""
        return f"[{start},{end}]"


class ASP(OnionNode):
    """Atomic Signal Proposition: f(x) ~ c"""

    def __init__(self, Com="System", Var="", Rel="", Formula=""):
        self.Com = Com
        self.Var = Var
        self.Rel = Rel
        self.Formula = Formula

    def to_stl(self):
        # ASP 自带括号：(Var Rel Formula)
        # 如果组件是默认的 "System"，直接使用变量名。
        # 如果指定了具体组件（如 "TH", "Engine"），则使用具体组件的格式。
        signal_name = ""
        if self.Com == "System":
            signal_name = self.Var
        else:
            signal_name = self.Com
        return f"{signal_name} {self.Rel} {self.Formula}"


class MetricScope(OnionNode):
    """Temporal Scopes: Global, Future, Historically, Once"""

    def __init__(self, Operator="", Interval=None, Child=None):
        self.Operator = Operator
        self.Interval = Interval
        self.Child = Child

    def to_stl(self):
        child_str = self.Child.to_stl() if self.Child else ""
        interval_str = self.format_interval(self.Interval)

        op_map = {
            "Global": "G", "Always": "G", "Globally": "G",
            "Future": "F", "Eventually": "F",
            "Historically": "H", "Once": "O"
        }
        stl_op = op_map.get(self.Operator, self.Operator)

        # ------------------- 优化逻辑 -------------------
        # 如果子节点的字符串不是以 "(" 开头，说明它不是 ASP 或 Relation，
        # 或者是 rise(...) 这种函数形式，或者是嵌套的 G/F。
        # 在这些情况下，为了保证多层作用域的结合性清晰，我们强制加括号。
        # 例如：
        #   Child="rise(a>b)" -> Result="F (rise(a>b))"
        #   Child="F p"       -> Result="G (F p)"
        #   Child="(a -> b)"  -> Result="G (a -> b)" (保持原样)
        # -----------------------------------------------
        if child_str and not child_str.strip().startswith("("):
            child_str = f"({child_str})"

        return f"{stl_op}{interval_str} {child_str}"


class Relation(OnionNode):
    """Binary Operator"""

    def __init__(self, Operator="", Interval=None, Left=None, Right=None):
        self.Operator = Operator
        self.Interval = Interval
        self.Left = Left
        self.Right = Right

    def to_stl(self):
        left_str = self.Left.to_stl() if self.Left else ""
        right_str = self.Right.to_stl() if self.Right else ""
        interval_str = self.format_interval(self.Interval)

        op_map = {"And": "&&", "Or": "||", "Implies": "->", "Until": "U", "Since": "S"}
        stl_op = op_map.get(self.Operator, self.Operator)

        if self.Operator in ["Until", "Since"]:
            return f"({left_str} {stl_op}{interval_str} {right_str})"
        else:
            return f"({left_str} {stl_op} {right_str})"


class Event(OnionNode):
    """Edge Detection: Rise, Fall"""

    def __init__(self, Operator="", Child=None):
        self.Operator = Operator
        self.Child = Child

    def to_stl(self):
        op_str = self.Operator.lower()
        # 优化：如果子节点是 ASP，直接展开内容，避免 rise((...))
        if isinstance(self.Child, ASP):
            if self.Child.Com == "System":
                signal_name = self.Child.Var
            else:
                signal_name = self.Child.Com
            return f"{op_str}({signal_name} {self.Child.Rel} {self.Child.Formula})"

        child_str = self.Child.to_stl() if self.Child else ""
        return f"{op_str}({child_str})"


class Logic(OnionNode):
    """Logical Negation"""

    def __init__(self, Operator="Not", Child=None):
        self.Operator = Operator
        self.Child = Child

    def to_stl(self):
        op_str = "!" if self.Operator == "Not" else self.Operator
        # 优化：保持 ASP/Event 的自然形式，避免 ! ((...))
        if isinstance(self.Child, ASP) or isinstance(self.Child, Event) or isinstance(self.Child, MetricScope):
            return f"{op_str} {self.Child.to_stl()}"
        child_str = self.Child.to_stl() if self.Child else ""
        return f"{op_str} ({child_str})"


# ==========================================
# Parsing Logic
# ==========================================

def extract_balanced_expression(text, start_index):
    stack = 0
    started = False
    for i in range(start_index, len(text)):
        char = text[i]
        if char == '(':
            stack += 1
            started = True
        elif char == ')':
            stack -= 1
        if started and stack == 0:
            return text[start_index: i + 1]
    return text[start_index:]


def parse_onion_to_stl(choices):
    parsed_formulas = []
    safe_context = {
        "ASP": ASP, "MetricScope": MetricScope, "Relation": Relation,
        "Event": Event, "Logic": Logic,
        "list": list, "str": str, "int": int, "float": float
    }

    for choice in choices:
        try:
            cleaned_text = choice.replace("```python", "").replace("```", "").strip()
            cleaned_text = re.sub(r'(?<!["\'])\b([a-zA-Z_][a-zA-Z0-9_]*#)', r'"\1"', cleaned_text)
            keywords = ["MetricScope", "Relation", "Event", "Logic", "ASP"]
            start_index = -1
            for kw in keywords:
                idx = cleaned_text.find(kw + "(")
                if idx != -1:
                    if start_index == -1 or idx < start_index:
                        start_index = idx

            if start_index != -1:
                code_snippet = extract_balanced_expression(cleaned_text, start_index)
            else:
                code_snippet = cleaned_text

            onion_tree = eval(code_snippet, {"__builtins__": None}, safe_context)
            if isinstance(onion_tree, OnionNode):
                parsed_formulas.append(onion_tree.to_stl())
            else:
                parsed_formulas.append("Error: Result is not an OnionNode")
        except Exception as e:
            parsed_formulas.append(f"ParseError: {str(e)}")

    return parsed_formulas


# ==========================================
# Test
# ==========================================
if __name__ == "__main__":
    # 复杂嵌套测试
    case = """
MetricScope(
    Operator="Globally",
    Interval=[0, "inf"],
    Child=Relation(
        Operator="Implies",
        Interval=None,
        Left=Relation(
            Operator="Or",
            Interval=None,
            Left=Relation(
                Operator="Or",
                Interval=None,
                Left=Relation(
                    Operator="Equals",
                    Interval=None,
                    Left=ASP(Com="System", Var="id1"),
                    Right=ASP(Com="System", Var="num1valuea#")
                ),
                Right=Relation(
                    Operator="Equals",
                    Interval=None,
                    Left=ASP(Com="System", Var="id1"),
                    Right=ASP(Com="System", Var="num1valueb#")
                )
            ),
            Right=Relation(
                Operator="And",
                Interval=None,
                Left=ASP(Com="System", Var="id2", Rel=">=", Formula="num2valuea#"),
                Right=ASP(Com="System", Var="id2", Rel="<=", Formula="num2valueb#")
            )
        ),
        Right=MetricScope(
            Operator="Globally",
            Interval=[num4temporala#, num4temporalb#],
            Child=MetricScope(
                Operator="Future",
                Interval=[0, num5temporal#],
                Child=Logic(
                    Operator="Not",
                    Child=Relation(
                        Operator="Or",
                        Interval=None,
                        Left=Relation(
                            Operator="Equals",
                            Interval=None,
                            Left=ASP(Com="System", Var="id3"),
                            Right=ASP(Com="System", Var="num3valuea#")
                        ),
                        Right=Relation(
                            Operator="Equals",
                            Interval=None,
                            Left=ASP(Com="System", Var="id3"),
                            Right=ASP(Com="System", Var="num3valueb#")
                        )
                    )
                )
            )
        )
    )
)
    """
    print(parse_onion_to_stl([case])[0])
