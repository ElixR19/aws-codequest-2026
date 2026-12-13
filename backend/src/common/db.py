"""Lazy DynamoDB table handles, created once per Lambda container."""
import os

import boto3

_cache = {}


def _t(env):
    if env not in _cache:
        _cache[env] = boto3.resource("dynamodb").Table(os.environ[env])
    return _cache[env]


def events():
    return _t("EVENTS_TABLE")


def certs():
    return _t("CERTS_TABLE")


def audit():
    return _t("AUDIT_TABLE")
