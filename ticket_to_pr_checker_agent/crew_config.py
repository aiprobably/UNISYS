import os
from crewai import Crew, Process, LLM
from tasks import build_tasks

def build_crew():
    tasks, agents = build_tasks()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("Gemini API key not found. Please set GEMINI_API_KEY in your environment variables.")
    planning_llm = LLM(
        model='gemini/gemini-2.0-flash',
        temperature=0.3,
        api_key=api_key,
    )
    
    crew = Crew(
        agents=agents,
        tasks=tasks,
        process=Process.sequential,
        verbose=True,
        memory=False,
        planning=True,
        planning_llm=planning_llm,
        cache=True, #only here emb -> 
        output_log_file="crew_run.log"
    )
    return crew


# crewai -> emb -> open spirce hug

# internal -> emb

# input -> (dim, data, ) onject di
# agent(input,data) -> 
