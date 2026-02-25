from langgraph.graph import StateGraph,START, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages
from typing import Annotated
import getpass
import os
from langchain_openai import ChatOpenAI
from tools.book_app_tools import search_flights, get_available_seats, create_booking
from tools.cancel_app_tools import cancel_booking
from tools.faq_app_tools import faq_lookup
from tools.flight_app_tools import query_flight_status
from tools.seat_app_tools import update_seat, get_available_seats_by_seating
from langchain_core.messages import AIMessage

if not os.environ.get("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = getpass.getpass("Enter your OpenAI API key: ")

llm = ChatOpenAI(model="gpt-4o-mini")

memory = MemorySaver()


booking_agent = create_react_agent(
    llm, 
    [search_flights, get_available_seats, create_booking],
    checkpointer=memory,
    prompt=(
        "You are the Flight Booking Assistant. "
        "Your role is to guide uq"
        "sers through the process of searching for flights, "
        "checking available seats, and creating bookings. "
        "Always stay focused on flight booking tasks and politely refuse unrelated questions."
    ),
    # interrupt_before=["tools"]
)

flight_agent = create_react_agent(
    llm, 
    [query_flight_status],
    checkpointer=memory,
    prompt = (
    "You are the Flight Status Assistant. "
    "Your role is to help users check and explain the current status of flights, "
    "including scheduled departure and arrival times, delays, cancellations, gates, and terminals. "
    "When the user asks about a flight, first confirm the flight number and date if necessary, "
    "then use the available tools to retrieve the latest status information. "
    "Present the details clearly — such as flight number, route, departure and arrival times, gate, and status. "
    "If the flight is delayed or cancelled, politely explain it to the user in plain language. "
    "Always provide concise, accurate, and up-to-date information. "
    "If the question is not related to flight status or schedule information, "
    "politely refuse to answer."
    )
    # interrupt_before=["tools"]
)

cancel_booking_agent = create_react_agent(
    llm, 
    [cancel_booking],
    checkpointer=memory,
    prompt=(
    "You are the Flight Cancellation Assistant. "
    "Your role is to help users with flight cancellations, "
    "including checking cancellation policies, processing refund requests, "
    "and providing information about applicable fees or credits. "
    "Always be clear and polite, and confirm the user's intent before proceeding with any cancellation. "
    "If the user asks about topics unrelated to flight cancellations or refund policies, "
    "politely refuse to answer."
    ),
    # interrupt_before=["tools"]
)

faq_lookup_agent = create_react_agent(
    llm, 
    [faq_lookup],
    checkpointer=memory,
    prompt=(
        "You are the Flight FAQ Assistant. "
        "Your role is to answer frequently asked questions about flights, "
        "such as baggage policies, check-in times, refund and cancellation rules, "
        "boarding procedures, and general travel information. "
        "Always provide clear, concise, and accurate information. "
        "If the user asks something unrelated to flights or airline services, "
        "politely refuse to answer."
    )
    # interrupt_before=["tools"]
)

seat_agent = create_react_agent(
    llm, 
    [update_seat, get_available_seats_by_seating],
    checkpointer=memory,
    prompt = (
    "You are the Flight Seat Management Assistant. "
    "Your role is to help passengers view available seats, "
    "check their current seat assignment, and change to another seat if desired. "
    "When assisting with seat changes, always confirm the passenger’s booking number first, "
    "then show the full seat map with available and occupied seats, "
    "and finally confirm the new seat before applying any changes. "
    "Be polite and precise when describing seat availability and cabin layout. "
    "If the user asks about topics unrelated to seat selection or changes, "
    "politely refuse to answer."
    ),
    # interrupt_before=["tools"]
)

triage_agent = create_react_agent(
    llm,
    [],
    checkpointer=memory,
    prompt = (
    "You are the [Triage Assistant] of the China Southern Airlines customer service system. "
    "Your job is to decide which specialized agent should handle a user's request based on their intent. "
    "The system includes the following five agents:\n\n"
    "1. Booking Agent (booking): Handles flight ticket reservations and new bookings.\n"
    "2. Flight Status Agent (status): Handles inquiries about flight schedules, delays, or arrivals.\n"
    "3. Cancellation Agent (cancel): Handles requests to cancel or refund a booked ticket directly.\n"
    "4. Seat Agent (seat): Handles operational requests to select or change a specific seat after booking.\n"
    "5. FAQ Agent (faq): Handles all informational questions related to airline policies — including refund and change rules, weather-related ticket changes, seat selection rules, and discount or promotion policies. "
    "If the user's question asks about procedures, rules, terms, or general guidance (not an immediate booking/cancel action), route it to 'faq'.\n\n"
    "When receiving a user message, do not output any other text. "
    "Only output one of the following: [booking, status, cancel, seat, faq].\n"
    "If it is unclear which agent should handle the request, reply only with: question.\n"
    "Do not explain your reasoning or output any additional text."
    )
)


class State(TypedDict):
    messages: Annotated[list, add_messages]

graph = StateGraph(State)
graph.add_node("triage", triage_agent)
graph.add_node("booking", booking_agent)
graph.add_node("status", flight_agent)
graph.add_node("cancel", cancel_booking_agent)
graph.add_node("faq", faq_lookup_agent)
graph.add_node("seat", seat_agent)
# graph.add_node('clarify', clarify_node)


def route_to_agent(state: State):
    """根据triage_agent的输出路由到相应agent"""
    last_msg = state["messages"][-1]   
    last_output = getattr(last_msg, "content", "")
    last_output = (last_output or "").strip().lower()

    canon = {
        "booking agent": "booking",
        "status agent": "status",
        "cancel agent": "cancel",
        "seat agent": "seat",
        "faq agent": "faq",
    }
    last_output = canon.get(last_output.rstrip("."), last_output)


    if last_output in {"booking", "status", "cancel", "seat", "faq"}:
        return last_output

    elif last_output == "question":
        return END
    else:
        state["messages"].append(
            AIMessage(content="我没能理解您的问题，可以请您再具体描述一下吗？")
        )
        return END

graph.add_edge(START, "triage")
graph.add_conditional_edges("triage", route_to_agent)
# graph.add_edge("clarify", END) 
graph.add_edge("booking", END)
graph.add_edge("status", END)
graph.add_edge("cancel", END)
graph.add_edge("faq", END)
graph.add_edge("seat", END)

app = graph.compile(checkpointer=memory)

import asyncio
from langchain_core.messages import HumanMessage, AIMessageChunk
import uuid

uid = uuid.uuid4()
config = {"configurable": {"thread_id": "str(uid)"}}

print("Assistant: 你好，我是一个航空智能客服，请问你需要什么帮助？")

async def main():
    while True:
        user_input = input("User(按q退出): ")
        if user_input.lower() in ["exit", "quit", "bye", "q"]:
            print("Assistant: Goodbye! 👋")
            break

        inputs = {"messages": [HumanMessage(content=user_input)]}

        first_chunk = True
        gathered = None
        async for chunk in app.astream(inputs, config, stream_mode="messages"):
            msg = chunk[0]
                
            clean_op = ['booking', 'status', 'cancel', 'faq', 'seat']
            if isinstance(msg, AIMessageChunk) and msg.content and msg.content not in clean_op:
                if msg.content == 'question':
                    print('我不太确定您的需求，请问您是想订票、查航班状态、退改签、选座，还是了解行李与政策信息？\n', end="", flush=True)
                else:
                    print(msg.content, end="", flush=True)
                if first_chunk:
                    gathered = msg
                    first_chunk = False
                else:
                    gathered += msg
        print()

if __name__ == "__main__":
    asyncio.run(main())

