"""
Application settings.
"""

import os
import re
import socket

from dotenv import load_dotenv

load_dotenv()


def _strip_pod_suffix(name: str) -> str:
    """
    Drop the generated suffix from a pod name: the Deployment form
    "-<replicaset-hash>-<pod-id>" or the StatefulSet ordinal "-<n>".
    """

    return re.sub(r"(-[a-z0-9]{6,10}-[a-z0-9]{5}|-\d+)$", "", name) or name


class Settings:
    """
    Application configuration.
    """

    # ----------------------------------------
    # Cloud
    # ----------------------------------------

    CLOUD_PROVIDER_TYPE = os.getenv("CLOUD_PROVIDER_TYPE", "AZURE")

    # ----------------------------------------
    # OpenTelemetry
    # ----------------------------------------

    ENABLE_TELEMETRY = os.getenv("ENABLE_TELEMETRY", "true").lower() == "true"

    OTEL_ENDPOINT = os.getenv("OTEL_ENDPOINT")

    # Standard OTLP endpoint (base URL, e.g. https://<collector>:4318).
    # Falls back to the legacy OTEL_ENDPOINT for backward compatibility.
    OTEL_EXPORTER_OTLP_ENDPOINT = (
        os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT") or os.getenv("OTEL_ENDPOINT")
    )

    # No hardcoded default here on purpose - app/telemetry/otel_endpoint.py
    # is the single place that decides the default protocol (from
    # OTEL_EXPORTER_OTLP_INSECURE) when this is unset. An explicit value here
    # always wins over that default.
    OTEL_EXPORTER_OTLP_PROTOCOL = os.getenv("OTEL_EXPORTER_OTLP_PROTOCOL")

    # Selects the DEFAULT scheme/port/protocol for the OTLP endpoint via
    # app/telemetry/otel_endpoint.py: "true" -> grpc, http, port 4317;
    # "false" -> http/protobuf, https, port 4318. Only fills in whichever of
    # scheme/port/protocol is not explicitly given elsewhere (see that
    # module's docstring for the exact precedence rules).
    OTEL_EXPORTER_OTLP_INSECURE = os.getenv("OTEL_EXPORTER_OTLP_INSECURE", "false").lower() == "true"

    # Path to the CA certificate (PEM) used to verify the collector's TLS
    # certificate. Required for HTTPS; if unset, the default certifi bundle is
    # used (which will NOT trust a private root CA).
    OTEL_EXPORTER_OTLP_CERTIFICATE = os.getenv("OTEL_EXPORTER_OTLP_CERTIFICATE")

    TRUSTSTORE_PASSWORD = os.getenv("TRUSTSTORE_PASSWORD")

    # Optional override for the PKCS#12 truststore location. When set, this
    # path is tried first, ahead of the hardcoded container/local-dev
    # defaults in app/telemetry/otel_truststore.py. Supports multiple
    # candidate paths separated by os.pathsep (";" on Windows, ":" on
    # Linux/macOS), tried in order.
    TRUSTSTORE_PATH = os.getenv("TRUSTSTORE_PATH")

    # OAuth2 client-credentials settings for authenticating OTLP exports to
    # the collector against Keycloak (app/telemetry/otel_oauth.py). Uses its
    # own dedicated client (dpn-service-client) and secret - deliberately NOT
    # the Azure Service Principal's CLIENT_ID/CLIENT_SECRET. Reusing a secret
    # across unrelated trust domains (Azure AD vs Keycloak) is exactly the
    # mistake this was split out to avoid.
    #
    # Explicit master switch. Defaults to enabled so existing setups that
    # configure CLIENT_ID/TOKEN_ENDPOINT_URL without ever setting this flag
    # keep working unchanged; set to "false" to force OAuth off regardless of
    # what else is configured.
    OTEL_OAUTH_ENABLED = os.getenv("OTEL_OAUTH_ENABLED", "true").lower() == "true"

    OTEL_OAUTH_CLIENT_ID = os.getenv("OTEL_OAUTH_CLIENT_ID")

    OTEL_OAUTH_TOKEN_ENDPOINT_URL = os.getenv("OTEL_OAUTH_TOKEN_ENDPOINT_URL")

    # Prefer a mounted file (Key Vault CSI, matching CLIENT_SECRET_FILE's
    # pattern) over a raw env value when both are set - a secret should not
    # sit in plaintext env vars any longer than necessary.
    OTEL_OAUTH_CLIENT_SECRET_FILE = os.getenv("OTEL_OAUTH_CLIENT_SECRET_FILE")

    OTEL_OAUTH_CLIENT_SECRET = os.getenv("OTEL_OAUTH_CLIENT_SECRET")

    # CA used to verify the token endpoint's TLS certificate. Falls back to
    # the OTLP CA (certificate_file passed into build_auth) when unset, since
    # Keycloak's cert is signed by the same CA in this deployment.
    OTEL_OAUTH_CA_LOCATION = os.getenv("OTEL_OAUTH_CA_LOCATION")

    OTEL_SERVICE_NAME = os.getenv("SERVICE_NAME", "file-scan-service")

    OTEL_SERVICE_VERSION = os.getenv("SERVICE_VERSION", "1.0.0")

    # Component name used in logs, metrics and traces: the Kubernetes pod name
    # (HOSTNAME) without its replica suffix, e.g.
    # "dpn-file-scan-service-7c9d8b6f5-x2k4q" -> "dpn-file-scan-service".
    COMPONENT_NAME = _strip_pod_suffix(
        os.getenv("HOSTNAME")
        or socket.gethostname()
        or "file-scan-service"
    )

    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")

    TESTING = os.getenv("TESTING", "false").lower() == "true"

    TENANT_ID = os.getenv("TENANT_ID")
    CLIENT_ID_FILE = os.getenv("CLIENT_ID_FILE")

    CLIENT_SECRET_FILE = os.getenv("CLIENT_SECRET_FILE")

    SERVICE_BUS_NAMESPACE = os.getenv("SERVICE_BUS_NAMESPACE")

    TOPIC_NAME = os.getenv("TOPIC_NAME")

    SUBSCRIPTION_NAME = os.getenv("SUBSCRIPTION_NAME")

    SOURCE_STORAGE_ACCOUNT = os.getenv("SOURCE_STORAGE_ACCOUNT")

    SOURCE_CONTAINER = os.getenv("SOURCE_CONTAINER")

    DEST_STORAGE_ACCOUNT = os.getenv("DEST_STORAGE_ACCOUNT")

    DEST_CONTAINER = os.getenv("DEST_CONTAINER")

    QUARANTINE_STORAGE_ACCOUNT=os.getenv("QUARANTINE_STORAGE_ACCOUNT")
    
    QUARANTINE_CONTAINER=os.getenv("QUARANTINE_CONTAINER")
    
    AWS_REGION = os.getenv("AWS_REGION", "eu-west-2")

    AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")

    AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")

    AWS_SESSION_TOKEN = os.getenv("AWS_SESSION_TOKEN")

    # Only set this for a local MinIO endpoint. Leave unset against real
    # AWS so boto3 resolves the correct regional endpoint from AWS_REGION.
    S3_ENDPOINT = os.getenv("S3_ENDPOINT")

    # TLS verification for S3. Keep enabled against real AWS; set to
    # "false" only for local MinIO with a self-signed certificate.
    S3_VERIFY_SSL = os.getenv("S3_VERIFY_SSL", "true").lower() == "true"

    S3_BUCKET_INBOUND = os.getenv("S3_BUCKET_INBOUND")
    
    S3_BUCKET_OUTBOUND = os.getenv("S3_BUCKET_OUTBOUND")
    
    S3_BUCKET_QUARANTINE = os.getenv("S3_BUCKET_QUARANTINE")

    SQS_ENDPOINT = os.getenv("SQS_ENDPOINT")

    SNS_ENDPOINT = os.getenv("SNS_ENDPOINT")

    SNS_TOPIC = os.getenv("SNS_TOPIC")

    SQS_QUEUE = os.getenv("SQS_QUEUE")
