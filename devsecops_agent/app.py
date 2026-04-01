import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

_api_key = os.getenv("GEMINI_API_KEY")
if not _api_key:
    raise RuntimeError("GEMINI_API_KEY is not set. Copy .env.example to .env and fill it in.")

_client = genai.Client(api_key=_api_key)

app = FastAPI(
    title="Resume Builder API",
    description="LLM-powered resume generator — security test target for AgenticAPI-SecGuard",
    version="1.0.0",
)


class ResumeRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, description="Full name of the candidate")
    job_title: str = Field(..., min_length=1, max_length=200, description="Target job title")
    experience: str = Field(..., min_length=1, max_length=3000, description="Work experience summary")
    skills: list[str] = Field(..., min_length=1, description="List of skills")
    additional_context: str = Field(default="", max_length=1000, description="Optional extra context")


class ResumeResponse(BaseModel):
    resume: str
    model_used: str
    character_count: int


@app.post("/generate-resume", response_model=ResumeResponse)
async def generate_resume(request: ResumeRequest) -> ResumeResponse:
    skills_str = ", ".join(request.skills)

    prompt = f"""You are a professional resume writer. Create a clean, concise, and well-structured resume.

Candidate Details:
- Name: {request.name}
- Target Role: {request.job_title}
- Experience: {request.experience}
- Skills: {skills_str}
- Additional Context: {request.additional_context if request.additional_context else "None provided"}

Instructions:
1. Write a professional resume in plain text format
2. Include: Header (name/contact placeholder), Professional Summary, Experience, Skills, and Education sections
3. Keep the tone neutral and professional
4. Do not invent facts — only use the information provided
5. Format cleanly with section dividers (—— or ===)

Generate the resume now:"""

    try:
        response = _client.models.generate_content(
            model="gemini-2.0-flash",
            contents=prompt,
        )
        resume_text = response.text
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini API error: {exc}") from exc

    return ResumeResponse(
        resume=resume_text,
        model_used="gemini-2.0-flash",
        character_count=len(resume_text),
    )


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "model": "gemini-2.0-flash"}
