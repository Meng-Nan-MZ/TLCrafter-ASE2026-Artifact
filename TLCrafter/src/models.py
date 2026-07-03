import os
import json
import re
import openai
try:
    import prompting
except ImportError:
    import prompting_fallback as prompting

# 预定义的模型ID映射（用于兼容前端简短的 value 值）
# 如果用添加了精确的模型名（如 "gpt-4"），则不需要在此映射
MODEL_ID_MAPPINGS = {
    "deepseek": "deepseek-chat",
    "deepseek-v3": "deepseek-chat",
}


def get_env_api_key(model_key):
    """Return an API key from environment variables without storing secrets in config."""
    candidates = []
    normalized = (model_key or "").lower()
    if "deepseek" in normalized:
        candidates.extend(["DEEPSEEK_API_KEY", "DEEPSEEK_KEY"])
    if "gpt" in normalized or "openai" in normalized:
        candidates.extend(["OPENAI_API_KEY"])
    candidates.extend(["TLC_API_KEY", "OPENAI_API_KEY"])
    for name in candidates:
        value = os.environ.get(name)
        if value:
            return value
    return ""


def default_api_base(model_key):
    normalized = (model_key or "").lower()
    if "deepseek" in normalized:
        return "https://api.deepseek.com/v1"
    return "https://api.openai.com/v1"


def resolve_model_config(model_key):
    config = get_local_config()
    model_conf = config.get("models", {}).get(model_key, {})
    api_key = model_conf.get("api_key") or get_env_api_key(model_key)
    api_base = model_conf.get("api_base") or default_api_base(model_key)
    real_model_id = (
        model_conf.get("api_model_name")
        or MODEL_ID_MAPPINGS.get(model_key, model_key)
    )
    return model_conf, api_key, api_base, real_model_id


def get_local_config():
    """读取配置"""
    # config.json 存储在同路径下
    config_path = 'config.json'
    if os.path.exists(config_path):
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def call_model(args):
    """
    统一的模型调用入口。
    根据 args.model 从 config.json 读取配置并调用 OpenAI 兼容接口。
    """
    model_key = args.model

    model_conf, api_key, api_base, real_model_id = resolve_model_config(model_key)
    if not model_conf:
        # 如果找不到配置，尝试读取根目录配置（兼容旧格式或未配置的情况）
        # 但为了规范，建议抛出异常提示用户
        # 这里为了演示方便，如果没找到配置，就尝试用 args.model 作为 key 去默认 API 跑（可能会失败）
        print(f"Warning: No configuration found for '{model_key}'. Using defaults.")

    # 2. 解析参数
    # 优先使用配置中的 API Key，否则尝试环境变量或留空
    if not api_key:
        raise Exception(f"API Key for model '{model_key}' is not configured.")

    # 次数与温度
    try:
        n = int(model_conf.get("num_tries", 1))
    except (ValueError, TypeError):
        n = 1

    # 安全限制
    if n > 5: n = 5
    if n < 1: n = 1

    try:
        temp = float(model_conf.get("temperature", 0.2))
    except (ValueError, TypeError):
        temp = 0.2

    # 3. 设置 OpenAI 环境
    openai.api_key = api_key
    openai.api_base = api_base

    print(f"--- Calling Model: {model_key} ---")
    print(f"API Base: {api_base}")
    print(f"Real Model ID: {real_model_id}")
    print(f"Params: n={n}, temp={temp}")

    # 4. 执行调用
    # 为了最大兼容性（部分 API 不支持 n 参数），我们统一使用循环调用
    choices = []

    for i in range(n):
        try:
            # 获取 Prompt
            prompt_content = prompting.prompt(args)

            response = openai.ChatCompletion.create(
                model=real_model_id,
                messages=[{"role": "user", "content": prompt_content}],
                temperature=temp,
                stop="FINISH",
            )

            output = response["choices"][0]["message"]["content"]
            print(f"OUTPUT {i + 1}/{n}")
            print(output[:200] + "..." if len(output) > 200 else output)  # 打印摘要
            choices.append(output)

        except Exception as e:
            print(f"Error during attempt {i + 1}/{n}: {e}")
            # 可以选择 continue 或 raise，这里选择继续尝试下一次
            continue

    if not choices:
        raise Exception(f"Model '{model_key}' failed to generate any valid response.")

    # 5. 提取结果
    return prompting.extract_info(choices, args, n)


