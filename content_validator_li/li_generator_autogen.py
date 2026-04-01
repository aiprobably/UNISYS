#pipeline researcher -> writer -> validator

#diff
# agents are  async 
# tools are FunctionTool objects, not decorated functions
# Teams (RoundRobinGroupChat) replace Crew+ProcessLookupError
# no Task in Autogen - instriuction meesahge
# OpenAiCHAtcomple

#basic -> devsecops api,mcp oauth2.1 

import os
import json
import asyncio
from dotenv import load_dotenv
from tavily import TavilyClient

# AutoGen v0.4 imports
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_agentchat.conditions import TextMentionTermination
from autogen_ext.models.openai import OpenAIChatCompletionClient
from autogen_core.models import ModelInfo, ModelFamily
from autogen_core.tools import FunctionTool
from unittest import result

load_dotenv()

GEMINI_KEY = os.getenv("GEMINI_API_KEY")
TAVILY_KEY = os.getenv("TAVILY_API_KEY")

if not GEMINI_KEY:
    raise EnvironmentError("Gemini api key not set in .env")
if not TAVILY_KEY:
    raise EnvironmentError("Tavily api key not set in .env")

#gemin api bedrock 
gemini_client = OpenAIChatCompletionClient(
    model="gemini-2.0-flash",
    api_key=GEMINI_KEY,
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    model_info=ModelInfo(
        vision=False,
        function_calling=True,
        json_output=False,
        structured_output=False,
        family=ModelFamily.UNKNOWN,
    ),
)

#tavily seach web 
def search_web(query: str) -> str:
    try:
        client = TavilyClient(api_key=TAVILY_KEY)
        response=client.search(
            query=query,
            search_depth="advanced",
            max_results=3,
        )
        results = response.get("results",[])
        if not results:
            return f"No results found {query}"
        
        output = f"Results for '{query}':\n"
        for i, r in enumerate(results,1):
            output += (
                f"\n[{i} {r.get('title', 'No Title')}]\n"
                f"  {r.get('url','')}\n"
                f"  {r.get('content','')}\n"
            )
        return output
    except Exception as e:
        return f"Error searching web: {str(e)}"
    
#wrap function Auton Functiontool 
search_tool = FunctionTool(search_web,
                           description='Search the internet for recent data, trends, and expert opinion on any topic')

#agent-1
researcher = AssistantAgent(
    name="Researcher",
    model_client=gemini_client,
    tools=[search_tool],
    system_message="""You are an expert Research Specialist for LinkedIn content.

Your job — call search_web() at least 3 times using different queries:
  1. "<topic> statistics 2024"
  2. "<topic> latest trends"
  3. "<topic> expert insights"

Then synthesize into a clean JSON block:
```json
{
  "key_facts": ["3-5 specific statistics or data points"],
  "trending_angles": ["2-3 current angles or hooks"],
  "hook_opportunities": ["2-3 strong opening lines"],
  "sources": ["URLs used"]
}
```
Return ONLY the JSON block. No extra commentary.""",
)

#agent-2
writer = AssistantAgent(
    name="Writer",
    model_client=gemini_client,
    system_message="""You are a professional LinkedIn Content Writer.

Read the Researcher's JSON output and write a LinkedIn post.

LinkedIn best practices:
- First line = strong hook (makes people stop scrolling)
- 1-2 sentence paragraphs with blank lines between them
- Weave in 1-2 statistics naturally
- End with a question or CTA
- 150-300 words optimal

Post structure by type:
- story: Hook -> Anecdote -> Lesson -> CTA
- hot-take: Contrarian hook -> Evidence -> Invite debate
- announcement: News -> Why it matters -> Next steps
- thought-leader: Insight -> Evidence -> Takeaway -> CTA

Return a JSON block:
```json
{
  "post_content": "full LinkedIn post text here",
  "hook": "just the first line",
  "word_count": 0,
  "facts_used": ["which research points you used"]
}
```""",
)

