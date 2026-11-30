from opentelemetry import trace

from app.config.settings import Settings


tracer = trace.get_tracer(Settings.COMPONENT_NAME)
