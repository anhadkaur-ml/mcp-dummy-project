"""Terminal agent that discovers and calls tools through one MCP server."""

import asyncio
import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import ToolMessage
from langchain_groq import ChatGroq
from langchain_mcp_adapters.client import MultiServerMCPClient

from prompt import OUT_OF_SCOPE_MESSAGE, SYSTEM_PROMPT


MCP_SERVER_NAME = "AI Trip Planner Tools"
MCP_SERVER_URL = "http://localhost:3000/mcp"

def show_heading(title: str) -> None:
    line = "-" * 58
    print(f"\n{line}")
    print(f".... {title.center(48)} ....")
    print(line)


async def run_agent() -> None:
    load_dotenv()
    if not os.getenv("GROQ_API_KEY"):
        print("Add GROQ_API_KEY to the .env file.")
        return

    client = MultiServerMCPClient(
        {
            MCP_SERVER_NAME: {
                "url": MCP_SERVER_URL,
                "transport": "streamable_http",
            }
        }
    )
    tools = await client.get_tools()
    model = ChatGroq(
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        temperature=0,
    )
    agent = create_agent(model=model, tools=tools, system_prompt=SYSTEM_PROMPT)

    show_heading("VOYAGER - AI TRIP PLANNER")
    print('Type "exit" to close.\n')

    while True:
        question = input("You: ").strip()
        if question.lower() in {"exit", "quit"}:
            print("Safe journeys!")
            break
        if not question:
            continue

        try:
            result = await agent.ainvoke(
                {"messages": [{"role": "user", "content": question}]}
            )
            if any(isinstance(message, ToolMessage) for message in result["messages"]):
                print(f"\n.... MCP Server: {MCP_SERVER_NAME} ....")
            print(f"\nVoyager:\n{result['messages'][-1].content}\n")
        except Exception as error:
            error_text = str(error).lower()
            if "tool_use_failed" in error_text or "failed to call a function" in error_text:
                print(f"\nVoyager:\n{OUT_OF_SCOPE_MESSAGE}\n")
            else:
                print(f"Error: {error}\n")


def main() -> None:
    asyncio.run(run_agent())


if __name__ == "__main__":
    main()
