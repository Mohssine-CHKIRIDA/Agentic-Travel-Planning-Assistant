import streamlit as st
import asyncio
from agent import run_travel_agent, ToolCallLogger

st.title("✈️ Agentic Travel Planner")

query = st.text_input("Describe your trip")

if st.button("Plan My Trip") and query:

    logger = ToolCallLogger()

    with st.spinner("Agent is planning..."):
        output = asyncio.run(
            run_travel_agent(query, logger)
        )

    st.subheader("Agent Tool Calls")

    for event in logger.events:
        with st.expander(
            f"{event['event']} - {event.get('name', '')}"
        ):
            if "input" in event:
                st.write("Input:", event["input"])
            if "output" in event:
                st.write("Output:", event["output"])
            if "error" in event:
                st.error(event["error"])

    st.subheader("Travel Plan")
    st.write(output)