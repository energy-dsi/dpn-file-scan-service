"""
Azure Service Bus listener.

This module continuously listens for messages from the configured
Azure Service Bus subscription, processes each message, and completes
or abandons it based on the processing result.
"""

import logging
import json
import time

from azure.servicebus import AutoLockRenewer
from azure.servicebus.exceptions import ServiceBusError

from app.providers.azure.processor import process_message
from app.providers.azure.servicebus_client import get_receiver
from app.providers.azure.storage_client import get_blob_service
from app.config.settings import Settings

from opentelemetry.trace.status import Status, StatusCode
from app.telemetry import tracer, logger, messages_processed, processing_time
from app.telemetry.labels import metric_attributes

# Large files can take longer to copy than the subscription's lock
# duration (max 5 minutes in Service Bus). Without this, a long-running
# copy_blob/quarantine_blob call loses the message lock before
# complete_message/abandon_message runs, raising MessageLockLostError.
MAX_LOCK_RENEWAL_DURATION = 3700


def start_azure_listener():
    logger.info("Starting Azure Service Bus listener...", extra={"event": "listener_starting"})

    retry_delay = 5
    max_retry_delay = 60

    lock_renewer = AutoLockRenewer()

    while True:
        try:
            # Create a fresh receiver after every reconnection.
            receiver = get_receiver()

            with receiver:
                logger.info("Azure Service Bus receiver connected.", extra={"event": "listener_connected"})

                retry_delay = 5

                while True:
                    try:
                        with tracer.start_as_current_span(
                            "servicebus.receive_messages"
                        ) as receive_span:
                            messages = receiver.receive_messages(
                                max_message_count=10,
                                max_wait_time=5,
                            )

                            receive_span.set_attribute(
                                "servicebus.message_count",
                                len(messages),
                            )

                    except ServiceBusError:
                        logger.exception(
                            "Service Bus receive failed. Reconnecting.",
                            extra={"event": "receive_failed"},
                        )
                        break

                    for message in messages:
                        try:
                            body = b"".join(
                                bytes(chunk) for chunk in message.body
                            ).decode("utf-8")

                            payload = json.loads(body)

                            file_name = payload["subject"].split(
                                "/blobs/"
                            )[-1]

                            scan_result = payload["data"]["scanResultType"]

                            source_client = get_blob_service(
                                Settings.SOURCE_STORAGE_ACCOUNT
                            )

                            source_blob = source_client.get_blob_client(
                                Settings.SOURCE_CONTAINER,
                                file_name,
                            )

                            if (
                                not source_blob.exists()
                                and scan_result == "No threats found"
                            ):
                                logger.info(
                                    "Source blob missing; completing "
                                    "message %s",
                                    message.message_id,
                                    extra={"event": "message_skipped"},
                                )
                                receiver.complete_message(message)
                                continue

                            start_time = time.perf_counter()

                            lock_renewer.register(
                                receiver,
                                message,
                                max_lock_renewal_duration=MAX_LOCK_RENEWAL_DURATION,
                            )

                            try:
                                with tracer.start_as_current_span(
                                    "servicebus.process_message"
                                ) as span:
                                    span.set_attribute(
                                        "servicebus.message_id",
                                        str(message.message_id),
                                    )
                                    span.set_attribute(
                                        "servicebus.delivery_count",
                                        message.delivery_count,
                                    )

                                    logger.info(
                                        "Service Bus Message: %s",
                                        message,
                                        extra={"event": "message_received"},
                                    )

                                    process_message(message)

                                    receiver.complete_message(message)

                                    messages_processed.add(1, metric_attributes())

                                    logger.info(
                                        "Completed Message=%s",
                                        message.message_id,
                                        extra={"event": "message_completed"},
                                    )

                            except Exception as ex:
                                logger.exception(
                                    "Message processing failed: %s",
                                    message.message_id,
                                    extra={"event": "message_failed"},
                                )

                                try:
                                    receiver.abandon_message(message)
                                    logger.info(
                                        "Message abandoned=%s",
                                        message.message_id,
                                        extra={"event": "message_abandoned"},
                                    )
                                except ServiceBusError:
                                    logger.exception(
                                        "Failed to abandon message %s",
                                        message.message_id,
                                        extra={"event": "message_abandon_failed"},
                                    )

                        except ServiceBusError:
                            # Receiver operations can fail because the
                            # connection or AMQP link has been lost.
                            logger.exception(
                                "Service Bus operation failed.",
                                extra={"event": "servicebus_operation_failed"},
                            )
                            break

                        except Exception:
                            logger.exception(
                                "Invalid message or message processing "
                                "setup failed: %s",
                                message.message_id,
                                extra={"event": "message_failed"},
                            )

                            try:
                                receiver.abandon_message(message)
                                logger.info(
                                    "Message abandoned=%s",
                                    message.message_id,
                                    extra={"event": "message_abandoned"},
                                )
                            except Exception:
                                logger.exception(
                                    "Could not abandon message.",
                                    extra={"event": "message_abandon_failed"},
                                )

                        finally:
                            if "start_time" in locals():
                                processing_time.record(
                                    (time.perf_counter() - start_time) * 1000,
                                    metric_attributes(),
                                )
                                del start_time

        except ServiceBusError:
            logger.exception(
                "Service Bus connection failed. Retrying in %s seconds.",
                retry_delay,
                extra={"event": "listener_connection_failed"},
            )

        except Exception:
            logger.exception(
                "Unexpected listener failure. Retrying in %s seconds.",
                retry_delay,
                extra={"event": "listener_failed"},
            )

        time.sleep(retry_delay)
        retry_delay = min(retry_delay * 2, max_retry_delay)
