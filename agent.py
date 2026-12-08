
import asyncio
import json
import os
import re

from dotenv import load_dotenv
from langchain.mcp import MCPAdapter
from langchain.agents import create_agent
from langchain_groq import ChatGroq
from langchain_core.callbacks import BaseCallbackHandler

load_dotenv()


# ==========================================
# 1. Tool Call Logger
# ==========================================


class ToolCallLogger(BaseCallbackHandler):

    def __init__(self):
        self.events = []

    def on_tool_start(self, serialized, input_str, **kwargs):
        event = {
            "event": "Tool Started",
            "name": serialized.get("name", "Unknown"),
            "input": input_str
        }

        self.events.append(event)
        print(f"\n[TOOL CALL] {event['name']}: {input_str}")

    def on_tool_end(self, output, **kwargs):
        event = {
            "event": "Tool Completed",
            "name": "Tool",
            "output": str(output)
        }

        self.events.append(event)
        print(f"[TOOL RESULT] {output}")

    def on_tool_error(self, error, **kwargs):
        event = {
            "event": "Tool Error",
            "name": "Tool",
            "output": str(error)
        }

        self.events.append(event)
        print(f"[TOOL ERROR] {error}")



# ==========================================
# 2. Initialize LLM
# ==========================================

def get_llm():
    return ChatGroq(
        model="openai/gpt-oss-120b",
        temperature=0
    )


# ==========================================
# 3. Persistent Memory
# ==========================================

MEMORY_FILE = "memory.json"


def load_memory():

    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r", encoding="utf-8") as file:
            return json.load(file)

    return {
        "accommodation": "budget-friendly",
        "interests": ["museums", "historical places"],
        "transport": "public transportation"
    }


def save_memory(memory):

    with open(MEMORY_FILE, "w", encoding="utf-8") as file:
        json.dump(memory, file, indent=4)
async def update_memory(llm, user_request, memory):

    prompt = f"""
Extract travel preferences explicitly stated by the user.

Current memory:
{json.dumps(memory)}

User message:
{user_request}

Return ONLY valid JSON containing preference updates.
Use these keys:
- accommodation
- interests
- transport

Only include preferences explicitly mentioned.
Do not invent preferences.
"""

    response = await llm.ainvoke(prompt)

    try:
        updates = json.loads(response.content)

        for key, value in updates.items():
            if key in ["accommodation", "interests", "transport"]:
                memory[key] = value

        save_memory(memory)

    except (json.JSONDecodeError, TypeError):
        print("Could not extract preferences.")

# ==========================================
# 4. Extract Maximum Budget
# ==========================================

def extract_max_budget(request):

    match = re.search(r"\$\s*(\d+(?:\.\d+)?)", request)

    return float(match.group(1)) if match else None


# ==========================================
# 5. Planner Agent
# ==========================================

async def planner_agent(user_request, tools, logger, memory):

    planner = create_agent(
        model=get_llm(),
        tools=tools,
        system_prompt=f"""
You are a travel planning agent.

USER PREFERENCES FROM MEMORY:
{json.dumps(memory, indent=4)}

Use these preferences when creating itineraries.

Instructions:
- Respect the requested destination and duration.
- Respect the maximum budget.
- Use the MCP budget estimation tool.
- Include accommodation, food, transport and attractions.
- Give a clear cost breakdown in USD.
- Make sure the total matches the cost breakdown.
- Clearly state assumptions.
- Do not invent confirmed prices.
- If previous feedback is provided, correct the identified problems.
"""
    )

    response = await planner.ainvoke(
        {
            "messages": [
                {"role": "user", "content": user_request}
            ]
        },
        config={"callbacks": [logger]}
    )

    return response["messages"][-1].content


# ==========================================
# 6. Critic Agent
# ==========================================