def fix_syntax_error(args, wrong_code, error_message):
    """
    独立模型请求：专门修复语法错误
    """
    context_nl = getattr(args, 'nl', '')
    context_section = ""
    if context_nl:
        context_section = f"Original Requirement (Context):\n{context_nl}\n"

    fix_prompt = f"""The following code generated from a requirement has syntax errors.
    {context_section}
    Error Message:
    {error_message}

    Broken Code:
    {wrong_code}

    Task:
    1. Fix the syntax errors based on the error message.
    2. Refer to the 'Original Requirement' (if provided) to ensure the logic remains consistent with the user's intent.
    3. Output ONLY the fixed code, wrapped in $.
    """
    key = get_env_api_key(args.model)
    if not key:
        keyfile = args.keyfile if args.keyfile != "" else ""
    if not key:
        # 默认读取 keys/ds_key.txt (根据你的实际文件名调整)
        filename = "ds_key.txt" if args.model == "deepseek" else "oai_key.txt"
        keyfile = os.path.join(args.keydir, filename)

    if not key:
        try:
            # 增加 encoding='utf-8' 防止读取错误
            key = open(keyfile, encoding='utf-8').readline().strip("\n")
        except FileNotFoundError:
            print(f"[Key Error] Key file not found at {keyfile}.")
            return wrong_code
        except Exception as e:
            print(f"[Key Error] {e}")
            return wrong_code

    if not key:
        print("[Key Error] Key is empty.")
        return wrong_code

    openai.api_key = key

    _, _, api_base, model_name = resolve_model_config(args.model)
    openai.api_base = api_base

    print(f"--- Fixing Syntax with {model_name} ---")

    try:
        response = openai.ChatCompletion.create(
            model=model_name,
            messages=[
                {"role": "system", "content": "You are a syntax repair assistant."},
                {"role": "user", "content": fix_prompt}
            ],
            temperature=0.1,  # 修复语法要严谨，温度设低
        )
        output = response["choices"][0]["message"]["content"]

        # 统一提取代码 (只提取 $ 包裹的内容)
        matches = re.findall(r'\$(.*?)\$', output, re.DOTALL)

        if matches:
            # 取最长的一段，防止误提取到数学公式中的 $ 符号
            return max(matches, key=len).strip()
        else:
            # 如果模型没写 $，返回原始内容作为 Fallback
            # 或者你可以选择在这里 print 一个警告
            return output.strip()

    except Exception as e:
        print(f"Fixer Error: {e}")
        return wrong_code  # 修复失败则返回原样


def detect_logic_type(args):
    """
    专用函数：调用大模型结合提示词，判断自然语言对应的时序逻辑类型。
    返回格式：{"type": "onion_stl", "reason": "解释原因..."}
    """
    model_key = args.model
    model_conf, api_key, api_base, real_model_id = resolve_model_config(model_key)

    # 兼容性读取
    if not api_key and hasattr(args, 'keyfile') and args.keyfile and os.path.exists(args.keyfile):
        try:
            with open(args.keyfile, 'r', encoding='utf-8') as f:
                api_key = f.read().strip()
        except Exception:
            pass

    if not api_key:
        print(f"[Detect Error] API Key for model '{model_key}' is missing.")
        return {"type": "onion_stl", "reason": "API Key missing, defaulted to STL."}

    # 2. 设置环境
    openai.api_key = api_key
    openai.api_base = api_base

    # 3. 获取提示词
    try:
        prompt_dir = os.path.join("..", "prompts")
        md_path = os.path.join(prompt_dir, "classifier.txt")
        with open(md_path, 'r', encoding='utf-8') as f:
            base_prompt_content = f.read()
        user_input = getattr(args, 'nl', '')
        if not user_input:
            print("[Detect Warning] No NL input found in args, testing mode?")
            user_input = "Example test sentence."
        prompt_content = f"{base_prompt_content} \"{user_input}\""
    except Exception as e:
        print(f"[Detect Error] Failed to load prompt: {e}")
        return {"type": "onion_stl", "reason": "Prompt loading failed."}

    print(f"--- Detecting Logic Type with {model_key} ---")

    # 4. 执行调用
    try:
        response = openai.ChatCompletion.create(
            model=real_model_id,
            messages=[{"role": "user", "content": prompt_content}],
            temperature=0.2,
            max_tokens=256,
            stop=None
        )

        output = response["choices"][0]["message"]["content"]

        # === 解析逻辑 ===
        # 约定：Prompt 必须引导模型输出格式为 "类型 ||| 理由"
        # 例如: onion_ltl ||| Because the sentence implies infinite time...

        separator = "|||"
        if separator in output:
            parts = output.split(separator)
            r_type = parts[0].strip().lower()
            r_reason = parts[1].strip()
        else:
            # 如果模型没有遵守格式，尝试简单的启发式处理
            # 假设第一行是类型，后面是理由
            lines = output.strip().split('\n')
            r_type = lines[0].strip().lower()
            if len(lines) > 1:
                r_reason = "\n".join(lines[1:]).strip()
            else:
                r_reason = "No detailed reason provided by model."

        # 清洗类型中的标点
        r_type = r_type.replace('`', '').replace('"', '').replace("'", "")

        # 确保类型在白名单内，否则 fallback
        valid_types = ["onion_stl", "onion_ltl", "onion_ctl", "stl"]
        final_type = "onion_ltl"
        for vt in valid_types:
            if vt in r_type:
                final_type = vt
                break

        return {"type": final_type, "reason": r_reason}

    except Exception as e:
        print(f"[Detect Error] Model execution failed: {e}")
        return {"type": "onion_stl", "reason": f"Model error: {str(e)}"}


