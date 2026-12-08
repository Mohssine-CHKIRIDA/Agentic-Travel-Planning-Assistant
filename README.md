# Agentic Travel Planner

An AI-powered travel planning application built with **LangChain**,
**Groq**, **Model Context Protocol (MCP)**, **FastMCP**, **Streamlit**,
and **Docker**.

The application generates travel itineraries, estimates budgets through
an MCP tool, checks proposed plans with a critic agent, and can reuse
travel preferences through persistent JSON memory.

## Features

-   **Travel planning:** generates multi-day itineraries based on a
    destination, duration, and user requirements.
-   **MCP tool integration:** discovers and calls the `estimate_budget`
    tool exposed by a FastMCP server.
-   **Tool-call logging:** records tool starts, results, and errors for
    display in the application.
-   **Critic agent:** reviews the generated itinerary for consistency,
    budget compliance, and whether the request was respected.
-   **Budget validation:** checks the estimated total against the user's
    maximum budget.
-   **Automatic replanning:** asks the planner to improve the itinerary
    when validation or critic review fails, with up to three attempts.
-   **Persistent memory:** stores travel preferences in `memory.json`
    and reuses them in later requests.
-   **Preference extraction:** uses the LLM to extract explicitly stated
    preferences from user messages.
-   **Streamlit interface:** provides a graphical interface for
    submitting requests and viewing results.
-   **Docker support:** runs the MCP server in a container, with Docker
    Compose support.

## Architecture

``` text
                 User
                  |
                  v
            Streamlit UI
                  |
                  v
          Travel Agent (Python)
             /          \
            v            v
       Planner Agent   Critic Agent
            |
            | MCP over HTTP
            v
      FastMCP MCP Server
            |
            v
       estimate_budget

       memory.json
       (saved preferences)
```

### Main components

  -----------------------------------------------------------------------
  Component                           Responsibility
  ----------------------------------- -----------------------------------
  `app.py`                            Streamlit user interface

  `agent.py`                          Orchestrates planning, tool calls,
                                      critic review, budget validation,
                                      replanning, and memory

  `server.py`                         Defines and exposes MCP tools using
                                      FastMCP

  `Dockerfile`                        Builds the MCP server image

  `docker-compose.yml`                Starts the MCP server container

  `memory.json`                       Stores travel preferences between
                                      runs

  `.env`                              Stores the Groq API key
  -----------------------------------------------------------------------

## Requirements

-   Python 3.10 or newer
-   Docker Desktop (for containerized MCP server)
-   A Groq API key
-   Python dependencies used by the project

## Setup

### 1. Clone or open the project

Open a terminal in the project directory.

### 2. Create and activate a virtual environment

**Windows PowerShell:**

``` powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use:

``` powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

Install the packages used by the project:

``` powershell
pip install streamlit python-dotenv langchain langchain-groq fastmcp
```

The project also uses LangChain's MCP integration:

``` python
from langchain.mcp import MCPAdapter
```

If your environment requires additional or compatible package versions
for this integration, use the versions that were tested with your
working environment. You can save the installed environment with:

``` powershell
pip freeze > requirements.txt
```

For a reproducible setup, install from that file in a fresh environment:

``` powershell
pip install -r requirements.txt
```

### 4. Configure the Groq API key

Create a `.env` file in the project root:

``` env
GROQ_API_KEY=your_groq_api_key
```

Do not commit `.env` or expose your API key.

The current agent configuration uses:

``` python
ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0
)
```

## Run the project

The MCP server must be running before the agent tries to connect to it.

### Option A: Run the MCP server locally

In terminal 1:

``` powershell
python server.py
```

The server should listen on:

``` text
http://127.0.0.1:3333/mcp
```

For local execution, `server.py` can bind to `127.0.0.1`.

### Option B: Run the MCP server with Docker Compose

The containerized server must bind to `0.0.0.0` inside the container.

In `server.py`:

``` python
if __name__ == "__main__":
    server.run(
        transport="http",
        host="0.0.0.0",
        port=3333
    )
```

