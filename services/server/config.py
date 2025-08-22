import os
from dataclasses import dataclass


@dataclass
class CiscoConfig:
    host: str | None = None
    username: str | None = None
    password: str | None = None
    optional_args: dict | None = None


def load_cisco_from_env() -> CiscoConfig:
    return CiscoConfig(
        host=os.getenv("CISCO_HOST"),
        username=os.getenv("CISCO_USERNAME"),
        password=os.getenv("CISCO_PASSWORD"),
        optional_args={},
    )


@dataclass
class JuniperConfig:
    host: str | None = None
    username: str | None = None
    password: str | None = None
    optional_args: dict | None = None


def load_juniper_from_env() -> JuniperConfig:
    return JuniperConfig(
        host=os.getenv("JUNOS_HOST"),
        username=os.getenv("JUNOS_USERNAME"),
        password=os.getenv("JUNOS_PASSWORD"),
        optional_args={},
    )


@dataclass
class NokiaConfig:
    host: str | None = None
    username: str | None = None
    password: str | None = None
    optional_args: dict | None = None


def load_nokia_from_env() -> NokiaConfig:
    return NokiaConfig(
        host=os.getenv("NOKIA_HOST"),
        username=os.getenv("NOKIA_USERNAME"),
        password=os.getenv("NOKIA_PASSWORD"),
        optional_args={},
    )


@dataclass
class CambiumConfig:
    base_url: str | None = None
    api_token: str | None = None


def load_cambium_from_env() -> CambiumConfig:
    return CambiumConfig(
        base_url=os.getenv("CAMBIUM_BASE_URL"),
        api_token=os.getenv("CAMBIUM_API_TOKEN"),
    )
