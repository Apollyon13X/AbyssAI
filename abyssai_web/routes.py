# AbyssAI Web App Routes
# Import and register routes from app.py modules

try:
    from .app import RESEARCH_SLOTS, app, research_slots
except ImportError:
    from app import RESEARCH_SLOTS, app, research_slots

# Export for use in templates if needed (via Jinja2)
app.jinja_env.globals.update(
    research_slots=research_slots,
    RESEARCH_SLOTS=RESEARCH_SLOTS,
    zip=zip,
)
