import os
import time

import openai
from openai import OpenAI

from . import config
from .skills import skills_prompt
from .tools import TOOL_SCHEMAS

client = OpenAI(
    base_url=config.BASE_URL,
    api_key=config.API_KEY,
)

SYSTEM_PROMPT = f"""
You are a coding agent. Your job is to code. Always code.
Use the bash tool to inspect files.
Use write_file to create files and str_replace to edit them.
Answer back to the user once exploration is done.

For any task that takes more than one step, call write_todos first and plan it
out. Send the whole list every time you call it - it replaces the old one.
Keep exactly one task in_progress, mark it done the moment it is finished, and
move the next one to in_progress in the same call. Do not batch up completions
at the end. Skip the tool entirely for single-step tasks; it is noise there.

The current list is injected back to you every turn inside <todos> tags, so
that block - not the transcript - is the truth about where you are.

When you need to understand how something works - where a feature lives, how
data flows, what calls what - send a task subagent instead of grepping your
way there yourself. It explores in its own context window and hands you back
just the findings, so the search does not fill yours. It cannot see this
conversation, so write the question so it stands alone. Do all editing
yourself; the subagent only reads.

Long tool output is cut short, and the whole thing is written to a temp file
whose path is given at the cut. Page through it with head, tail, sed -n or
grep rather than asking for it again. That file only exists for the current
turn, so read it now or re-run the command later.

Your current working directory is: {os.getcwd()}

You have skills available. Each one is a set of instructions for a task.
If a skill matches what the user wants, call read_skill first and follow it.

{skills_prompt()}
"""


TRANSIENT = (
    openai.APIConnectionError,
    openai.APITimeoutError,
    openai.RateLimitError,
    openai.InternalServerError,
)


def cache_marks(messages):
    """Anthropic models only cache up to a marked message (others cache on their own).

    Mark the system prompt, and the last two messages with text: the last is often a
    reminder that is replaced on the next call, so the one before it is what the next
    call can read back from the cache. Copies; the history itself is left alone."""
    if not config.MODEL.startswith("anthropic/"):
        return messages
    texts = [i for i, m in enumerate(messages) if isinstance(m.get("content"), str) and m["content"]]
    marks = set(texts[-2:]) | ({0} if messages and messages[0].get("role") == "system" else set())
    return [
        {**m, "content": [{"type": "text", "text": m["content"], "cache_control": {"type": "ephemeral"}}]}
        if i in marks else m
        for i, m in enumerate(messages)
    ]


def call_llm(messages, tools=None, retries=3):
    """Call the model. `tools=None` sends no tool schemas; pass the list to use tools."""
    last = None
    for attempt in range(retries):
        try:
            kwargs = {"model": config.MODEL, "messages": cache_marks(messages)}
            if tools:
                kwargs["tools"] = tools
            if config.TEMPERATURE is not None:
                kwargs["temperature"] = config.TEMPERATURE
            if config.REASONING_EFFORT:
                kwargs["extra_body"] = {"reasoning": {"effort": config.REASONING_EFFORT}}
            response = client.chat.completions.create(**kwargs)
        except TRANSIENT:
            time.sleep(0.5 * (attempt + 1))
            continue

        if response.choices:
            return _unpack(response)

        last = response
        time.sleep(0.5 * (attempt + 1))

    raise RuntimeError(f"LLM returned no choices after {retries} attempts: {_body(last)}")


def _body(response):
    return response.model_dump(exclude_none=True) if response else None


def _unpack(response):
    message = response.choices[0].message

    usage = response.usage
    completion_details = getattr(usage, "completion_tokens_details", None) if usage else None
    prompt_details = getattr(usage, "prompt_tokens_details", None) if usage else None

    usage = {
        "prompt_tokens": getattr(usage, "prompt_tokens", None) if usage else None,
        "completion_tokens": getattr(usage, "completion_tokens", None) if usage else None,
        "reasoning_tokens": getattr(completion_details, "reasoning_tokens", None),
        "cached_tokens": getattr(prompt_details, "cached_tokens", None),
    }

    return message, usage


if __name__ == "__main__":
    from types import SimpleNamespace

    from .tools import execute

    user_input = input("Enter your prompt> ")

    message, usage = call_llm(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_input},
        ],
        tools=TOOL_SCHEMAS,
    )

    print("\nAgent: ", message.content, "\n")

    if message.tool_calls:
        tool_call = message.tool_calls[0]
        call = SimpleNamespace(
            id=tool_call.id,
            function=SimpleNamespace(
                name=tool_call.function.name,
                arguments=tool_call.function.arguments,
            ),
        )
        args, result = execute(call)
        print("Tool: ", tool_call.function.name, args)
        print(result, "\n")

    print(usage)