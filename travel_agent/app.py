import os
import asyncio
import logging
from flask import Flask, request, jsonify, render_template

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

app = Flask(__name__, template_folder='template')

# FIX M5: lazy-init so a bad key doesn't crash the app at import time
_agent = None

def get_agent():
    global _agent
    if _agent is None:
        from agent import TravelAgent
        _agent = TravelAgent()
    return _agent


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/plan', methods=['POST'])
def plan():
    data = request.get_json(force=True)
    answers = data.get('answers', [])
    if len(answers) < 5:
        return jsonify({'error': 'Please provide all 5 answers.'}), 400
    try:
        # LangChain's Google GenAI client uses asyncio internally.
        # Flask worker threads have no event loop — create one for this thread.
        try:
            asyncio.get_event_loop()
        except RuntimeError:
            asyncio.set_event_loop(asyncio.new_event_loop())
        itinerary = get_agent().plan_trip(answers)
        return jsonify({'itinerary': itinerary})
    except Exception as e:
        logger.error("Error in /plan: %s", e)
        return jsonify({'error': 'Internal server error. Please try again.'}), 500


if __name__ == '__main__':
    # FIX H5: debug driven by env var — defaults to False
    debug_mode = os.getenv('FLASK_DEBUG', 'false').lower() == 'true'
    app.run(debug=debug_mode, port=5000) 
#  8000.8080.5000

# api = jahbuysdlhjb -> api key  ->a,jhvkdjyfjh, c,jhabdljhjhjh
# DE -> 
