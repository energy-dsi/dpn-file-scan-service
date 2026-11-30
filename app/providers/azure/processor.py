"""
Azure message processor.
Processes malware scan events received from Azure Service Bus.
If a file is clean, it is copied to the destination container and
deleted from the source container.

Every major operation is traced using OpenTelemetry.
"""

import json
import time
from datetime import datetime, timedelta, timezone
from time import sleep
from opentelemetry.trace import Status
from opentelemetry.trace import StatusCode
from azure.storage.blob import generate_blob_sas, BlobSasPermissions
from app.config.settings import Settings

from app.providers.azure.storage_client import get_blob_service
from app.providers.azure.auth import get_credential

from app.telemetry.labels import metric_attributes
from app.telemetry import (
    tracer,
    logger,
    files_copied,
    malicious_files,
    processing_time,
)

_SAS_VALIDITY = timedelta(hours=1)


def _source_url_with_sas(source_blob, account_name):
    """
    Build a short-lived, read-only SAS URL for the source blob so the
    destination account can pull it via an async server-side copy.

    requires_sync + source_authorization (AAD bearer) only supports a
    256 MiB source, which fails for large files - a user delegation SAS
    keeps the async copy path (no size cap) while still relying on AAD
    (no storage account key needed).
    """

    start_time = datetime.now(timezone.utc) - timedelta(minutes=5)

    expiry_time = datetime.now(timezone.utc) + _SAS_VALIDITY

    blob_service = get_blob_service(account_name)

    delegation_key = blob_service.get_user_delegation_key(
        key_start_time=start_time,
        key_expiry_time=expiry_time,
    )

    sas_token = generate_blob_sas(
        account_name=account_name,
        container_name=source_blob.container_name,
        blob_name=source_blob.blob_name,
        user_delegation_key=delegation_key,
        permission=BlobSasPermissions(read=True),
        start=start_time,
        expiry=expiry_time,
    )

    return f"{source_blob.url}?{sas_token}"


def _wait_for_copy(dest_blob, file_name, poll_interval=2, timeout=3600):
    waited = 0
    while True:
        props = dest_blob.get_blob_properties()
        status = props.copy.status

        if status == "success":
            return

        if status in ("failed", "aborted"):
            raise RuntimeError(
                f"Server-side copy {status} for {file_name}: "
                f"{props.copy.status_description}"
            )

        if waited >= timeout:
            raise RuntimeError(
                f"Server-side copy timed out for {file_name}"
            )

        sleep(poll_interval)
        waited += poll_interval


def parse_message(message):
    """
    Parse Azure Service Bus message.
    """

    with tracer.start_as_current_span("parse_message") as span:

        body = b"".join(bytes(chunk) for chunk in message.body).decode("utf-8")

        payload = json.loads(body)

        file_name = payload["subject"].split("/blobs/")[-1]

        scan_result = payload["data"]["scanResultType"]

        source_location = f"{Settings.SOURCE_CONTAINER}/{file_name}"

        destination_location = f"{Settings.DEST_CONTAINER}/{file_name}"

        quarantine_location = f"{Settings.QUARANTINE_CONTAINER}/{file_name}"

        span.set_attribute("file.name", file_name)

        span.set_attribute("scan.result", scan_result)

        return (file_name, scan_result, source_location, destination_location, quarantine_location)


def copy_blob(file_name):
    """
    Copy blob to destination storage.
    """

    with tracer.start_as_current_span("copy_blob") as span:

        span.set_attribute("blob.file_name", file_name)

        source_client = get_blob_service(Settings.SOURCE_STORAGE_ACCOUNT)

        dest_client = get_blob_service(Settings.DEST_STORAGE_ACCOUNT)

        source_blob = source_client.get_blob_client(
            Settings.SOURCE_CONTAINER, file_name
        )

        dest_blob = dest_client.get_blob_client(Settings.DEST_CONTAINER, file_name)

        if not source_blob.exists():
            return

        logger.info("Starting blob copy: %s", file_name, extra={"event": "blob_copy_started"})

        #data = source_blob.download_blob().readall()

        #dest_blob.upload_blob(data, overwrite=True)
        dest_blob.start_copy_from_url(
            _source_url_with_sas(source_blob, Settings.SOURCE_STORAGE_ACCOUNT),
        )

        _wait_for_copy(dest_blob, file_name)

        logger.info("Blob copied successfully.", extra={"event": "blob_copied"})

        return source_blob, dest_blob

