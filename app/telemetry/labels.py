"""
Labels attached to every file-scan metric.

The Perses "File Scan Service" section filters on `environment` and `cluster`
(dashboard variables) and groups by `job` (service.name). The OTel collector
only exposes resource attributes on `target_info`, so `environment` is not
present on the metric series themselves; setting it as a metric attribute here
makes the dashboard filter match. The `cluster` label is added by the
collector, so it is not set here.
"""

from app.config.settings import Settings


def metric_attributes(**extra):
    """
    Attributes for one measurement: environment, plus any extras.
    """

    attributes = {"environment": Settings.ENVIRONMENT}

    attributes.update(extra)

    return attributes
