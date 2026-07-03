import re
import os

import pdfplumber
from flask import Flask, render_template, request, send_file
import json
import backend
import pandas as pd
from onion2stl import ASP, MetricScope, Relation, Event, Logic, stl_node_to_dict, parse_onion_to_stl
from json2mermaid import json_to_mermaid
from onion2ltl import parse_onionl, convert_onion_string_to_ltl
from onion2ctl import parse_onion_ctl_structure, convert_onion_string_to_ctl
from argparse import Namespace
import models  # 确保导入 models 以调用 fix_syntax_error
import grammar_checker
import PyPDF2
from io import BytesIO

app = Flask(__name__, template_folder="../templates", static_folder="../static")
# 配置文件路径
CONFIG_FILE = 'config.json'

# 用于存储批量处理的详细上下文
# Key: 列表下标 (int), Value: { "nl": str, "type": str, "tree": str, "formula": str }
BATCH_PROCESS_CACHE = {}


def load_config():
    """读取配置，如果不存在则返回默认值"""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    # 默认配置
    return {
        "api_base": "https://api.linyinet.asia/v1",
        "api_key": "",
        "num_tries": 1,
        "temperature": 0.2
    }


def save_config_to_file(data):
    """保存配置到本地"""
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


# --- 存取配置 ---

@app.route("/get_config", methods=["GET"])
def get_config_route():
    return load_config()


@app.route("/save_config", methods=["POST"])
def save_config_route():
    data = request.json
    save_config_to_file(data)
    return {"status": "success", "message": "Settings saved successfully!"}


@app.route("/batch_upload/", methods=["GET"])
def batch_upload():
    """
    渲染批量上传 PDF 的页面
    """
    # 读取配置用于导航栏或其他公共信息的显示（如果需要）
    config = load_config()
    return render_template("upload.html")


@app.route("/", methods=["POST", "GET"])
@app.route("/home/", methods=["POST", "GET"])
@app.route("/nl2ltl/", methods=["POST", "GET"])
def home():
    # 读取配置以获取模型列表
    config = load_config()
    # 获取 keys (例如 ['deepseek', 'gpt-4'])，如果为空则给默认值
    model_list = list(config.get("models", {}).keys())
    if not model_list:
        model_list = ["deepseek-v3", "gpt-4.1-mini"]  # Fallback 默认值
    if request.method == "POST":
        form_data = request.form

        # 获取基础参数
        prompt = form_data.get("prompts", "onion_stl")
        input_nl = form_data.get("nl", "")
        num_tries = int(form_data.get("num_tries", 1))
        # 前端传过来是 0-10 的整数，这里转为 float
        temperature = float(form_data.get("temperature", 2)) * 0.1

        # API Key 路径处理
        keyfile = ""
        if form_data.get("models") == "deepseek":
            keyfile = os.path.join("..", "keys", "ds_key.txt")

        # 构建参数对象
        ns = Namespace(
            keyfile=keyfile,
            keydir=os.path.join("..", "keys"),  # 补充 keydir 默认值防错
            maxtokens=512,  # 稍微调大一点以容纳完整树结构
            model=form_data.get("models"),
            nl=input_nl,
            prompt=prompt,
            num_tries=num_tries,
            temperature=temperature,
        )

        # 调用后端
        try:
            res = backend.call(ns)
            final_formula = res[0][0]
            certainty = res[0][1]
        except Exception as e:
            print(f"Backend Error: {e}")
            final_formula = "Error occurred during translation."
            certainty = 0.0

        return render_template(
            "home.html",
            examples=load_examples(),
            final_output=final_formula,
            certainty=f"{round(certainty * 100, 2)}%",
            input=input_nl,
            num_tries=num_tries,
            models=form_data.get("models"),
            prompts=prompt,
            temperature=form_data.get("temperature"),
            model_list=model_list
        )

    # GET 请求：默认页面
    return render_template(
        "home.html",
        examples=load_examples(),
        num_tries=1,
        models=model_list[0] if model_list else "deepseek-v3",
        prompts="onion_stl",
        temperature=2,
        input="For every time point in the first 8 to 10 time units, the pyoV signal has to keep above 90.9 without interruption.",
        model_list=model_list
    )


