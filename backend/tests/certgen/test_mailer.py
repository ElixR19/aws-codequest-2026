"""Tests for certgen.send_certificate_email (PLAN §7). No network: SES is stubbed."""
import email
import email.policy
import inspect
import logging

import boto3
import pytest
from botocore.stub import ANY, Stubber

import certgen
from certgen import mailer, render_certificate, send_certificate_email

SENDER = "realpaper.demo@example.com"
TO = "ananya.rao@example.com"


@pytest.fixture
def pdf(cert_kwargs):
    return render_certificate(**cert_kwargs)


@pytest.fixture
def mail_kwargs(cert_kwargs, pdf):
    return dict(to_email=TO, recipient_name="Ananya Rao", event_name="HackFest 2026 Participation",
                cert_id="RP-7KQ2MX9A", verify_url=cert_kwargs["verify_url"], pdf_bytes=pdf, sender=SENDER)


@pytest.fixture
def ses():
    client = boto3.client("ses", region_name="ap-south-1", aws_access_key_id="testing",
                          aws_secret_access_key="testing")
    with Stubber(client) as stub:
        yield client, stub


def _sent_message(stub_calls):
    raw = stub_calls[0]["RawMessage"]["Data"]
    return email.message_from_bytes(raw, policy=email.policy.default)


class Capture:
    """Records the params of each send_raw_email call that the Stubber accepts."""

    def __init__(self, client):
        self.calls = []
        client.meta.events.register("provide-client-params.ses.SendRawEmail",
                                    lambda params, **kw: self.calls.append(params))


# --------------------------------------------------------------------------- contract
def test_signature_matches_plan_section_7():
    params = inspect.signature(send_certificate_email).parameters
    assert list(params)[:7] == ["to_email", "recipient_name", "event_name", "cert_id",
                                "verify_url", "pdf_bytes", "sender"]
    assert all(p.kind is inspect.Parameter.KEYWORD_ONLY for p in params.values())
    assert params["ses_client"].default is None  # optional extra, IssueFn never passes it


def test_package_exports():
    assert set(certgen.__all__) == {"render_certificate", "send_certificate_email"}


# --------------------------------------------------------------------------- success path
def test_sends_raw_email_and_returns_sent(ses, mail_kwargs, pdf):
    client, stub = ses
    cap = Capture(client)
    stub.add_response("send_raw_email", {"MessageId": "abc-123"},
                      {"Source": SENDER, "Destinations": [TO], "RawMessage": {"Data": ANY}})

    assert send_certificate_email(**mail_kwargs, ses_client=client) == "SENT"
    stub.assert_no_pending_responses()

    msg = _sent_message(cap.calls)
    assert msg["To"] == TO
    assert SENDER in msg["From"] and "Real Paper" in msg["From"]
    assert msg["Subject"] == "Your certificate: HackFest 2026 Participation"

    attachments = list(msg.iter_attachments())
    assert len(attachments) == 1
    att = attachments[0]
    assert att.get_content_type() == "application/pdf"
    assert att.get_filename() == "RP-7KQ2MX9A.pdf"
    # The attached bytes must be exactly the hashed/signed bytes, or the holder's file shows MODIFIED.
    assert att.get_content() == pdf


def test_bodies_contain_the_verify_link_and_id(ses, mail_kwargs):
    client, stub = ses
    cap = Capture(client)
    stub.add_response("send_raw_email", {"MessageId": "m"})
    send_certificate_email(**mail_kwargs, ses_client=client)
    msg = _sent_message(cap.calls)
    plain = msg.get_body(("plain",)).get_content()
    html = msg.get_body(("html",)).get_content()
    for body in (plain, html):
        assert mail_kwargs["verify_url"] in body
        assert "RP-7KQ2MX9A" in body
    assert plain.startswith("Hi Ananya,")


def test_html_body_escapes_user_text(ses, mail_kwargs):
    client, stub = ses
    cap = Capture(client)
    stub.add_response("send_raw_email", {"MessageId": "m"})
    send_certificate_email(**dict(mail_kwargs, recipient_name="<script>x</script> Rao",
                                  event_name="A & B <b>"), ses_client=client)
    html = _sent_message(cap.calls).get_body(("html",)).get_content()
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "A &amp; B &lt;b&gt;" in html


