import json
import re

# 样式定义 (CSS inside Mermaid)
STYLES_DEF = """
classDef scope fill:#ff9999,stroke:#d60000,stroke-width:2px,color:#000000;
classDef branching fill:#ffcccc,stroke:#cc0000,stroke-width:2px,stroke-dasharray: 5 5,color:#000000;
classDef relation fill:#ffcc99,stroke:#d68b00,stroke-width:2px,color:#000000;
classDef atom fill:#ccffcc,stroke:#00a000,stroke-width:2px,color:#000000;
classDef event fill:#e1ccff,stroke:#6f00ff,stroke-width:2px,color:#000000; 
classDef logic fill:#e0e0e0,stroke:#333333,stroke-width:2px,color:#000000;
"""


def safe_label(text):
    """
    清洗文本以适应 Mermaid 标签：
    1. 转为字符串
    2. 去除首尾空白
    3. 替换双引号为单引号 (防止截断)
    """
    if text is None:
        return ""
    s = str(text).strip()
    return s.replace('"', "'")


def get_node_style(label, node_type="auto"):
    """根据标签内容或显式类型返回样式类名"""
    label = str(label).strip()
    # 取第一个单词并大写，处理可能的参数
    parts = label.split(" ")
    label_upper = parts[0].upper() if parts else ""

    # 识别 CTL 分支操作符
    if label_upper in ["A", "E", "ALL", "EXISTS"]:
        return "branching"
    if label_upper in ["GLOBALLY", "GLOBAL", "FUTURE", "ALWAYS", "EVENTUALLY", "HISTORICALLY", "ONCE", "G", "F", "H",
                       "O", "X", "NEXT"]:
        return "scope"
    if label_upper in ["IMPLIES", "AND", "OR", "UNTIL", "SINCE", "WEAKUNTIL", "U", "S", "W", "&&", "||", "->"]:
        return "relation"
    if label_upper in ["RISE", "FALL"]:
        return "event"
    if label_upper in ["NOT", "!", "LOGIC"]:
        return "logic"
    return "atom"


def parse_node(node, parent_id, node_counter, styles):
    """递归解析通用字典结构"""
    edges = []

    if isinstance(node, dict):
        for key, value in node.items():
            # 1. 核心修复：对 Key 进行清洗
            clean_key = safe_label(key)

            # 特殊处理 Atomic
            if clean_key.upper().startswith("ATOMIC"):
                display_text = ""
                if isinstance(value, str):
                    display_text = value
                elif isinstance(value, dict):
                    # 尝试拼接字典内容
                    var = value.get("Var", "")
                    rel = value.get("Rel", "")
                    formula = value.get("Formula", "")
                    display_text = f"{var} {rel} {formula}"
                else:
                    display_text = str(value)

                # 创建叶子节点
                child_id = f"Node{node_counter}"
                node_counter += 1
                safe_text = safe_label(display_text)

                # 直接连接：Parent -> Leaf Formula
                if parent_id:
                    edges.append(f"{parent_id} --> {child_id}[\"{safe_text}\"]")
                else:
                    edges.append(f"{child_id}[\"{safe_text}\"]")
                styles[child_id] = "atom"
                continue

            # 常规节点处理
            current_id = f"Node{node_counter}"
            node_counter += 1

            # 记录样式 (使用清洗后的 key)
            styles[current_id] = get_node_style(clean_key)

            if parent_id:
                # 2. 核心修复：Label 使用 clean_key
                edges.append(f"{parent_id} --> {current_id}[\"{clean_key}\"]")
            else:
                edges.append(f"{current_id}[\"{clean_key}\"]")

            # 递归处理子节点
            if isinstance(value, list):
                for item in value:
                    sub_edges, node_counter = parse_node(item, current_id, node_counter, styles)
                    edges.extend(sub_edges)
            elif isinstance(value, dict):
                sub_edges, node_counter = parse_node(value, current_id, node_counter, styles)
                edges.extend(sub_edges)
            else:
                # Value 是叶子 (字符串/数字)
                child_id = f"Node{node_counter}"
                node_counter += 1
                child_text = safe_label(value)

                edges.append(f"{current_id} --> {child_id}[\"{child_text}\"]")
                styles[child_id] = "atom"

    elif isinstance(node, list):
        # 森林结构处理
        for item in node:
            sub_edges, node_counter = parse_node(item, parent_id, node_counter, styles)
            edges.extend(sub_edges)

    elif isinstance(node, str):
        # 纯字符串节点
        current_id = f"Node{node_counter}"
        node_counter += 1
        node_text = safe_label(node)
        styles[current_id] = "atom"
        if parent_id:
            edges.append(f"{parent_id} --> {current_id}[\"{node_text}\"]")
        else:
            edges.append(f"{current_id}[\"{node_text}\"]")

    return edges, node_counter


def json_to_mermaid(json_data):
    """主入口"""
    # 基础图定义
    edges = ["graph TD"]
    styles = {}
    node_counter = 1

    # 兼容性处理：如果输入为空或 None
    if not json_data:
        edges.append("ErrorNode[\"No Data to Visualize\"]")
        return "\n".join(edges)

    if isinstance(json_data, list):
        items = json_data
    else:
        items = [json_data]

    for item in items:
        sub_edges, node_counter = parse_node(item, None, node_counter, styles)
        edges.extend(sub_edges)

    # 添加样式定义
    edges.append(STYLES_DEF)

    # 应用样式类
    for node_id, style_class in styles.items():
        edges.append(f"class {node_id} {style_class};")

    return "\n".join(edges)