def load_examples():
    try:
        df = pd.read_csv(os.path.join("..", "datasets", "nl2stl_dataset.csv"), delimiter=",")
        return df.values.tolist()  # 返回 Python list，而不是 string
    except Exception as e:
        print("Load example error:", e)
        return []  # 返回 list，而不是 "[]"


@app.route("/detect_logic", methods=["POST"])
def detect_logic():
    """
    自动检测接口，返回类型和理由
    """
    data = request.json
    input_nl = data.get("nl", "")
    model_name = data.get("model", "deepseek-v3")

    keyfile = ""
    if model_name == "deepseek":
        keyfile = os.path.join("..", "keys", "ds_key.txt")

    ns = Namespace(
        keyfile=keyfile,
        keydir=os.path.join("..", "keys"),
        maxtokens=256,
        model=model_name,
        nl=input_nl,
        prompt="classifier",
        num_tries=1,
        temperature=0.1,
    )

    try:
        # 直接调用 models.detect_logic_type
        result = models.detect_logic_type(ns)
        # result 格式: {"type": "...", "reason": "..."}
        return {
            "status": "success",
            "recommended": result["type"],
            "reason": result["reason"]
        }
    except Exception as e:
        print(f"Detect Logic Error: {e}")
        return {
            "status": "error",
            "message": str(e),
            "recommended": "onion_stl",
            "reason": "System error occurred."
        }


@app.route("/check_grammar", methods=["POST"])
def check_grammar():
    """
    接收初始代码，在后端进行 [检查-修复-检查] 的循环，
    返回完整的每一轮修正历史。
    """
    data = request.json
    current_code = data.get("tree_text", "")
    prompt_type = data.get("prompt_type", "onion_stl")
    model_name = data.get("model", "deepseek")  # 需要前端传过来
    original_nl = data.get("nl", "")
    rounds_history = []
    max_fix_tries = 5  # 最大修复次数
    loop_count = 0

    # 构造 Namespace 参数对象，供 models.fix_syntax_error 使用
    # 注意：这里假设 keys 目录相对路径
    keyfile = os.path.join("..", "keys", "ds_key.txt") if model_name == "deepseek" else ""
    ns = Namespace(
        keyfile=keyfile,
        model=model_name,
        prompt=prompt_type,
        keydir=os.path.join("..", "keys"),
        nl=original_nl
    )

    # === 循环逻辑 ===
    # 初始传入的代码算作 Round 1
    while loop_count <= max_fix_tries:
        loop_count += 1
        # 1. 语法检查
        check_msg = ""
        is_valid = False
        if prompt_type in ["onion_stl", "stl"]:
            check_msg = grammar_checker.check_stl_grammar(current_code)
        elif prompt_type == "onion_ltl":
            check_msg = grammar_checker.check_ltl_grammar(current_code)
        elif prompt_type == "onion_ctl":
            check_msg = grammar_checker.check_ctl_grammar(current_code)
        if "The syntax is correct" in check_msg:
            is_valid = True
        # 2. 记录本轮结果
        rounds_history.append({
            "round_id": loop_count,
            "code": current_code,
            "msg": check_msg,
            "is_valid": is_valid
        })
        # 3. 终止条件：正确 或 超过次数
        if is_valid:
            break
        if loop_count > max_fix_tries:
            break

        # 4. 调用修复模型 (准备下一轮代码)
        try:
            fixed_code = models.fix_syntax_error(ns, current_code, check_msg)
            current_code = fixed_code
        except Exception as e:
            # 如果修复器报错，记录错误并终止
            rounds_history.append({
                "round_id": loop_count + 1,
                "code": current_code,
                "msg": f"System Error during fix: {str(e)}",
                "is_valid": False
            })
            break

    # 返回所有轮次的数据
    return {"status": "success", "rounds": rounds_history}