def test_header_injection_is_blocked(ses, mail_kwargs):
    client, stub = ses
    cap = Capture(client)
    stub.add_response("send_raw_email", {"MessageId": "m"})
    status = send_certificate_email(**dict(mail_kwargs, event_name="Fest\r\nBcc: evil@example.com"),
                                    ses_client=client)
    assert status == "SENT"
    msg = _sent_message(cap.calls)
    assert msg["Bcc"] is None
    assert "\n" not in msg["Subject"]


def test_unicode_names_are_encoded(ses, mail_kwargs):
    client, stub = ses
    cap = Capture(client)
    stub.add_response("send_raw_email", {"MessageId": "m"})
    send_certificate_email(**dict(mail_kwargs, recipient_name="Zoë Pérez", event_name="Fête 2026"),
                           ses_client=client)
    msg = _sent_message(cap.calls)
    assert msg["Subject"] == "Your certificate: Fête 2026"
    assert "Hi Zoë," in msg.get_body(("plain",)).get_content()


# --------------------------------------------------------------------------- failure paths never raise
def test_sandbox_rejection_returns_failed(ses, mail_kwargs):
    client, stub = ses
    stub.add_client_error("send_raw_email", service_error_code="MessageRejected",
                          service_message="Email address is not verified.", http_status_code=400)
    assert send_certificate_email(**mail_kwargs, ses_client=client) == "FAILED"


@pytest.fixture
def no_sleep(monkeypatch):
    pauses = []
    monkeypatch.setattr(mailer, "_sleep", pauses.append)
    return pauses


def test_throttling_is_retried_then_sent(ses, mail_kwargs, no_sleep):
    client, stub = ses
    stub.add_client_error("send_raw_email", service_error_code="Throttling",
                          service_message="Maximum sending rate exceeded.", http_status_code=400)
    stub.add_response("send_raw_email", {"MessageId": "m"})
    assert send_certificate_email(**mail_kwargs, ses_client=client) == "SENT"
    assert no_sleep == [1.1]


def test_persistent_throttling_returns_failed(ses, mail_kwargs, no_sleep):
    client, stub = ses
    for _ in range(3):
        stub.add_client_error("send_raw_email", service_error_code="Throttling", http_status_code=400)
    assert send_certificate_email(**mail_kwargs, ses_client=client) == "FAILED"
    stub.assert_no_pending_responses()
    assert len(no_sleep) == 2


def test_rejection_is_not_retried(ses, mail_kwargs, no_sleep):
    client, stub = ses
    stub.add_client_error("send_raw_email", service_error_code="MessageRejected", http_status_code=400)
    assert send_certificate_email(**mail_kwargs, ses_client=client) == "FAILED"
    assert no_sleep == []


def test_any_exception_returns_failed(mail_kwargs):
    class Broken:
        def send_raw_email(self, **kw):
            raise RuntimeError("network down")

    assert send_certificate_email(**mail_kwargs, ses_client=Broken()) == "FAILED"


@pytest.mark.parametrize("field,value", [
    ("to_email", ""), ("to_email", "not-an-email"), ("to_email", None),
    ("sender", ""), ("pdf_bytes", b""), ("pdf_bytes", None)])
def test_bad_input_returns_failed_without_calling_ses(mail_kwargs, field, value):
    class MustNotBeCalled:
        def send_raw_email(self, **kw):
            raise AssertionError("SES should not be called")

    assert send_certificate_email(**dict(mail_kwargs, **{field: value}),
                                  ses_client=MustNotBeCalled()) == "FAILED"


def test_logs_never_contain_the_address_or_name(ses, mail_kwargs, caplog):
    client, stub = ses
    stub.add_client_error("send_raw_email", service_error_code="MessageRejected",
                          service_message=f"Email address is not verified: {TO}")
    with caplog.at_level(logging.INFO, logger=mailer.__name__):
        send_certificate_email(**mail_kwargs, ses_client=client)
    assert "RP-7KQ2MX9A" in caplog.text and "MessageRejected" in caplog.text
    assert TO not in caplog.text and "Ananya" not in caplog.text


def test_default_client_is_created_once(monkeypatch, mail_kwargs):
    created = []

    class FakeSES:
        def send_raw_email(self, **kw):
            return {"MessageId": "x"}

    monkeypatch.setattr(mailer, "_ses_client", None)
    monkeypatch.setattr(boto3, "client", lambda name, **kw: created.append(name) or FakeSES())
    assert send_certificate_email(**mail_kwargs) == "SENT"
    assert send_certificate_email(**mail_kwargs) == "SENT"
    assert created == ["ses"]
