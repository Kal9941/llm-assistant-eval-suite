"""The judge, as a promptfoo provider. For now only the stub that proves the harness."""

import json
import os
from typing import Any


def call_api(prompt: str, options: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    if os.environ.get("EVAL_JUDGE") != "stub":
        raise NotImplementedError("the Claude judge comes with the first real run")
    return {"output": json.dumps({"pass": True, "score": 1, "reason": "stub"})}