@app.route("/render_mermaid", methods=["POST"])
def render_mermaid():
    data = request.json
    tree_text = data.get("tree_text", "")
    prompt_type = data.get("prompt_type", "onion_stl")  # 获取前端传来的 type
    mermaid_code = ""
    try:
        # CASE A: OnionSTL (对象树 -> 字典)
        if prompt_type in ["onion_stl", "stl"]:
            # 1. 准备 eval 环境
            safe_context = {
                "ASP": ASP, "MetricScope": MetricScope, "Relation": Relation,
                "Event": Event, "Logic": Logic,
                "list": list, "str": str, "int": int, "float": float
            }
            # 2. 清理文本
            cleaned_text = tree_text.replace("```python", "").replace("```", "").strip()
            processed_text = re.sub(r'(?<!["\'])\b([a-zA-Z_][a-zA-Z0-9_]*#)(?!["\'])', r'"\1"', cleaned_text)
            # 3. 解析为 Python 对象
            onion_tree = eval(processed_text, {"__builtins__": None}, safe_context)
            # 4. 转为可视化字典
            viz_dict = stl_node_to_dict(onion_tree)
            # 5. 生成 Mermaid
            mermaid_code = json_to_mermaid(viz_dict)
        # CASE B: OnionLTL (字符串 -> 字典)
        elif prompt_type == "onion_ltl":
            # 1. 使用 onion2ltl 自带的解析器
            # parse_onionl 返回的是 {"Globally": ...} 这种标准字典
            viz_dict = parse_onionl(tree_text)
            # 2. 生成 Mermaid
            mermaid_code = json_to_mermaid(viz_dict)
        elif prompt_type == "onion_ctl":
            # 1. 使用 onion2ctl 自带的解析器
            viz_dict = parse_onion_ctl_structure(tree_text)
            # 2. 生成 Mermaid
            mermaid_code = json_to_mermaid(viz_dict)
        else:
            return {"status": "error", "message": f"Unknown prompt type: {prompt_type}"}
        return {"status": "success", "mermaid_code": mermaid_code}
    except Exception as e:
        print(f"Render Error: {e}")
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": str(e)}


@app.route("/convert_code_to_formula", methods=["POST"])
def convert_code_to_formula():
    """
    将修正后的 Onion 代码转换为最终的 STL/LTL 公式字符串
    """
    data = request.json
    tree_text = data.get("tree_text", "")
    prompt_type = data.get("prompt_type", "onion_stl")
    final_formula = ""
    status = "success"
    try:
        if prompt_type in ["onion_stl", "stl"]:
            # OnionSTL 转换逻辑
            # parse_onion_to_stl 接收列表，返回列表
            from onion2stl import parse_onion_to_stl
            # 注意：传入 list，取结果的第一个
            results = parse_onion_to_stl([tree_text])
            if results:
                final_formula = results[0]
            else:
                final_formula = "Error: Conversion returned empty."
                status = "error"
        elif prompt_type == "onion_ltl":
            # OnionLTL 转换逻辑
            # convert_onion_string_to_ltl 返回 (formula, json_obj)
            ltl_res, _ = convert_onion_string_to_ltl(tree_text)
            if ltl_res:
                final_formula = ltl_res
            else:
                final_formula = "Error: Conversion failed."
                status = "error"
        elif prompt_type == "onion_ctl":
            # convert_onion_string_to_ctl 返回 (formula, json_obj)
            ctl_res, _ = convert_onion_string_to_ctl(tree_text)
            if ctl_res:
                final_formula = ctl_res
            else:
                final_formula = "Error: Conversion failed."
                status = "error"
        else:
            final_formula = "Unknown prompt type."
            status = "error"
    except Exception as e:
        status = "error"
        final_formula = f"Conversion Exception: {str(e)}"
        print(f"Conversion Error: {e}")
    return {"status": status, "formula": final_formula}


@app.route("/explain_meaning", methods=["POST"])
def explain_meaning():
    """
    接收结构代码，返回清晰的语义解释
    """
    data = request.json
    tree_text = data.get("tree_text", "")
    original_nl = data.get("original_nl", "")
    model_name = data.get("model", "deepseek-v3")

    # 构造 Namespace 参数
    keyfile = ""
    if model_name == "deepseek":
        keyfile = os.path.join("..", "keys", "ds_key.txt")

    ns = Namespace(
        keyfile=keyfile,
        model=model_name,
        keydir=os.path.join("..", "keys")
    )

    explanation = "Processing..."
    try:
        explanation = models.explain_structure(ns, tree_text, original_nl)
        status = "success"
    except Exception as e:
        status = "error"
        explanation = str(e)

    return {"status": status, "explanation": explanation}


