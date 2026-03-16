"""
LangGraph agent for WhatsApp chatbot.
Simple graph: takes user message → calls LLM → returns response.
Uses SQLite checkpointer for conversation memory per phone number.
"""

import sqlite3
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver  # requires langgraph-checkpoint-sqlite
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage
from typing import Annotated, TypedDict
from langgraph.graph.message import add_messages


# --- State Definition ---
class State(TypedDict):
    """Conversation state - just a list of messages."""
    messages: Annotated[list, add_messages]


# --- System Prompt ---
SYSTEM_PROMPT = """You are a helpful WhatsApp assistant. Keep your responses concise 
and conversational since this is a chat interface. Use short paragraphs. 
Avoid markdown formatting (no **, no ##, no bullet points with -) since 
WhatsApp doesn't render markdown well. Use plain text and emojis instead."""


# --- LLM Node ---
def chatbot(state: State) -> State:
    """Call the LLM with conversation history."""
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0.7)
    
    # Prepend system message to the conversation
    messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
    
    response = llm.invoke(messages)
    return {"messages": [response]}


# --- Build the Graph ---
def create_graph():
    """Create and compile the LangGraph agent with SQLite memory."""
    
    # Build graph
    graph_builder = StateGraph(State)
    graph_builder.add_node("chatbot", chatbot)
    graph_builder.add_edge(START, "chatbot")
    graph_builder.add_edge("chatbot", END)
    
    # SQLite checkpointer — use a direct connection (not the context manager)
    conn = sqlite3.connect("conversations.db", check_same_thread=False)
    checkpointer = SqliteSaver(conn)
    
    graph = graph_builder.compile(checkpointer=checkpointer)
    return graph


# --- Single global graph instance ---
graph = create_graph()


async def get_ai_response(user_message: str, phone_number: str) -> str:
    """
    Run the LangGraph agent for a given user message.
    Uses phone_number as thread_id so each user has their own conversation history.
    """
    config = {"configurable": {"thread_id": phone_number}}
    
    input_state = {"messages": [HumanMessage(content=user_message)]}
    
    result = graph.invoke(input_state, config=config)
    
    # Extract the last AI message
    ai_message = result["messages"][-1].content
    return ai_message
