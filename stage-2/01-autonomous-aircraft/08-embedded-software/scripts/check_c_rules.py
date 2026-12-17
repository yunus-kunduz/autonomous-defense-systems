"""MISRA-oriented static rule scan for the P8 embedded C baseline.

This is a lightweight host-side rule check, not a certified MISRA checker.
It complements GCC 13.3.0 strict warnings and -fanalyzer in the P8 Makefile.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parents[1]

BANNED_CALL_PATTERN = re.compile(
    r"\b(malloc|calloc|realloc|free|alloca|strcpy|strncpy|strcat|strncat|sprintf|vsprintf|"
    r"snprintf|gets|scanf|sscanf|system|popen|fork|setjmp|longjmp)\s*\("
)
BANNED_KEYWORD_PATTERN = re.compile(r"\b(goto|asm|__asm__)\b")
FORBIDDEN_BOUNDARY_PATTERN = re.compile(
    r"\b(cargo_release|release_command|release_actuator|weapon|effector|targeting|"
    r"engagement|fire_control)\b",
    re.IGNORECASE,
)
STDIO_PATTERN = re.compile(r"\b(fopen|fread|fwrite|fclose|fprintf|printf|puts)\s*\(")
INCLUDE_STDIO_PATTERN = re.compile(r"#\s*include\s*<stdio\.h>")
FUNCTION_PATTERN = re.compile(
    r"^(?:static\s+)?(?:inline\s+)?(?:const\s+)?[A-Za-z_][A-Za-z0-9_]*[\s\*]+"
    r"([A-Za-z_][A-Za-z0-9_]*)\s*\([^;{}]*\)\s*\{",
    re.MULTILINE,
)
C_KEYWORDS = {
    "if",
    "for",
    "while",
    "switch",
    "return",
    "else",
    "do",
    "sizeof",
}


def line_number(text: str, offset: int) -> int:
    """Return a 1-based line number for a character offset."""

    return text.count("\n", 0, offset) + 1


def check_forbidden_patterns(path: Path, text: str) -> list[str]:
    """Run banned-construct and safety-boundary checks on one file."""

    violations: list[str] = []
    for pattern, rule in (
        (BANNED_CALL_PATTERN, "banned-unbounded-or-dynamic-function"),
        (BANNED_KEYWORD_PATTERN, "banned-keyword"),
        (FORBIDDEN_BOUNDARY_PATTERN, "excluded-cargo-release-or-effector-interface"),
        (INCLUDE_STDIO_PATTERN, "flight-code-must-not-include-stdio"),
        (STDIO_PATTERN, "flight-code-must-not-call-stdio"),
    ):
        for match in pattern.finditer(text):
            violations.append(
                f"{path}:{line_number(text, match.start())}: {rule}: {match.group(0)!r}"
            )
    return violations


def check_recursion(path: Path, text: str) -> tuple[list[str], int]:
    """Detect direct self-recursion in function bodies."""

    violations: list[str] = []
    function_count = 0
    for match in FUNCTION_PATTERN.finditer(text):
        name = match.group(1)
        if name in C_KEYWORDS:
            continue
        function_count += 1
        brace_index = match.end() - 1
        depth = 0
        end_index = brace_index
        for index in range(brace_index, len(text)):
            char = text[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    end_index = index
                    break
        body = text[brace_index : end_index + 1]
        if re.search(rf"\b{re.escape(name)}\s*\(", body) is not None:
            violations.append(
                f"{path}:{line_number(text, match.start())}: direct-recursion: {name}"
            )
    return violations, function_count


def main() -> int:
    """Run the static rule scan and return a process exit code."""

    roots = [MODULE_ROOT / "include" / "fcc", MODULE_ROOT / "src"]
    files: list[Path] = []
    for root in roots:
        files.extend(sorted(root.glob("*.h")))
        files.extend(sorted(root.glob("*.c")))

    violations: list[str] = []
    functions_scanned = 0
    for path in files:
        text = path.read_text(encoding="utf-8")
        violations.extend(check_forbidden_patterns(path, text))
        file_violations, file_functions = check_recursion(path, text)
        violations.extend(file_violations)
        functions_scanned += file_functions

    if violations:
        print("C static-rule check: FAIL")
        for violation in violations:
            print(f"  {violation}")
        print(f"files_scanned={len(files)} functions_scanned={functions_scanned}")
        return 1

    print("C static-rule check: PASS")
    print(f"files_scanned={len(files)} functions_scanned={functions_scanned}")
    print("rules=no-dynamic-allocation,no-unbounded-string-functions,no-stdio-in-flight-code,")
    print("      no-goto-or-setjmp,no-direct-recursion,no-cargo-release-or-effector-interface")
    return 0


if __name__ == "__main__":
    sys.exit(main())