# --- 接收 PDF ---
@app.route("/parse_pdf", methods=["POST"])
def parse_pdf():
    if 'file' not in request.files:
        return {"status": "error", "message": "No file uploaded"}

    file = request.files['file']
    if file.filename == '':
        return {"status": "error", "message": "No file selected"}

    try:
        with pdfplumber.open(file) as pdf:
            full_text = ""
            for page in pdf.pages:
                # extract_text() 在 pdfplumber 中效果更好
                text = page.extract_text()
                if text:
                    full_text += text + "\n"

        if len(full_text) < 10:
            return {"status": "error", "message": "Text extraction failed. Is this a scanned image PDF?"}

        requirements = models.extract_requirements(full_text)

        return {
            "status": "success",
            "requirements": requirements,
            "count": len(requirements)
        }

    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.route("/batch_generate", methods=["POST"])
def batch_generate():
    """
    后端批量处理：自动探测类型 -> 生成 -> 转换 -> 全局缓存
    """
    global BATCH_PROCESS_CACHE
    BATCH_PROCESS_CACHE.clear()  # 每次新的一批请求时清空旧缓存

    data = request.json
    req_list = data.get("requirements", [])
    model_name = data.get("model", "deepseek-v3")

    # 获取 API Key 路径
    keyfile = ""
    if model_name == "deepseek":
        keyfile = os.path.join("..", "keys", "ds_key.txt")

    results = []

    print(f"--- Starting Batch Process for {len(req_list)} items ---")

    for i, req_text in enumerate(req_list):
        detected_type = "onion_ltl"  # 默认值
        onion_tree_text = ""
        final_formula = ""
        status = "success"

        try:
            # 自动探测逻辑类型
            detect_ns = Namespace(
                keyfile=keyfile,
                keydir=os.path.join("..", "keys"),
                maxtokens=256,
                model=model_name,
                nl=req_text,
                prompt="classifier",
                num_tries=1,
                temperature=0.0
            )

            detect_res = models.detect_logic_type(detect_ns)
            detected_type = detect_res.get("type", "onion_ltl")
            print(f"[{i}] Detected: {detected_type}")

            # 根据类型请求生成
            gen_ns = Namespace(
                keyfile=keyfile,
                keydir=os.path.join("..", "keys"),
                maxtokens=512,
                model=model_name,
                nl=req_text,
                prompt=detected_type,  # 使用探测到的类型
                num_tries=1,
                temperature=0.0
            )

            # backend.call 返回结构: ((tree_code, certainty), final_formula)
            res = backend.call(gen_ns)
            onion_tree_text = res[0][0]

            # 根据类型进行转换

            final_formula = onion_tree_text  # 默认 fallback

            if detected_type in ["onion_stl", "stl"]:
                convert_res = parse_onion_to_stl([onion_tree_text])
                if convert_res:
                    final_formula = convert_res[0].replace('\n', ' ').strip()
                    final_formula = re.sub(r'\s+', ' ', final_formula)

            elif detected_type == "onion_ltl":
                ltl_res, _ = convert_onion_string_to_ltl(onion_tree_text)
                if ltl_res:
                    final_formula = ltl_res.replace('\n', ' ').strip()
                    final_formula = re.sub(r'\s+', ' ', final_formula)

            elif detected_type == "onion_ctl":
                ctl_res, _ = convert_onion_string_to_ctl(onion_tree_text)
                if ctl_res:
                    final_formula = ctl_res.replace('\n', ' ').strip()
                    final_formula = re.sub(r'\s+', ' ', final_formula)

        except Exception as e:
            print(f"Batch Error item {i}: {e}")
            status = "error"
            final_formula = f"Error: {str(e)}"
            onion_tree_text = f"# Error generating tree: {str(e)}"

        # 存入全局缓存 (关键步骤)
        BATCH_PROCESS_CACHE[i] = {
            "nl": req_text,
            "type": detected_type,
            "tree": onion_tree_text,  # 保存中间结构代码
            "formula": final_formula
        }

        # 构建返回给前端的摘要
        results.append({
            "id": i,  # 对应下标
            "status": status,
            "type": detected_type,
            "formula": final_formula
        })
    print(results)
    return {
        "status": "success",
        "results": results
    }


