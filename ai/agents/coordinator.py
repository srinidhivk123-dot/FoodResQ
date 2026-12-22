"""Optional, stateless Strands integration. No tools or database access."""

import json


def summarize(facts: dict, model_id: str, region: str) -> str:
    from botocore.config import Config
    from strands import Agent
    from strands.models import BedrockModel

    model = BedrockModel(
        model_id=model_id, region_name=region, streaming=False, max_tokens=180,
        boto_client_config=Config(connect_timeout=4, read_timeout=15,
                                  retries={"total_max_attempts": 1}),
    )
    agent = Agent(
        model=model, tools=[], callback_handler=None, retry_strategy=None,
        system_prompt=(
            "Summarize the supplied food rescue status and review step in two short "
            "plain text sentences. Use only provided facts. Never claim an action was "
            "performed, invent recipients or provide commands. Human approval is required."
        ),
    )
    result = agent(json.dumps(facts, sort_keys=True, allow_nan=False))
    text = str(result).strip()
    if result.stop_reason != "end_turn" or not text or len(text) > 1000:
        raise ValueError("Incomplete summary")
    return text