def quarantine_blob(file_name):
    """
    Quarantine blob to quarantine storage.
    """

    with tracer.start_as_current_span("quarantine_blob") as span:

        span.set_attribute("blob.file_name", file_name)

        source_client = get_blob_service(Settings.SOURCE_STORAGE_ACCOUNT)

        quarantine_client = get_blob_service(Settings.QUARANTINE_STORAGE_ACCOUNT)

        source_blob = source_client.get_blob_client(
            Settings.SOURCE_CONTAINER, file_name
        )

        quaran_blob = quarantine_client.get_blob_client(Settings.QUARANTINE_CONTAINER, file_name)

        if not source_blob.exists():
            return

        logger.info("Starting blob quarantine: %s", file_name, extra={"event": "blob_quarantine_started"})

        #data = source_blob.download_blob().readall()

        #quaran_blob.upload_blob(data, overwrite=True)
        quaran_blob.start_copy_from_url(
            _source_url_with_sas(source_blob, Settings.SOURCE_STORAGE_ACCOUNT),
        )

        _wait_for_copy(quaran_blob, file_name)

        logger.info("Blob quarantined successfully.", extra={"event": "blob_quarantined"})

        return source_blob, quaran_blob


def delete_source_blob(source_blob, dest_blob, file_name):
    """
    Delete source blob after successful copy.
    """

    with tracer.start_as_current_span("delete_source_blob"):

        if not dest_blob.exists():

            raise RuntimeError("Destination blob missing.")

        source_blob.delete_blob()

        """ logger.info(
            "Deleted source blob %s",
            file_name
        ) """


def process_clean_file(
    file_name,
    source_location,
    destination_location,
    scan_result,
):
    """
    Process clean file.
    """

    with tracer.start_as_current_span("process_clean_file"):

        logger.info("File Processing Started.", extra={"event": "file_processing_started"})

        source_blob, dest_blob = copy_blob(file_name)

        delete_source_blob(source_blob, dest_blob, file_name)

        files_copied.add(1, metric_attributes())

        """ log_scan_event(
            file_name,
            source_location,
            destination_location,
            scan_result,
            "File Processed Successfully",
        ) """

        logger.info(
            "File Processed Successfully",
            extra={
                "event": "file_processed",
                "file_name": file_name,
                "source_location": source_location,
                "destination_location": destination_location,
                "scan_result": scan_result,
            },
        )

        logger.info("File processed successfully.", extra={"event": "file_processing_completed"})


def process_malicious_file(
    file_name,
    source_location,
    quarantine_location,
    scan_result,
):
    """
    Process malicious file.
    """

    with tracer.start_as_current_span("process_malicious_file"):

        malicious_files.add(1, metric_attributes())

        logger.warning("Malicious file detected: %s", file_name, extra={"event": "malicious_file_detected"})

        source_blob, quaran_blob = quarantine_blob(file_name)

        delete_source_blob(source_blob, quaran_blob, file_name)

        logger.warning(
            "File Quarantined Successfully",
            extra={
                "event": "file_quarantined",
                "file_name": file_name,
                "source_location": source_location,
                "quarantine_location": quarantine_location,
                "scan_result": scan_result,
            },
        )

        """ log_scan_event(
            file_name,
            source_location,
            "",
            scan_result,
            "File Rejected",
        ) """


def process_message(message):
    """
    Process one Service Bus message.
    """

    start = time.perf_counter()

    with tracer.start_as_current_span("processor.process_message") as span:

        try:

            (
                file_name,
                scan_result,
                source_location,
                destination_location,
                quarantine_location,
            ) = parse_message(message)

            span.set_attribute("file.name", file_name)

            span.set_attribute("scan.result", scan_result)

            if scan_result == "No threats found":

                process_clean_file(
                    file_name,
                    source_location,
                    destination_location,
                    scan_result,
                )

            else:

                process_malicious_file(
                    file_name,
                    source_location,
                    quarantine_location,
                    scan_result,
                )

        except Exception as ex:

            span.record_exception(ex)

            span.set_status(Status(StatusCode.ERROR))

            logger.error("Message processing failed.", extra={"event": "message_failed"})

            raise

        finally:

            processing_time.record(
                (time.perf_counter() - start) * 1000, metric_attributes()
            )