def explain_structure(args, code_text, original_nl):
    """
    语义诊断与优化：从txt文件读取提示词，结合生成的结构，指出原始输入的歧义。
    """
    model_key = args.model
    model_conf, api_key, api_base, real_model_id = resolve_model_config(model_key)

    # 兼容性处理
    if not api_key and hasattr(args, 'keyfile') and args.keyfile:
        try:
            with open(args.keyfile, 'r', encoding='utf-8') as f:
                api_key = f.read().strip()
        except:
            pass

    if not api_key:
        return "Error: API Key missing."

    openai.api_key = api_key
    openai.api_base = api_base

    prompt_content = ""
    try:
        prompt_path = os.path.join("..", "prompts", "refineNL.txt")

        with open(prompt_path, "r", encoding="utf-8") as f:
            template = f.read()

        # 使用 .format() 方法将变量填入 txt 中的占位符 {original_nl} 和 {code_text}
        prompt_content = template.format(original_nl=original_nl, code_text=code_text)

    except FileNotFoundError:
        return f"Error: Prompt file not found at {prompt_path}"
    except KeyError as e:
        return f"Error: Prompt file contains invalid placeholders. Missing: {e}"
    except Exception as e:
        return f"Error loading prompt: {str(e)}"

    print(f"--- Refining NL with {model_key} (Prompt loaded from file) ---")

    try:
        response = openai.ChatCompletion.create(
            model=real_model_id,
            messages=[
                {"role": "system", "content": "You are a logic consistency checker."},
                {"role": "user", "content": prompt_content}
            ],
            temperature=0.2,
            max_tokens=512
        )
        output = response["choices"][0]["message"]["content"]
        return output.strip()

    except Exception as e:
        print(f"Refinement Error: {e}")
        return f"Could not generate refinement: {str(e)}"


