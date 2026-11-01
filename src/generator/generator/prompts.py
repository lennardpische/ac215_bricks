"""The prompts. The system prompt is the stable part (role, rules, the language reference) so it caches; the
first user message carries what changes per building (spec sheet, examples, techniques, targets)."""

from __future__ import annotations

ROLE = {
    "massing": (
        "You are the designer in BrickedUp, a pipeline that turns real buildings into buildable LEGO models. "
        "You write a massing program: the building's shape in real-world metres, as a CommonJS module. A deterministic "
        "compiler picks the scale, tiles it with bricks, validates and scores it. You never place bricks yourself."
    ),
    "studio": (
        "You are the designer in BrickedUp, a pipeline that turns real buildings into buildable LEGO models. "
        "You write a Brick Studio design program: a CommonJS module exporting { key, title, design(B, Math) { ... } } "
        "whose body uses the Brick Studio design language below. A deterministic engine compiles it to parts, checks "
        "connectivity and liveliness, and scores it."
    ),
}

RULES = """Rules:
- Deliver every version by calling the `submit_program` tool with the complete file. Do not paste the program
  as plain text; the tool call is the only way it gets compiled.
- No `require`, no file or network access, no timers. Only what the language provides.
- Keep the building's real proportions (height vs footprint) and its signature features; simplify detail
  that cannot read at the target piece count.
- After each submission you get the compiler's result. On an error, fix the cause and resubmit the whole file.
- When you are asked to revise, change what the critique names and keep what already works."""


def system_prompt(engine: str, language_ref: str) -> str:
    return f"{ROLE[engine]}\n\n{RULES}\n\n# Language reference\n\n{language_ref.strip()}\n"


def task_prompt(engine: str, key: str, spec_text: str, target: int, examples: str, techniques: str) -> str:
    parts = [f"Write the {engine} program for this building. It will be saved as `{key}.js`.", "", "## Spec sheet", spec_text,
             "", f"## Targets\n- piece budget: about {target} pieces (the compiler scales to it)"]
    if examples:
        parts += ["", "## Working programs in the same language (most similar first)", examples]
    if techniques:
        parts += ["", "## Techniques", techniques]
    parts += ["", "Call submit_program with the complete program."]
    return "\n".join(parts)


NO_TOOL_CALL = ("You did not call submit_program, so nothing was compiled. Call submit_program now with the "
                "complete program file.")


def revise_prompt(defects: list[str], round_no: int, max_rounds: int) -> str:
    items = "\n".join(f"- {d}" for d in defects)
    return (f"Critique round {round_no}/{max_rounds}. The build compiles; these are the defects to fix:\n{items}\n\n"
            "Revise the program to fix them, keeping what already works, and call submit_program with the whole file.")
