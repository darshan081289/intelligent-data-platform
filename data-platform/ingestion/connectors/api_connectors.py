"""
REST API and GraphQL connectors with pagination, auth, and retry logic.
"""

import time
from typing import Any

import requests
import pandas as pd
import structlog
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from data_platform.ingestion.base_connector import BaseConnector, IngestionConfig

logger = structlog.get_logger(__name__)


def _build_session(retries: int = 3, backoff: float = 0.5) -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=retries,
        backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


class RestApiConnector(BaseConnector):
    """Connector for paginated REST APIs."""

    def __init__(self, config: IngestionConfig) -> None:
        super().__init__(config)
        self._session: requests.Session | None = None

    def connect(self) -> None:
        self._session = _build_session(self.config.retry_attempts, self.config.retry_delay_seconds)
        headers = self.config.connection_params.get("headers", {})
        auth_token = self.config.connection_params.get("auth_token")
        if auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"
        self._session.headers.update(headers)
        logger.info("REST API session ready", url=self.config.connection_params.get("base_url"))

    def disconnect(self) -> None:
        if self._session:
            self._session.close()

    def read(self) -> pd.DataFrame:
        params = self.config.connection_params
        base_url: str = params["base_url"]
        endpoint: str = params.get("endpoint", "")
        url = f"{base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        query_params: dict = params.get("query_params", {})
        pagination: dict = params.get("pagination", {})

        all_records: list[dict[str, Any]] = []
        page = pagination.get("start_page", 1)
        page_param = pagination.get("page_param", "page")
        max_pages = pagination.get("max_pages", 100)

        for _ in range(max_pages):
            if pagination:
                query_params[page_param] = page
            response = self._session.get(url, params=query_params, timeout=30)
            response.raise_for_status()
            data = response.json()

            records_key = params.get("records_key", None)
            if records_key:
                records = data.get(records_key, [])
            elif isinstance(data, list):
                records = data
            else:
                records = [data]

            if not records:
                break
            all_records.extend(records)

            if not pagination:
                break
            page += 1

        logger.info("REST API ingested records", count=len(all_records), url=url)
        return pd.json_normalize(all_records)

    def get_schema(self) -> dict:
        df = self.read()
        return {"columns": list(df.columns), "dtypes": df.dtypes.astype(str).to_dict()}


class GraphQLConnector(BaseConnector):
    """Connector for GraphQL APIs."""

    def __init__(self, config: IngestionConfig) -> None:
        super().__init__(config)
        self._session: requests.Session | None = None

    def connect(self) -> None:
        self._session = _build_session(self.config.retry_attempts, self.config.retry_delay_seconds)
        headers = self.config.connection_params.get("headers", {"Content-Type": "application/json"})
        auth_token = self.config.connection_params.get("auth_token")
        if auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"
        self._session.headers.update(headers)

    def disconnect(self) -> None:
        if self._session:
            self._session.close()

    def read(self) -> pd.DataFrame:
        params = self.config.connection_params
        url: str = params["url"]
        query: str = params["query"]
        variables: dict = params.get("variables", {})
        data_path: list[str] = params.get("data_path", [])

        response = self._session.post(url, json={"query": query, "variables": variables}, timeout=30)
        response.raise_for_status()
        result = response.json()

        data = result.get("data", result)
        for key in data_path:
            data = data.get(key, {})

        if isinstance(data, list):
            return pd.json_normalize(data)
        return pd.json_normalize([data])

    def get_schema(self) -> dict:
        df = self.read()
        return {"columns": list(df.columns)}