#agent - 3
validator = AssistantAgent(
    name="Validator",
    model_client=gemini_client,
    system_message="""You are a Linkedin Content Quality Validator.
    
Review the Writer's post and validate:
- Accuracy : Do statistics match the research?
- Hook: Is this first line compelling enougn to stop scorolling?
- Authenticity : Does it sound human, not robotic?
- Cliche check : flag and remove any of:
    I'm humbles to announce....
    Excited to share.....
    In today's fast paces world...
    Game Changer / disruptive / synergy
- Structure : Short paragraph, good spacing
- CTA: Does it end with a question or call to action?

Return a JSON block followed by POST_COMPLETE on its own line:
```json
{
  "score": 8,
  "cringe_flags": ["any cliches found?"],
  "suggestions":["1-2 improvements"],
  "final_post":"the polished, ready to post version",
  "final_verdict":ready to post
}
```
POST_COMPLETE
""",
)


async def generate_post(topic, tone, post_type):
    print(f"\n{'='*60}")
    print(f"    Linkedin Post Generator Agent")
    print(f"    Topic:{topic} | Tone: {tone} | Type: {post_type}")
    print(f"\n{'='*60}")
    
    #RoundRobinGroupChat cycel agent research -> writer -> validator
    termination = TextMentionTermination("POST_COMPLETE")
    
    team = RoundRobinGroupChat(
        participants = [researcher, writer, validator],
        termination_condition=termination,
        max_turns=6
    )
    
    task = (
        f"Generate a LinkedIn post with this brief:\n"
        f"Topic: {topic}\n"
        f"Tone: {tone}\n"
        f"Type: {post_type}\n"
        f"Researcher: search the web 3 times, return your json research data\n"
        f"Writer: use the research JSON, write the post, return your JSON\n"
        f"Validator: review and polish the post, return your final JSON verdict"
    )
    
    try:
        result = await team.run(task=task)
    except Exception as e:
        print(f"Error in team run: {e}")
        raise
    
    #print each agent turn as it was recorded
    for msg in result.messages:
        src = getattr(msg, 'source', 'Unknown')
        content = getattr(msg, 'content', '')
        if src == "user":
            continue
        #tool-call message, 
        if isinstance(content, list):
            text = "\n".join(
                getattr(item, "content",str(item)) if not isinstance(item, str) else item
                for item in content
            )
        else:
            text = content
        if text:
            print(f"\n{'-'*60}")
            print(f"    [{src.upper()} ]")
            print(f"\n{'-'*60}")
            print(text)
            
    print("\n" + "="*60)
    print("Final Linkedin Post")
    print("="*60)

    final_content = None
    for msg in reversed(result.messages):
        if hasattr(msg, "source") and msg.source == 'Validator':
            final_content = getattr(msg, 'content', "")
            break
    
    if final_content:
        try:
            clean = final_content
            if "```json" in clean:
                clean = clean.split("```json")[1].split("```")[0].strip()
            elif "```" in clean:
                clean = clean.split("```")[1].split("```")[0].strip()
            clean = clean.replace("POST_COMPLETE","").strip()
            
            data = json.loads(clean)
            print(f"\n{data.get('final_post','')}")
            print(f"\n{'-'*60}")
            print(f"Score: {data.get('score', 'N/A')}/10")
            print(f"Verdict : {data.get('final_verdict', 'Not Available')}")
            if data.get('cringe_flags'):
                print(f"Clichés Found: {', '.join(data.get('cringe_flags', []))}")
            if data.get('suggestions'):
                print("Suggestions:")
                for s in data['suggestions']:
                    print(f"  • {s}")
        except (json.JSONDecodeError, KeyError, IndexError):
            print(final_content.replace("POST_COMPLETE", "").strip())
            
    print(f"\n{'='*60}\n")
    
def main():
    topic = input("Enter your topic/idea: ").strip()
    if not topic:
        print("No topic entered. Exiting.")
        return
    print("\nTone options: professional | casual | thought-leader")
    tone = input("Tone (default:professional): ").strip() or "professional"
    
    print("\nPost Type: story | hot-take | announcement | lesson-learned |thought-leader")
    post_type = input("Post Type (default: thought-leader): ").strip() or "thought-leader"
    asyncio.run(generate_post(topic, tone, post_type))
    
if __name__ == "__main__":
    main()