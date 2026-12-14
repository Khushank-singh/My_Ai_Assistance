
import json
from pickle import TRUE
from types import SimpleNamespace
from openai import OpenAI
from dotenv import load_dotenv
from tools import TOOLS, run_tool
from Utilities.utilities import log
import os

load_dotenv()  # by default looks for .env file

MAX_STEPS = 5

client = OpenAI(
    base_url=os.getenv("Base_url"),
    api_key=os.getenv("API_KEY")
)

messages = []

messages.append(
    {
        "role": "system",
        "content": "Act as a lawyer and respond with in 50 words."
    }
)


def stream_chat(history):
    stream = client.chat.completions.create(
        model=os.getenv("MODEL"),
        messages=history,
        tools=TOOLS,
        stream=True
    )

    full_response = ""
    calls = {}
    label_printed = False

    for chunk in stream:
        if not chunk.choices[0].delta:
            continue

        delta = chunk.choices[0].delta

        # content streaming
        if delta.content:
            if not label_printed:
                print("Assistant: ", end="", flush=True)
                label_printed = True

            print(delta.content, end="", flush=True)
            full_response += delta.content

        # tool call streaming
        for tc in (delta.tool_calls or []):
            obj = calls.setdefault(
                tc.index,
                SimpleNamespace(
                    id=None,
                    function=SimpleNamespace(
                        name="",
                        arguments=""
                    )
                )
            )

            if tc.id:
                obj.id = tc.id

            if tc.function and tc.function.name:
                obj.function.name += tc.function.name

            if tc.function and tc.function.arguments:
                obj.function.arguments += tc.function.arguments

    if label_printed:
        print()

    calls_list = []
    for key in sorted(calls.keys()):
        calls_list.append(calls[key])

    return full_response, calls_list


def build_tool_calls_payload(tool_calls):
    payload = []

    for tool_call in tool_calls:
        tool_call_dict = {
            "id": tool_call.id,
            "type": "function",
            "function": {
                "name": tool_call.function.name,
                "arguments": tool_call.function.arguments,
            },
        }

        payload.append(tool_call_dict)

    return payload


while True:
    user_input = input("\nKhushank: ")

    if user_input.lower() in ["exit", "quit", "bye", "goodbye"]:
        break

    messages.append(
        {
            "role": "user",
            "content": user_input
        }
    )

    # tool calling within max limit
    for step in range(MAX_STEPS):
        full_response, tool_calls = stream_chat(messages)

        if not tool_calls:
            break

        log(f"step {step + 1}: model requested: {len(tool_calls)} tool calls")

        messages.append({
            "role": "assistant",
            "content": full_response,
            "tool_calls": build_tool_calls_payload(tool_calls)
        })

        # chain tool calling
        for tool_call in tool_calls:
            result = run_tool(tool_call)

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": str(result)
                }
            )

    else:
        # ran out of steps
        fallback = "sorry, i could not finish this task within the step limit."

        messages.append(
            {
                "role": "assistant",
                "content": fallback
            }
        )

        print("Assistant: " + fallback)
        continue