Build and start the container:

``` powershell
docker compose up -d --build
```

Check its status and logs:

``` powershell
docker compose ps
docker compose logs -f
```

The MCP endpoint remains accessible from the Windows host at:

``` text
http://127.0.0.1:3333/mcp
```

Stop the container:

``` powershell
docker compose down
```

### Start the Streamlit application

In another terminal, activate the virtual environment if necessary, then
run:

``` powershell
streamlit run app.py
```

Open the local URL printed by Streamlit, usually:

``` text
http://localhost:8501
```

Submit a travel request through the interface.

## Example request

``` text
Plan a 5-day trip to Barcelona with a maximum budget of $600.
I prefer museums and walking.
```

The agent uses the saved preferences, calls the MCP budget tool,
generates an itinerary, validates the estimated total, and asks the
critic to review the result. If a check fails, it can request an
improved itinerary.

## Memory

Travel preferences are stored in `memory.json`. The file is created when
the application first initializes memory.

Example:

``` json
{
  "accommodation": "budget-friendly",
  "interests": [
    "museums",
    "historical places"
  ],
  "transport": "public transportation"
}
```

The preference extraction step uses the LLM to identify preferences
explicitly mentioned by the user and update the memory file. Review the
resulting file if you want to verify or edit saved preferences.

## MCP tool

The current MCP server exposes:

  -----------------------------------------------------------------------
  Tool                    Inputs                  Purpose
  ----------------------- ----------------------- -----------------------
  `estimate_budget`       `destination`, `days`   Returns a basic
                                                  estimated budget

  -----------------------------------------------------------------------

The current example implementation uses a simple calculation:

``` python
base_cost = 100
return base_cost * days
```

This is a demonstration tool, not a live travel-price service. Its
estimate should not be treated as a real quote.

## Project structure

``` text
lab3/
├── app.py                 # Streamlit interface
├── agent.py               # Planner, critic, validation, and memory
├── server.py              # FastMCP server and budget tool
├── Dockerfile             # Docker image for the MCP server
├── docker-compose.yml     # MCP server service
├── memory.json            # Persistent travel preferences (created at runtime)
├── .env                   # Groq API key (create locally; do not commit)
├── requirements.txt       # Python dependencies (recommended)
└── README.md
```

## Important notes and current limitations

-   The budget tool is intentionally simplistic and does not retrieve
    live prices.
-   Budget validation currently extracts a total from the generated
    itinerary text. This text-based approach can fail if the model
    changes its wording or formatting.
-   The critic is an LLM-based reviewer; its approval is not a guarantee
    that prices, opening hours, or travel details are accurate.
-   The planner should clearly label assumptions and unverified prices.
    Verify real-world travel information before booking.
-   Memory is stored locally in a JSON file. It is not a vector database
    or a multi-user memory service.
-   The current memory extraction updates preferences explicitly stated
    in the user's message; it should not infer unstated preferences.
-   Keep API keys out of source control. Add `.env`, `venv/`, and other
    local artifacts to `.gitignore`.

## Lab concepts demonstrated

### Why MCP instead of hard-coding tools?

MCP provides a standard interface between an AI application and external
tools. A separate MCP server can expose tools for reuse by different
clients, reducing tight coupling between the agent and each tool
implementation.

### Where does autonomy emerge?

The agent can choose to call an available tool, produce a plan, evaluate
feedback, and request another plan when checks fail. The
planner--critic--replanning loop provides a basic form of iterative
agent behavior. The workflow is still bounded by the instructions,
available tools, and maximum number of attempts.

### Security considerations

-   Treat tool inputs and outputs as untrusted data.
-   Validate tool arguments and returned values.
-   Limit tools to the minimum permissions they need.
-   Protect API keys and other secrets.
-   Restrict network exposure of MCP servers.
-   Log tool activity without exposing sensitive information.
-   Require user confirmation before consequential actions such as
    purchases or bookings.

## License

Add a license if you intend to distribute or publish this project.
