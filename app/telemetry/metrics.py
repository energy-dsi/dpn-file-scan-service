from opentelemetry import metrics

from app.config.settings import Settings
from app.telemetry.labels import metric_attributes


meter = metrics.get_meter(Settings.COMPONENT_NAME)

messages_counter = meter.create_counter("messages_processed")

files_counter = meter.create_counter("files_copied")

malware_counter = meter.create_counter("malicious_files")

processing_time = meter.create_histogram("processing_duration_ms")

heartbeat_counter = meter.create_counter(
    name="heartbeat_total", description="Heartbeat count", unit="1"
)


def seed_counters():
    """
    Record a zero for each counter at startup.

    A counter is only exported after its first measurement, and Prometheus
    increase() ignores a series' first sample. Without this the dashboard
    shows "No data" until the first message arrives, and the first message is
    not counted. Call after configure_telemetry().
    """

    for counter in (messages_counter, files_counter, malware_counter):
        counter.add(0, metric_attributes())
