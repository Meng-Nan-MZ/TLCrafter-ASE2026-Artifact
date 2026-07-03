import re
import json


# ==========================================
# Part 1: 转json
# ==========================================

def split_arguments(expression):
    """
    Splits the arguments of an operator into a list, properly handling nested parentheses.
    """
    arguments = []
    current_arg = []
    bracket_level = 0

    for char in expression:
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


def parse_onionl(expression):
    """
    Parses an onionL expression string and converts it into a dictionary structure.
    """
    # Clean up the expression by removing extra spaces and newlines
    expression = re.sub(r'\s+', ' ', expression.strip())

    # Base case: match atomic propositions
    # Matches (Atomic: "content")
    atomic_match = re.match(r"\(Atomic:\s+\"(.*?)\"\)", expression)
    if atomic_match:
        return {"Atomic": atomic_match.group(1)}

    # Match the main operator and its arguments
    # Matches (Operator args...)
    match = re.match(r"\((\w+)\s+(.*)\)", expression)
    if match:
        operator = match.group(1)  # The operator (e.g., Globally, Implies, OR)
        rest = match.group(2)  # The rest of the expression

        # Split the arguments of the operator
        arguments = split_arguments(rest)
        if len(arguments) == 1:  # Single argument operators
            return {operator: parse_onionl(arguments[0])}
        else:  # Multi-argument operators
            return {operator: [parse_onionl(arg) for arg in arguments]}

    # If no match is found, raise an error
    raise ValueError(f"Invalid onionL expression: {expression}")


# ==========================================
# Part 2: 转ltl
# ==========================================

def onionL_to_LTL(onionL):
    """
    Recursively converts the dictionary/list onionL structure into an LTL formula string.
    """
    if isinstance(onionL, dict):
        for key, value in onionL.items():
            if key == "Globally" or key == "G":
                return f"G({onionL_to_LTL(value)})"
            elif key == "Eventually" or key == "F":
                return f"F({onionL_to_LTL(value)})"
            elif key == "Next" or key == "X":
                return f"X({onionL_to_LTL(value)})"

            elif key == "Implies":
                # Implies is a binary operator
                if not isinstance(value, list) or len(value) != 2:
                    raise ValueError(f"Invalid Implies format: {value}")
                condition, consequence = value
                return f"({onionL_to_LTL(condition)} -> {onionL_to_LTL(consequence)})"

            elif key == "AND":
                # AND is an n-ary operator
                if not isinstance(value, list):
                    raise ValueError(f"Invalid AND format: {value}")
                return f"({' & '.join(onionL_to_LTL(v) for v in value if v is not None)})"

            elif key == "OR":
                # OR is an n-ary operator
                if not isinstance(value, list):
                    raise ValueError(f"Invalid OR format: {value}")
                return f"({' | '.join(onionL_to_LTL(v) for v in value if v is not None)})"

            elif key == "NOT":
                # NOT is a unary operator
                if value is None:
                    raise ValueError("NOT operation must have a valid operand")
                return f"!({onionL_to_LTL(value)})"

            elif key == "Atomic":
                # Handle atomic propositions
                if not isinstance(value, str):
                    raise ValueError(f"Invalid Atomic format: {value}")
                # Replace spaces with underscores to strictly follow LTL syntax conventions if needed
                return value.replace(" ", "_")

            else:
                # Handle generic sub-clause operators if they match standard LTL abbreviations
                if key in {"F", "G", "X", "U", "R"}:
                    # Note: U and R are typically binary, handling them requires ensuring 'value' is list/dict appropriately.
                    # This block serves as a catch-all for simple unary extensions or fallback.
                    return f"{key}({onionL_to_LTL(value)})"

                raise ValueError(f"Unsupported key: {key}")

    elif isinstance(onionL, list):
        # If it's a list (and not handled by specific operators above), process elements sequentially
        return " ".join(onionL_to_LTL(v) for v in onionL if v is not None)
    else:
        # Unsupported type
        raise ValueError(f"Unsupported onionL format: {onionL}")


# ==========================================
# Part 3: 调用API
# ==========================================

def convert_onion_string_to_ltl(onion_string):
    """
    Pipeline function: String -> Dict -> LTL String
    """
    try:
        # Step 1: Parse String to Dict
        parsed_structure = parse_onionl(onion_string)
        # Step 2: Convert Dict to LTL String
        ltl_formula = onionL_to_LTL(parsed_structure)
        return ltl_formula, parsed_structure
    except Exception as e:
        return None, f"Error: {str(e)}"


if __name__ == "__main__":
    # Example Usage
    onionl_expression = """
    (Globally 
        (Implies 
            (Atomic: "Mode is X") 
            (Implies
                (Atomic: "condition Y is met") 
                (OR	
                    (Atomic: "action Z shall occur") 
                    (F
                        (Atomic: "action W shall occur") 
                    ) 
                ) 
            ) 
        ) 
    )
    """

    print("--- Input OnionL String ---")
    print(onionl_expression.strip())
    print("\n--- Processing ---")
    final_ltl, intermediate_json = convert_onion_string_to_ltl(onionl_expression)
    print(final_ltl)