@app.route("/get_cache_item/<int:item_id>", methods=["GET"])
def get_cache_item(item_id):
    """
    根据下标从全局缓存中读取详细信息（包括中间结构代码）+
    """
    if item_id in BATCH_PROCESS_CACHE:
        return {
            "status": "success",
            "data": BATCH_PROCESS_CACHE[item_id]
        }
    else:
        return {
            "status": "error",
            "message": "Item not found or cache expired."
        }


@app.route("/export_results", methods=["GET"])
def export_results():
    """
    将全局缓存中的结果导出为 CSV 文件
    包含：序号、原始需求、形式化规约
    """
    # 检查是否有数据
    if not BATCH_PROCESS_CACHE:
        return {"status": "error", "message": "No data available to export."}, 400

    try:
        # 整理数据
        export_data = []
        # 按索引排序，确保顺序与前端一致
        for i in sorted(BATCH_PROCESS_CACHE.keys()):
            item = BATCH_PROCESS_CACHE[i]
            export_data.append({
                "ID": i + 1,
                "Original Requirement (NL)": item.get('nl', ''),
                "Formal Specification": item.get('formula', '')
            })

        # 使用 Pandas 生成 CSV
        df = pd.DataFrame(export_data)

        # 处理文件流 (BytesIO)
        output = BytesIO()
        # 写入 UTF-8 BOM，防止 Excel 打开中文乱码
        output.write(b'\xef\xbb\xbf')
        # 将 DataFrame 转为 CSV 字节流
        output.write(df.to_csv(index=False, encoding='utf-8').encode('utf-8'))
        output.seek(0)

        # 发送文件到前端
        return send_file(
            output,
            mimetype="text/csv",
            as_attachment=True,
            download_name="requirements_specs.csv"
        )

    except Exception as e:
        print(f"Export Error: {e}")
        return {"status": "error", "message": str(e)}, 500


@app.route("/submit_feedback", methods=["POST"])
def submit_feedback():
    """
    处理用户反馈：
    1. 接收当前代码和用户反馈。
    2. 调用 LLM 进行一次性修复。
    3. 检查修复后代码的语法状态（仅检查，不自动循环修复）。
    4. 返回新的一轮数据供前端追加。
    """
    data = request.json
    current_code = data.get("code", "")
    feedback = data.get("feedback", "")
    original_nl = data.get("nl", "")
    model_name = data.get("model", "deepseek")
    prompt_type = data.get("prompt_type", "onion_stl")

    # 前端传来的当前轮次总数，新轮次 ID = 长度 + 1
    current_count = data.get("current_round_count", 0)
    new_round_id = current_count + 1

    # 1. 准备 Namespace
    keyfile = os.path.join("..", "keys", "ds_key.txt") if model_name == "deepseek" else ""
    ns = Namespace(
        keyfile=keyfile,
        model=model_name,
        prompt=prompt_type,
        keydir=os.path.join("..", "keys"),
        nl=original_nl
    )

    try:
        # 2. 调用模型进行针对性修复 (单次调用)
        fixed_code = models.apply_user_feedback(ns, current_code, feedback)

        # 3. 对修复后的代码进行语法检查 (只为了获取状态，不进行循环修复)
        check_msg = ""
        is_valid = False

        if prompt_type in ["onion_stl", "stl"]:
            check_msg = grammar_checker.check_stl_grammar(fixed_code)
        elif prompt_type == "onion_ltl":
            check_msg = grammar_checker.check_ltl_grammar(fixed_code)
        elif prompt_type == "onion_ctl":
            check_msg = grammar_checker.check_ctl_grammar(fixed_code)

        if "The syntax is correct" in check_msg:
            is_valid = True

        # 4. 构造返回对象
        # msg 前缀加上 Feedback 标识，方便用户区分
        final_msg = "Feedback Fix Applied. " + ("Syntax Valid." if is_valid else f"Syntax Error: {check_msg}")

        new_round = {
            "round_id": new_round_id,
            "code": fixed_code,
            "msg": final_msg,
            "is_valid": is_valid,
            "is_feedback": True  # 标记这是反馈生成的轮次
        }

        return {
            "status": "success",
            "new_round": new_round
        }

    except Exception as e:
        print(f"Feedback Error: {e}")
        return {"status": "error", "message": str(e)}


if __name__ == "__main__":
    import os

    debug_mode = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(
        host="0.0.0.0",
        port=7900,
        debug=debug_mode
    )
