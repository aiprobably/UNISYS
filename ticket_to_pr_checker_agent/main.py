import os
import sys
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    print("API key not found. Please set GEMINI_API_KEY in your environment variables.")
    sys.exit(1)
    
from crew_config import build_crew
from utils import (
    save_report,
    extract_score_from_report,
    calculate_readiness_score,
    score_to_emoji,
    print_banner
)

def main():
    print_banner("Ticket to PR Checker Agent")
    
    # Build the crew
    crew = build_crew()
    
    try:
        result = crew.kickoff()
    except Exception as e:
        print(f"An error occurred during execution: {str(e)}")
        raise
    
    report_text = result.raw if hasattr(result, "raw") else str(result)
    
    score = extract_score_from_report(report_text)
    if score is None:
        score = calculate_readiness_score(report_text)
    if score is None:
        score = 0
    emoji = score_to_emoji(score)

    print("\n" + "-"*70)
    print(report_text)
    print("-"*70)
    print(f"\n{emoji} Readiness score : {score}/100")

    filepath = save_report(report_text, ticket_id="BUG-987")
    print(f"\nReport saved to {filepath}")
    
if __name__ == "__main__":
    main()
   