async def critic_agent(llm, itinerary, user_request):

    prompt = f"""
You are a strict travel itinerary critic.

USER REQUEST:
{user_request}

PROPOSED ITINERARY:
{itinerary[:5000]}

Check:
1. Correct destination and duration.
2. Cost breakdown consistency.
3. Whether the total is within the requested budget.
4. Whether important assumptions are identified.
5. Whether user preferences from memory are respected.

Do not require flight costs if they were not provided.
Do not invent additional requirements.

Return exactly:
APPROVED: YES or NO
FEEDBACK: A short explanation
"""

    response = await llm.ainvoke(prompt)

    content = response.content.strip()

    approved = re.search(
        r"APPROVED:\s*YES",
        content,
        re.IGNORECASE
    ) is not None

    feedback_match = re.search(
        r"FEEDBACK:\s*(.*)",
        content,
        re.IGNORECASE | re.DOTALL
    )

    feedback = (
        feedback_match.group(1).strip()
        if feedback_match
        else content
    )

    return {
        "approved": approved,
        "feedback": feedback
    }


# ==========================================
# 7. Python Budget Validation
# ==========================================

def validate_budget(itinerary, max_budget):

    matches = re.findall(
        r"(?:grand total|total cost|estimated total|total)"
        r"[^$\n]*\$\s*(\d+(?:\.\d+)?)",
        itinerary,
        re.IGNORECASE
    )

    if not matches:
        return {
            "approved": False,
            "total": None,
            "feedback": "No clear total cost found in the itinerary."
        }

    total = float(matches[-1])

    if max_budget is None:
        return {
            "approved": True,
            "total": total,
            "feedback": "No maximum budget specified."
        }

    return {
        "approved": total <= max_budget,
        "total": total,
        "feedback": (
            f"Total: ${total:.2f} / Maximum: ${max_budget:.2f}"
        )
    }


# ==========================================
# 8. Main Travel Agent
# ==========================================

async def run_travel_agent(user_request, logger):

    # Load persistent preferences
    memory = load_memory()
    llm = get_llm()

    await update_memory(
        llm,
        user_request,
        memory
    )

    print("\nUPDATED MEMORY:")
    print(json.dumps(memory, indent=4))

    print("\nUSER MEMORY:")
    print(json.dumps(memory, indent=4))

    async with MCPAdapter(
        "http://127.0.0.1:3333/mcp"
    ) as adapter:

        tools = await adapter.list_tools()

        print("\nAvailable tools:")
        for tool in tools:
            print("-", tool.name)

        llm = get_llm()
        max_budget = extract_max_budget(user_request)

        current_request = user_request

        for attempt in range(1, 4):

            print(f"\n========== ATTEMPT {attempt}/3 ==========")

            # Generate itinerary
            itinerary = await planner_agent(
                current_request,
                tools,
                logger,
                memory
            )

            print("\nPROPOSED ITINERARY:")
            print(itinerary)

            # Validate budget with Python
            budget = validate_budget(
                itinerary,
                max_budget
            )

            print("\nBUDGET VALIDATION:")
            print(budget)

            # Review itinerary with critic
            review = await critic_agent(
                llm,
                itinerary,
                user_request
            )

            print("\nCRITIC REVIEW:")
            print(review)

            # Both validations must pass
            if budget["approved"] and review["approved"]:

                save_memory(memory)

                return (
                    f"{itinerary}\n\n"
                    f"========== FINAL VALIDATION ==========\n"
                    f"Critic: Approved\n"
                    f"{budget['feedback']}"
                )

            # Ask planner to improve the itinerary
            current_request = f"""
Original request:
{user_request}

Previous itinerary:
{itinerary}

Budget validation:
{budget['feedback']}

Critic feedback:
{review['feedback']}

Generate an improved itinerary.
Correct the identified problems.
Include one clear and consistent final estimated total in USD.
"""

        save_memory(memory)

        return (
            "Could not generate an approved itinerary after 3 attempts.\n\n"
            f"Last itinerary:\n{itinerary}"
        )


# ==========================================
# 9. Run Agent
# ==========================================

if __name__ == "__main__":

    request = (
    "Plan a 5-day trip to Paris with a maximum budget of $600. "
    "I prefer luxury hotels, museums and walking."
)

    logger = ToolCallLogger()

    result = asyncio.run(
        run_travel_agent(request, logger)
    )

    print("\n========== FINAL TRAVEL PLAN ==========")
    print(result)