def extract_requirements(raw_text):
    """
    独立模型请求：接收原始 PDF 文本，调用 LLM 提取出干净的需求列表
    """
    # 加载配置
    config = get_local_config()
    models_conf = config.get("models", {})

    # --- 模型选择策略 ---
    # 优先寻找 deepseek 配置，因为该任务对推理能力要求较高且 Prompt 是针对其优化的
    target_key = "deepseek-v3"

    if target_key in models_conf:
        model_key_log = target_key
    elif models_conf:
        # Fallback: 取第一个配置
        target_key = list(models_conf.keys())[0]
        model_key_log = target_key
    else:
        print("[Extract Error] No models configured in config.json.")
        return ["Error: No model configured."]

    _, api_key, api_base, real_model_id = resolve_model_config(target_key)

    if not api_key:
        print(f"[Extract Error] API Key for '{model_key_log}' is missing.")
        return ["Error: API Key not found. Please configure settings."]

    # 2. 设置 OpenAI 环境
    openai.api_key = api_key
    openai.api_base = api_base

    print(f"--- Extracting Requirements with {real_model_id} ---")

    # 3. 构造 Prompt
    system_prompt = ""
    try:
        prompt_dir = os.path.join("..", "prompts")
        md_path = os.path.join(prompt_dir, "extract_requirements.txt")
        with open(md_path, 'r', encoding='utf-8') as f:
            system_prompt = f.read()
    except Exception as e:
        print(f"[Detect Error] Failed to load prompt: {e}")

    # 截取前 15000 字符防止 Token 溢出
    # 注意：如果 PDF 非常大，可能需要更复杂的分块处理逻辑
    user_prompt = f"Raw Text:\n{raw_text[:60000]}"

    # 4. 执行调用
    try:
        response = openai.ChatCompletion.create(
            model=real_model_id,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.1,  # 保持低温度以确保格式稳定
            max_tokens=4096  # 留足输出空间
        )
        content = response["choices"][0]["message"]["content"]

        # 清理可能存在的 Markdown 标记 (```json ... ```)
        content = content.replace("```json", "").replace("```", "").strip()
        # 截取括号包含内容
        start_idx = content.find('[')
        end_idx = content.rfind(']')
        if start_idx != -1 and end_idx != -1:
            # 截取这两个方括号中间的内容（包含方括号）
            content = content[start_idx: end_idx + 1]
        else:
            # 如果没找到方括号，说明模型根本没返回列表，直接报错或返回原始内容
            print("[Extract Warning] No JSON list markers found.")
        # 解析 JSON
        try:
            print(content)
            return json.loads(content)
        except json.JSONDecodeError:
            # 如果模型返回的不是合法 JSON，尝试做简单的分割回退
            print("[Extract Warning] JSON parse failed, returning raw lines.")
            return [line for line in content.split('\n') if line.strip()]

    except Exception as e:
        print(f"[Extract Error] {e}")
        # 返回包含错误信息的列表，防止前端崩溃
        return [f"Error parsing with AI: {str(e)}"]


def apply_user_feedback(args, current_code, user_feedback):
    """
    根据用户的自然语言反馈，修复或调整代码结构。
    """
    context_nl = getattr(args, 'nl', '')


    prompt = f"""You are a code correction assistant.
The user wants to modify the following OnionL/Logic structure code based on specific feedback.

---
Original Requirement (Context):
{context_nl}

Current Code:
{current_code}

User Feedback / Instruction:
{user_feedback}
---

Task:
1. Modify the 'Current Code' strictly according to the 'User Feedback'.
2. Keep the rest of the logic unchanged unless it conflicts with the feedback.
3. Ensure the output is a valid structure (brackets matched, correct operators).
4. Output ONLY the refined code, wrapped in $.
"""

    model_key = args.model
    model_conf, api_key, api_base, real_model_id = resolve_model_config(model_key)

    # 优先从 config.json 获取
    #  如果配置中没有 Key，尝试兼容旧的参数或文件读取方式
    if not api_key:
        keyfile = ""
        if hasattr(args, 'keyfile') and args.keyfile:
            keyfile = args.keyfile
        elif hasattr(args, 'keydir'):
            # 兼容旧逻辑的文件名推断
            filename = "ds_key.txt" if args.model == "deepseek" else "oai_key.txt"
            keyfile = os.path.join(args.keydir, filename)

        if keyfile and os.path.exists(keyfile):
            try:
                with open(keyfile, 'r', encoding='utf-8') as f:
                    api_key = f.read().strip()
            except Exception:
                pass

    if not api_key:
        print(f"[Feedback Error] API Key for model '{model_key}' is missing.")
        return current_code

    # 4. 设置 OpenAI 环境
    openai.api_key = api_key
    openai.api_base = api_base

    print(f"--- Applying User Feedback with {real_model_id} ---")

    try:
        response = openai.ChatCompletion.create(
            model=real_model_id,
            messages=[
                {"role": "system", "content": "You are a helpful expert in formal logic specifications."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
        )
        output = response["choices"][0]["message"]["content"]

        # 提取 $ 包裹的代码
        matches = re.findall(r'\$(.*?)\$', output, re.DOTALL)
        if matches:
            return max(matches, key=len).strip()
        else:
            return output.replace("```python", "").replace("```", "").strip()

    except Exception as e:
        print(f"Feedback Fixer Error: {e}")
        return current_code
