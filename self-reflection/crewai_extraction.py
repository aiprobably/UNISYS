import json
import os
import re
import sys
import logging
import tempfile
from datetime import datetime
from crewai import Agent, Task, Crew, Process
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv
import PyPDF2



load_dotenv()

# I3: use logging instead of print()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# M3: cap how many learnings are kept in memory
MEMORY_CAP = 50


class DocumentProcessor:
    def __init__(self):
        # L2: memory path relative to script file, not cwd
        self.memory_file = os.path.join(os.path.dirname(__file__), "memory.json")
        self.memory = self.load_memory()

        self.llm = ChatGoogleGenerativeAI(
            model="gemini-2.0-flash",
            google_api_key=os.getenv("GOOGLE_API_KEY"),
            temperature=0.1,
            max_output_tokens=8192,
        )

        self.extraction_agent = self.create_extraction_agent()
        self.validation_agent = self.create_validation_agent()
        self.reflection_agent = self.create_reflection_agent()

    # ── Memory ────────────────────────────────────────────────────────────────

    def load_memory(self):
        if os.path.exists(self.memory_file):
            with open(self.memory_file, 'r') as f:
                return json.load(f).get('learnings', [])
        return []

    def save_memory(self):
        # H3: atomic write — write to temp file then rename to avoid corruption
        tmp_fd, tmp_path = tempfile.mkstemp(
            dir=os.path.dirname(self.memory_file), suffix=".tmp"
        )
        try:
            with os.fdopen(tmp_fd, 'w') as f:
                json.dump({'learnings': self.memory}, f, indent=2)
            os.replace(tmp_path, self.memory_file)
        except Exception:
            os.unlink(tmp_path)
            raise

    def format_memory_for_context(self):
        if not self.memory:
            return "No previous learnings available."
        memory_text = "LEARNED PATTERNS:\n"
        for learning in self.memory[-3:]:
            memory_text += f"- {learning['correction']}\n"
        return memory_text

    # ── Agents ────────────────────────────────────────────────────────────────

    def create_extraction_agent(self):
        return Agent(
            role='Paystub Data Extractor',
            goal='Extract structured key information from paystub documents with high accuracy',  # I2: typo
            backstory='Expert at reading paystubs and learning from mistakes',
            llm=self.llm,
            verbose=True,
        )

    def create_validation_agent(self):
        return Agent(
            role='Data Validator',
            goal='Validate extracted data for errors',
            backstory='Meticulous validator who catches inconsistencies',  # I2: typo
            llm=self.llm,
            verbose=True,
        )

    def create_reflection_agent(self):
        return Agent(
            role='Learning Analyst',
            goal='Analyze mistakes and update learning rules',
            backstory='Self-reflection expert who learns from errors',
            llm=self.llm,
            verbose=True,
        )

    # ── Tasks ─────────────────────────────────────────────────────────────────

    def create_extraction_task(self, document_text):
        memory_context = self.format_memory_for_context()
        return Task(
            description=f"""Extract paystub data from this document:
{memory_context}

DOCUMENT:
{document_text}

Return ONLY valid JSON:
{{
    "employee_name": "string",
    "pay_period_start": "YYYY-MM-DD",
    "pay_period_end": "YYYY-MM-DD",
    "pay_date": "YYYY-MM-DD",
    "gross_pay": number,
    "net_pay": number,
    "total_deductions": number,
    "ytd_gross": number,
    "confidence": float between 0.0 and 1.0
}}

Look for explicit values like "Pay Date", "Gross Pay", "Net Pay".""",
            agent=self.extraction_agent,
            expected_output="Structured JSON with only the required fields"
        )

    def create_validation_task(self, extraction_task):
        return Task(
            description="""Validate the paystub data extracted by the previous task.

Check:
1. pay_date >= pay_period_start
2. pay_date >= pay_period_end
3. gross_pay >= net_pay
4. gross_pay = net_pay + total_deductions (within rounding tolerance of 0.02)
5. All dates are valid YYYY-MM-DD format
6. All numbers are positive
7. Employee name is not empty
8. All required fields present

Return JSON:
{
    "is_valid": true or false,
    "errors": [{"field": "name", "message": "error description"}]
}""",
            agent=self.validation_agent,
            # M2: pass extraction task as context so CrewAI shares output directly
            context=[extraction_task],
            expected_output="JSON validation report"
        )

    def create_reflection_task(self, errors_summary):
        # H4: only pass errors summary, NOT the full document text
        return Task(
            description=f"""Analyze these paystub extraction errors and produce a correction rule:

ERRORS: {errors_summary}

Return JSON:
{{
    "mistake_description": "what went wrong",
    "correction_rule": "specific rule to prevent this next time",
    "confidence": float between 0.0 and 1.0
}}""",
            agent=self.reflection_agent,
            expected_output="JSON learning analysis"
        )

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _parse_json_result(result) -> dict:
        """M1: single shared JSON parser instead of copy-pasted blocks."""
        result_str = str(result).strip()
        # Strip markdown code fences
        match = re.search(r'```(?:json)?\s*([\s\S]*?)```', result_str)
        if match:
            result_str = match.group(1).strip()
        return json.loads(result_str)

    # ── PDF ───────────────────────────────────────────────────────────────────

    def extract_text_from_pdf(self, pdf_path):
        # L1: handle corrupt / unreadable PDFs gracefully
        try:
            with open(pdf_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                text = ""
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            return text
        except PyPDF2.errors.PdfReadError as e:
            raise ValueError(f"Could not read PDF (corrupt or encrypted): {e}") from e
        except Exception as e:
            raise ValueError(f"Failed to extract text from PDF: {e}") from e

    # ── Main pipeline ─────────────────────────────────────────────────────────

    def process_document(self, pdf_path):
        logger.info("Processing: %s", pdf_path)

        if not os.path.exists(pdf_path):
            logger.error("File not found: %s", pdf_path)
            return None

        # Extract PDF text
        try:
            document_text = self.extract_text_from_pdf(pdf_path)
        except ValueError as e:
            logger.error("%s", e)
            return None
        logger.info("Extracted %d characters from PDF", len(document_text))

        # ── Step 1 + 2: Extract then Validate in one Crew (context shared) ──
        extraction_task = self.create_extraction_task(document_text)
        validation_task = self.create_validation_task(extraction_task)

        # M2: single crew with sequential pipeline — CrewAI passes context automatically
        ev_crew = Crew(
            agents=[self.extraction_agent, self.validation_agent],
            tasks=[extraction_task, validation_task],
            process=Process.sequential,
            verbose=False,
        )
        ev_crew.kickoff()
        logger.info("Extraction + Validation complete")

        # Parse extraction output
        try:
            extraction_data = self._parse_json_result(extraction_task.output)
        except Exception as e:
            logger.error("Failed to parse extraction result: %s", e)   # L3: better message
            return None

        # Parse validation output
        try:
            validation_data = self._parse_json_result(validation_task.output)
        except Exception as e:
            logger.error("Failed to parse validation output: %s", e)   # I2: typo fixed
            return {'extraction': extraction_data}

        # ── Step 3: Reflect only if validation explicitly failed ─────────────
        reflection_data = None
        # H2: explicit False check — missing key does NOT trigger reflection
        if validation_data.get("is_valid") is False:
            logger.info("Validation errors found — running self-reflection...")
            errors_summary = str(validation_data.get("errors", []))

            reflection_task = self.create_reflection_task(errors_summary)
            reflection_crew = Crew(
                agents=[self.reflection_agent],
                tasks=[reflection_task],
                process=Process.sequential,
                verbose=False,
            )
            reflection_crew.kickoff()

            try:
                reflection_data = self._parse_json_result(reflection_task.output)

                # M3: deduplicate before saving — skip if same correction already known
                new_correction = reflection_data.get("correction_rule", "")
                already_known = any(
                    m['correction'].strip().lower() == new_correction.strip().lower()
                    for m in self.memory
                )

                if not already_known and new_correction:
                    learning = {
                        "id": f"L{len(self.memory) + 1:03d}",
                        "timestamp": datetime.now().isoformat(),
                        "mistake": reflection_data.get("mistake_description", ""),
                        "correction": new_correction,
                        "confidence": reflection_data.get("confidence", 0.0),
                    }
                    self.memory.append(learning)
                    # M3: enforce memory cap — keep the most recent entries
                    if len(self.memory) > MEMORY_CAP:
                        self.memory = self.memory[-MEMORY_CAP:]
                    self.save_memory()
                    logger.info("Learned: %s", learning['correction'])
                else:
                    logger.info("Correction already in memory — skipping duplicate.")

            except Exception as e:
                logger.error("Reflection parsing failed: %s", e)
                reflection_data = {}
        else:
            logger.info("Validation passed — no reflection needed.")

        return {
            "extraction": extraction_data,
            "validation": validation_data,
            "reflection": reflection_data,
            "memory_count": len(self.memory),
        }


def main():
    # I4: accept pdf path from CLI argument, fall back to file.pdf
    pdf_path = sys.argv[1] if len(sys.argv) > 1 else "file.pdf"

    processor = DocumentProcessor()
    result = processor.process_document(pdf_path)

    if result:
        print("\nFINAL RESULT:")
        # H1: fix f-string nested same-quote SyntaxError
        confidence = result['extraction'].get('confidence', 0.0)
        is_valid = result['validation'].get('is_valid', False)
        print(f"    Confidence      : {confidence}")
        print(f"    Valid           : {is_valid}")
        print(f"    Learned patterns: {result['memory_count']}")   # I2: typo fixed

        errors = result['validation'].get('errors')
        if errors:
            print(f"    Errors          : {len(errors)}")

        if processor.memory:
            print("    Recent Learnings:")
            for learning in processor.memory[-2:]:
                print(f"      - {learning['correction']}")


if __name__ == "__main__":
    main()
