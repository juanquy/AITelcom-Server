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


@dataclass
class CalixCloudConfig:
    base_url: str | None = None
    client_id: str | None = None
    client_secret: str | None = None
    org_id: str | None = None


def load_calix_cloud_from_env() -> CalixCloudConfig:
    return CalixCloudConfig(
        base_url=os.getenv("CALIX_CLOUD_BASE_URL"),
        client_id=os.getenv("CALIX_CLOUD_CLIENT_ID"),
        client_secret=os.getenv("CALIX_CLOUD_CLIENT_SECRET"),
        org_id=os.getenv("CALIX_CLOUD_ORG_ID"),
    )


@dataclass
class CalixCMSConfig:
    base_url: str | None = None
    username: str | None = None
    password: str | None = None
    snmp_community: str | None = None


def load_calix_cms_from_env() -> CalixCMSConfig:
    return CalixCMSConfig(
        base_url=os.getenv("CALIX_CMS_BASE_URL"),
        username=os.getenv("CALIX_CMS_USERNAME"),
        password=os.getenv("CALIX_CMS_PASSWORD"),
        snmp_community=os.getenv("CALIX_CMS_SNMP_COMMUNITY", "public"),
    )


@dataclass
class CalixSMxConfig:
    base_url: str | None = None
    api_token: str | None = None


def load_calix_smx_from_env() -> CalixSMxConfig:
    return CalixSMxConfig(
        base_url=os.getenv("CALIX_SMX_BASE_URL"),
        api_token=os.getenv("CALIX_SMX_API_TOKEN"),
    )

