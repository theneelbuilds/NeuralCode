import argparse

from . import auto
from . import commands
from . import compact
from . import history
from . import session
from .context import reminder
from .home import HOME
from .llm import call_llm
from . import sandbox
from . import settings
from .todos import active_form
from .tools import TOOL_SCHEMAS, execute
from .ui import ui


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true", help="continue the last session")
    parser.add_argument(
        "--home", metavar="DIR",
        help="neural-code's own folder for keys, settings, skills and sessions (default ~/.agents)",
    )
    parser.add_argument("--debug", action="store_true", help="show the raw model response")
    parser.add_argument(
        "--permission-mode", choices=["default", "auto"], default=None,
        help="auto: a reviewer model answers permission questions; you hear only about repeated blocks",
    )
    parser.add_argument(
        "--settings", metavar="FILE",
        help="a settings file, merged over HOME/settings.json and ./.agents/settings.json",
    )
    parser.add_argument(
        "--tools", metavar="NAMES",
        help="comma-separated tools the agent may use (built-in or custom); default all",
    )
    parser.add_argument(
        "--mcp-config", metavar="FILE_OR_JSON", action="append",
        help='MCP servers, as a file or inline JSON: {"mcpServers": {...}}. Repeatable',
    )
    parser.add_argument("--append-system-prompt", metavar="TEXT", help="add text to the system prompt")
    parser.add_argument(
        "--append-system-prompt-file", metavar="FILE", help="add a file's text to the system prompt"
    )
    cli = parser.parse_args()

    settings.load(cli)
    settings.apply()

    ui.banner(sandbox.name(), home=cli.home and str(HOME), auto=auto.ON)

    messages = [settings.system_message()]
    if cli.resume:
        saved = session.all_sessions()
        if saved:
            messages = session.open_session(saved[0]["id"])
            history.strip(messages)
            ui.resumed(messages)
            ui.replay(messages)

    while True:
        user_input = ui.ask()
        if not user_input:
            break

        if user_input.startswith("/"):
            messages = commands.handle(user_input, messages)
            session.save(messages)
            continue

        messages.append({"role": "user", "content": user_input})

        while True:
            injection = reminder()
            ui.injection(injection["content"])

            if history.fit(messages):
                ui.note("dropped old tool output to make this request fit")

            with ui.working(active_form()):
                message, usage = call_llm(messages + [injection], tools=TOOL_SCHEMAS)

            messages.append(message.model_dump(exclude_none=True))
            session.save(messages)
            ui.usage(usage)

            if cli.debug:
                ui.debug(message.model_dump(exclude_none=True))

            if message.content:
                ui.agent(message.content)

            if not message.tool_calls:
                break

            auto.watch(messages)
            for tool_call in message.tool_calls:
                args, result = execute(tool_call)
                ui.tool(tool_call.function.name, args, result)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result,
                })
                session.save(messages)

        history.sweep()   # the turn is over: bin its temp files
        history.strip(messages)  # ...and shrink the tool output it produced

        if compact.needed(usage):
            messages = commands.compact(messages)

    ui.summary()


if __name__ == "__main__":
    main()