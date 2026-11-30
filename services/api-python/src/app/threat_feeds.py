"""Reputação de IP a partir de listas públicas de redes maliciosas.

Aproveitado do PR #46. A API descarrega as listas (nunca envia IPs de visitantes a
ninguém) e guarda-as em memória; a firewall bloqueia com 403 os pedidos vindos
dessas redes.

Listas usadas, todas de uso livre:
- FireHOL nível 1 — agregado conservador (poucos falsos positivos);
- Spamhaus DROP — redes sequestradas ou controladas por criminosos;
- Emerging Threats — máquinas comprometidas conhecidas.

Atualiza a cada 6 h; se uma lista falhar, tenta de novo em 5 min e mantém a última
versão boa. Ligado por omissão só em produção (``FIREWALL_THREAT_FEEDS=on|off``).
"""
from __future__ import annotations

import asyncio
import bisect
import ipaddress
import os
import time

import httpx

from src.pylibrary.logging import get_logger

logger = get_logger(__name__)

IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network
IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address

FEEDS: dict[str, str] = {
    "FireHOL nível 1": "https://raw.githubusercontent.com/firehol/blocklist-ipsets/master/firehol_level1.netset",
    "Spamhaus DROP": "https://www.spamhaus.org/drop/drop.txt",
    "Emerging Threats": "https://rules.emergingthreats.net/blockrules/compromised-ips.txt",
}
REFRESH_SECONDS = 6 * 3600
RETRY_SECONDS = 300
MAX_FEED_BYTES = 8 * 1024 * 1024


def enabled() -> bool:
    default = "on" if os.getenv("ENV", "development").lower() == "production" else "off"
    return os.getenv("FIREWALL_THREAT_FEEDS", default).lower() in {"on", "1", "true"}


def parse_feed(text: str) -> list[IPNetwork]:
    """Linhas ``CIDR`` ou ``IP`` com comentários ``#``/``;``. Ignora redes não públicas."""
    networks: list[IPNetwork] = []
    for line in text.splitlines():
        token = line.split(";", 1)[0].split("#", 1)[0].strip()
        if not token:
            continue
        try:
            network = ipaddress.ip_network(token, strict=False)
        except ValueError:
            continue
        # As listas trazem bogons (0/8, 10/8, 127/8…): bloqueá-los cortaria o tráfego
        # interno, incluindo o proxy à frente da API. Redes maiores que /8 também ficam
        # de fora, para um erro numa lista não bloquear meia Internet.
        if network.is_global and network.prefixlen >= 8:
            networks.append(network)
    return networks


class IPRangeSet:
    """Pesquisa O(log n) de um IP num conjunto de redes (intervalos fundidos)."""

    def __init__(self, networks: list[IPNetwork] | None = None) -> None:
        self._starts: dict[int, list[int]] = {4: [], 6: []}
        self._ends: dict[int, list[int]] = {4: [], 6: []}
        self.size = 0
        if networks:
            self.replace(networks)

    def replace(self, networks: list[IPNetwork]) -> None:
        starts: dict[int, list[int]] = {4: [], 6: []}
        ends: dict[int, list[int]] = {4: [], 6: []}
        for version in (4, 6):
            ranges = sorted(
                (int(n.network_address), int(n.broadcast_address)) for n in networks if n.version == version
            )
            for start, end in ranges:
                if starts[version] and start <= ends[version][-1] + 1:
                    ends[version][-1] = max(ends[version][-1], end)
                else:
                    starts[version].append(start)
                    ends[version].append(end)
        # Troca as duas tabelas de uma vez: um pedido a meio nunca vê uma lista parcial.
        self._starts, self._ends, self.size = starts, ends, len(networks)

    def __contains__(self, address: IPAddress) -> bool:
        value = int(address)
        starts, ends = self._starts[address.version], self._ends[address.version]
        index = bisect.bisect_right(starts, value) - 1
        return index >= 0 and value <= ends[index]

    def contains_ip(self, ip: str) -> bool:
        try:
            return ipaddress.ip_address(ip) in self
        except ValueError:
            return False


class ThreatFeeds:
    def __init__(self) -> None:
        self.ranges = IPRangeSet()
        self.updated_at: float | None = None
        self.sources: dict[str, int] = {}
        self.errors: list[str] = []
        self._task: asyncio.Task[None] | None = None

    async def _download(self, client: httpx.AsyncClient, url: str) -> str:
        async with client.stream("GET", url) as response:
            response.raise_for_status()
            chunks: list[bytes] = []
            size = 0
            async for chunk in response.aiter_bytes():
                size += len(chunk)
                if size > MAX_FEED_BYTES:
                    raise ValueError("lista demasiado grande")
                chunks.append(chunk)
        return b"".join(chunks).decode("utf-8", errors="replace")

    async def refresh(self, client: httpx.AsyncClient | None = None) -> None:
        own = client is None
        client = client or httpx.AsyncClient(
            timeout=30, follow_redirects=False, headers={"User-Agent": "Lusorbe-Firewall/1.0"}
        )
        networks: list[IPNetwork] = []
        sources: dict[str, int] = {}
        errors: list[str] = []
        try:
            for name, url in FEEDS.items():
                try:
                    parsed = parse_feed(await self._download(client, url))
                    if not parsed:
                        raise ValueError("lista vazia ou com formato inválido")
                    networks.extend(parsed)
                    sources[name] = len(parsed)
                except (httpx.HTTPError, ValueError) as exc:
                    errors.append(f"{name}: {type(exc).__name__}")
        finally:
            if own:
                await client.aclose()
        if networks:
            self.ranges.replace(networks)
            self.sources = sources
            self.updated_at = time.time()
        self.errors = errors
        logger.info("Firewall: %s redes de listas de ameaças (%s); falhas: %s", len(networks), sources, errors or "nenhuma")

    async def _loop(self) -> None:
        while True:
            try:
                await self.refresh()
            except Exception:
                logger.exception("Falha inesperada ao atualizar listas de ameaças.")
            await asyncio.sleep(RETRY_SECONDS if self.errors else REFRESH_SECONDS)

    def ensure_started(self) -> None:
        """Arranca a atualização em segundo plano (chamado no primeiro pedido)."""
        if self._task is None or self._task.done():
            self._task = asyncio.get_running_loop().create_task(self._loop())
