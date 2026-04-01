# responsible for travel agent logic
import re
import logging
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from typing import TypedDict, Optional
import config
from tavily import TavilyClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

try:
    tavily_client = TavilyClient(api_key=config.TAVILY_API_KEY) if config.TAVILY_API_KEY else None
except ImportError:
    logger.warning("Tavily is not installed. Install tavily-python.")
    tavily_client = None
except Exception as e:
    logger.error("Error initializing Tavily client: %s", e)
    tavily_client = None


class TravelState(TypedDict):
    destination: Optional[str]
    dates: Optional[str]
    duration: Optional[int]
    budget: Optional[float]
    nationality: Optional[str]
    interests: Optional[str]
    current_question: int          # FIX H2: was `= int` (assignment), must be `: int` (annotation)
    search_results: dict
    itinerary: Optional[str]


class TravelAgent:
    def __init__(self):
        self.llm = ChatGoogleGenerativeAI(
            model='gemini-2.0-flash',
            google_api_key=config.GEMINI_API_KEY,   # FIX H1: was config.GOOGLE_API_KEY
            max_output_tokens=4096,                  # FIX H3: was max_output_token (singular)
            temperature=0.7
        )

    def guardrail_check(self, state: TravelState):
        prompt = f"""You are a travel assistant guardrail. Check if these inputs are valid for trip planning:
- Destination : {state['destination']}
- Nationality : {state['nationality']}
- Interests   : {state['interests']}

Rules:
- Be LENIENT with spelling variations, typos, and alternate spellings of real places (e.g. "Austia" is clearly Austria — still VALID).
- Be LENIENT with nationalities written informally (e.g. "Indian", "American").
- Only reply INVALID if the input is clearly harmful, abusive, completely nonsensical (random characters), or entirely unrelated to travel.
- Spelling mistakes alone are NOT a reason to reply INVALID.

Reply with VALID if the inputs are recognisable travel-related values.
Reply with INVALID: <reason> only if an input is harmful, abusive, or completely meaningless."""
        response = self.llm.invoke([HumanMessage(content=prompt)])
        text = response.content.strip()
        if text.startswith("INVALID"):
            # FIX M2: slice off "INVALID" prefix precisely instead of replace-all
            return text[len("INVALID"):].lstrip(":").strip()
        return None

    def search_info(self, state: TravelState):
        results = {}
        destination = state['destination']
        dates = state['dates']
        nationality = state['nationality']

        if tavily_client:
            try:
                visa_query = f"recent updated visa requirements for {nationality} to travel to {destination}"
                results['visa'] = tavily_client.search(
                    query=visa_query, search_depth="advanced", max_results=3
                )

                # FIX M3: extract a month name from the date string, fall back to first token
                month = "current"
                if dates:
                    month_match = re.search(
                        r'\b(January|February|March|April|May|June|July|August|'
                        r'September|October|November|December)\b',
                        dates, re.IGNORECASE
                    )
                    month = month_match.group(0) if month_match else dates.split()[0]

                weather_query = f"best time to visit {destination} in {month}, weather conditions and climate"
                results['weather'] = tavily_client.search(
                    query=weather_query, search_depth="advanced", max_results=3
                )

                restaurant_query = f"best vegetarian/vegan restaurants in {destination}"
                results['restaurants'] = tavily_client.search(
                    query=restaurant_query, search_depth="advanced", max_results=3
                )
            except Exception as e:        # FIX L1: still broad but logs properly
                logger.error("Error during Tavily search: %s", e)
                results['error'] = str(e)

        state['search_results'] = results
        return state

    def generate_itinerary(self, state: TravelState):
        search_context = ""
        for category, data in state['search_results'].items():
            if data and 'results' in data:
                search_context += f"\n{category.upper()}:\n"
                for result in data['results'][:2]:
                    # FIX H4: was f"...{""}..." — nested same-quote string, SyntaxError on Py ≤ 3.11
                    search_context += f"- {result.get('content', '')}\n"

        prompt = f"""Create a travel itinerary for:
Destination : {state['destination']}
Dates       : {state['dates']}
Duration    : {state['duration']} days
Budget      : Euro {state['budget']}
Nationality : {state['nationality']}
Interests   : {state['interests']}

Context from search:
{search_context}

Create a markdown itinerary with:
1. Visa requirements (summary with important points)
2. Budget breakdown
3. Day-by-Day plan (morning / afternoon / evening)
4. Restaurant recommendations
5. Useful links (emergency / ambulance / police)

Include realistic time allocations and practical advice based on the context provided."""
        response = self.llm.invoke([HumanMessage(content=prompt)])
        state['itinerary'] = response.content
        return state

    def plan_trip(self, answers: list):
        # FIX M4: validate answer count before doing anything
        if len(answers) < 5:
            return "Please provide all 5 required answers."

        state = TravelState(
            destination=None,
            dates=None,
            duration=None,
            budget=None,
            nationality=None,
            interests=None,
            current_question=0,
            search_results={},
            itinerary=None
        )

        # Parse answers[0]: "Tokyo in June 2025" → destination + dates
        dest_dates = answers[0].split(" in ", 1)   # limit split to 1 to avoid over-splitting
        state['destination'] = dest_dates[0].strip()
        state['dates'] = dest_dates[1].strip() if len(dest_dates) > 1 else "current date"

        # Duration
        try:
            state['duration'] = int(answers[1].split()[0])
        except (ValueError, IndexError):           # FIX L1: specific exceptions
            state['duration'] = 5

        # Budget — FIX M1: strip all non-digit/non-dot chars, parse as float
        try:
            cleaned = re.sub(r'[^\d.]', '', answers[2])
            state['budget'] = float(cleaned) if cleaned else 1000.0
        except ValueError:
            state['budget'] = 1000.0

        state['nationality'] = answers[3]
        state['interests'] = answers[4]

        error = self.guardrail_check(state)
        if error:
            return f"Invalid input: {error}"

        state = self.search_info(state)
        state = self.generate_itinerary(state)
        return state['itinerary']
