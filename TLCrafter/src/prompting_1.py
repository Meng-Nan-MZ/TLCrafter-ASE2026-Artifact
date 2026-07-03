import os


PROMPT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "prompts"))


def read_prompt_file(name):
    with open(os.path.join(PROMPT_DIR, name), "r", encoding="utf-8") as f:
        return f.read().strip()


def prompt(args):
    prompt_name = getattr(args, "prompt", "")
    nl = getattr(args, "nl", "")

    if "ctl" in prompt_name.lower():
        base = read_prompt_file("zero_shot2.txt")
    elif "stl" in prompt_name.lower():
        base = read_prompt_file("zero_shot1.txt")
    else:
        base = read_prompt_file("spec_stl.txt")

    return f"{base}\n\nNatural Language: {nl}\nFINAL:"

